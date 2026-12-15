import React, { useEffect, useRef, useState } from 'react';
import {
  Bot,
  Mic,
  MicOff,
  Plus,
  Send,
  Sparkles,
  UserRound,
  Volume2,
  VolumeX,
} from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { assistApi, speechApi } from '../api/endpoints';
import useSpeechRecognition from '../hooks/useSpeechRecognition';
import { normalizeSpeechText } from '../utils/speech';

const EXAMPLES = ['把客厅空调调到26度', '打开主卧灯', '关闭所有灯', '把客厅湿度设到55'];

function formatWhen(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
}

function intentLabel(payload) {
  const name = payload?.hassIntent?.name;
  const service = payload?.hassIntent?.service;
  if (!name) return null;
  return service ? `${name} · ${service}` : name;
}

function MessageBubble({ message }) {
  const assistant = message.role === 'assistant';
  const payload = message.payload || {};
  const intent = assistant ? intentLabel(payload) : null;
  const followUp = assistant && (payload.usedContext || []).length > 0;
  const candidates = assistant && payload.resolution?.requiresDisambiguation
    ? payload.resolution.candidates || []
    : [];

  return (
    <article
      className={`assist-message ${assistant ? 'assistant' : 'user'}`}
      data-testid={`assist-message-${message.id}`}
    >
      <span className="assist-avatar">{assistant ? <Bot size={15} /> : <UserRound size={15} />}</span>
      <div className="assist-bubble">
        <p>{message.text}</p>
        {(intent || followUp) && (
          <div className="assist-meta">
            {intent && <code data-testid="assist-intent">{intent}</code>}
            {followUp && <span className="assist-followup">沿用了上一轮上下文</span>}
          </div>
        )}
        {candidates.length > 0 && (
          <div className="assist-candidates" data-testid="assist-candidates">
            请指定设备：
            {candidates.map((candidate) => (
              <span key={candidate.deviceId}>
                {candidate.deviceName}
                {candidate.roomName ? `（${candidate.roomName}）` : ''}
              </span>
            ))}
          </div>
        )}
        <time>{formatWhen(message.createdAt)}</time>
      </div>
    </article>
  );
}

export default function Assist() {
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [listeningHint, setListeningHint] = useState('');
  const [loadingThread, setLoadingThread] = useState(false);
  const [sending, setSending] = useState(false);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [speechLocal, setSpeechLocal] = useState(false);
  const [error, setError] = useState('');

  const threadRef = useRef(null);
  const skipLoadRef = useRef(null);

  // 后端离线语音模型（Vosk）可用时，语音输入改走本地录音，不依赖外网。
  useEffect(() => {
    let cancelled = false;
    speechApi
      .status()
      .then((data) => {
        if (!cancelled) setSpeechLocal(Boolean(data?.available));
      })
      .catch(() => {
        if (!cancelled) setSpeechLocal(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const speak = (text) => {
    if (!ttsEnabled || !text) return;
    if (typeof window === 'undefined' || !window.speechSynthesis) return;
    try {
      const utterance = new window.SpeechSynthesisUtterance(text);
      utterance.lang = 'zh-CN';
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
    } catch {
      /* speech synthesis is best-effort */
    }
  };

  const loadConversations = async () => {
    try {
      const data = await assistApi.conversations();
      const items = data.items || [];
      setConversations(items);
      if (items.length > 0) setActiveId((current) => current ?? items[0].id);
      setError('');
    } catch (err) {
      setError(err.detail || '对话列表加载失败');
    }
  };

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return undefined;
    }
    if (skipLoadRef.current === activeId) {
      skipLoadRef.current = null;
      setLoadingThread(false);
      return undefined;
    }
    let cancelled = false;
    setLoadingThread(true);
    assistApi
      .conversation(activeId)
      .then((data) => {
        if (!cancelled) setMessages(data.messages || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err.detail || '对话加载失败');
      })
      .finally(() => {
        if (!cancelled) setLoadingThread(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeId]);

  useEffect(() => {
    if (threadRef.current) {
      threadRef.current.scrollTop = threadRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const ensureConversation = async () => {
    if (activeId) return activeId;
    const created = await assistApi.createConversation('语音对话');
    skipLoadRef.current = created.id;
    setConversations((previous) => [created, ...previous]);
    setActiveId(created.id);
    setMessages([]);
    return created.id;
  };

  const send = async (raw) => {
    const text = normalizeSpeechText(raw);
    if (!text || sending) return;
    setSending(true);
    setError('');
    try {
      const conversationId = await ensureConversation();
      const data = await assistApi.sendMessage(conversationId, text);
      setDraft('');
      setMessages((previous) => {
        const next = [...previous];
        for (const message of [data.userMessage, data.assistantMessage]) {
          if (message && !next.some((item) => item.id === message.id)) next.push(message);
        }
        return next;
      });
      if (data.conversation) {
        setConversations((previous) =>
          previous.map((item) => (item.id === data.conversation.id ? data.conversation : item)),
        );
      }
      speak(data.reply);
    } catch (err) {
      setError(err.detail || '消息发送失败');
    } finally {
      setSending(false);
    }
  };

  const speech = useSpeechRecognition({
    preferLocal: speechLocal,
    onFinal: (text) => {
      setListeningHint(`识别到：${text}`);
      setDraft(text);
      send(text);
    },
  });

  const toggleMic = () => {
    if (speech.listening) {
      speech.stop();
    } else {
      setListeningHint('');
      speech.start();
    }
  };

  const createConversation = async () => {
    try {
      const created = await assistApi.createConversation('语音对话');
      skipLoadRef.current = created.id;
      setConversations((previous) => [created, ...previous]);
      setActiveId(created.id);
      setMessages([]);
      setError('');
    } catch (err) {
      setError(err.detail || '新建对话失败');
    }
  };

  const submitDraft = () => {
    send(draft);
  };

  const voiceError = speech.error;
  const currentConversation = conversations.find((item) => item.id === activeId);

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body" data-testid="assist-page">
        <div className="page-heading">
          <div>
            <h2>语音助手</h2>
            <p>
              浏览器 Web Speech 识别中文指令；后端离线模型（Vosk）可用时自动改用本地录音识别，不依赖外网。
            </p>
          </div>
          <div className="heading-actions">
            <button
              type="button"
              className={`btn-ghost ${ttsEnabled ? 'active' : ''}`}
              onClick={() => {
                setTtsEnabled((value) => {
                  if (value && window.speechSynthesis) window.speechSynthesis.cancel();
                  return !value;
                });
              }}
              data-testid="tts-toggle"
              aria-pressed={ttsEnabled}
            >
              {ttsEnabled ? <Volume2 size={14} /> : <VolumeX size={14} />}
              语音播报{ttsEnabled ? '开' : '关'}
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={createConversation}
              data-testid="new-conversation"
            >
              <Plus size={14} /> 新对话
            </button>
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="assist-layout">
          <aside className="assist-sidebar" data-testid="assist-conversations">
            <h3>对话</h3>
            <div className="assist-conversation-list">
              {conversations.map((conversation) => (
                <button
                  type="button"
                  key={conversation.id}
                  className={`assist-conversation ${conversation.id === activeId ? 'active' : ''}`}
                  onClick={() => setActiveId(conversation.id)}
                  data-testid={`conversation-${conversation.id}`}
                >
                  <span>{conversation.title || '新的对话'}</span>
                  <time>{formatWhen(conversation.updatedAt || conversation.createdAt)}</time>
                </button>
              ))}
              {conversations.length === 0 && <p className="muted">还没有对话，说出第一条指令即可创建。</p>}
            </div>
          </aside>

          <section className="panel assist-panel">
            <header className="assist-panel-head">
              <h3>
                <Sparkles size={15} /> {currentConversation?.title || '新的对话'}
              </h3>
              <span className={`voice-status ${speech.listening ? 'listening' : ''}`} data-testid="voice-status">
                {speech.listening
                  ? '正在听…'
                  : speech.supported
                    ? speech.engine === 'local'
                      ? '离线识别就绪'
                      : '语音就绪'
                    : '仅文字输入'}
              </span>
            </header>

            <div className="assist-thread" ref={threadRef} data-testid="assist-thread">
              {messages.map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}
              {sending && (
                <article className="assist-message assistant pending">
                  <span className="assist-avatar">
                    <Bot size={15} />
                  </span>
                  <div className="assist-bubble">
                    <p>正在解析…</p>
                  </div>
                </article>
              )}
              {!loadingThread && messages.length === 0 && !sending && (
                <div className="assist-empty">
                  <Mic size={26} />
                  <p>点击话筒开始说话，或输入文字指令。</p>
                  <div className="assist-examples">
                    {EXAMPLES.map((example) => (
                      <button key={example} type="button" onClick={() => send(example)}>
                        {example}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {(listeningHint || speech.interim) && (
              <div className="voice-interim" data-testid="voice-interim">
                {speech.interim ? `识别中：${speech.interim}` : listeningHint}
              </div>
            )}

            {voiceError && <div className="alert error compact">{voiceError}</div>}

            <div className="assist-composer">
              <button
                type="button"
                className={`voice-button ${speech.listening ? 'listening' : ''}`}
                onClick={toggleMic}
                disabled={!speech.supported || sending}
                title={
                  speech.supported
                    ? speech.engine === 'local'
                      ? '开始本地语音输入'
                      : '开始语音输入'
                    : '当前浏览器不支持语音识别'
                }
                aria-label={speech.listening ? '停止语音输入' : '开始语音输入'}
                data-testid="voice-mic"
              >
                {speech.supported ? <Mic size={18} /> : <MicOff size={18} />}
              </button>
              <input
                value={draft}
                placeholder="例如：把客厅空调调到26度"
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') submitDraft();
                }}
                data-testid="assist-input"
              />
              <button
                type="button"
                className="btn-primary"
                onClick={submitDraft}
                disabled={sending || !draft.trim()}
                data-testid="assist-send"
              >
                <Send size={14} /> {sending ? '发送中' : '发送'}
              </button>
            </div>
            <p className="hint" data-testid="voice-hint">
              {speech.supported
                ? speech.engine === 'local'
                  ? '本地离线识别（Vosk），识别结束后自动发送；播报关闭时仅显示文字回复。'
                  : '语音识别结束后自动发送；播报关闭时仅显示文字回复。'
                : '当前浏览器不支持语音识别，请使用文字输入。'}
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
