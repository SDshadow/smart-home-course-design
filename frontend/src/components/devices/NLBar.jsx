import React, { useState } from 'react';
import { Send, ShieldAlert, Sparkles } from 'lucide-react';

import { nlApi } from '../../api/endpoints';
import { CAPABILITY_LABELS, TYPE_LABELS, formatCapabilityValue } from '../../constants/labels';

const EXAMPLES = ['把客厅空调调到26度', '打开主卧灯', '关闭所有灯', '把客厅湿度设到55'];

function dangerReasonLabel(reason) {
  if (reason === 'global') return '全局 / 多设备指令';
  if (reason.startsWith('type:')) {
    const typeKey = reason.slice('type:'.length);
    return `高危设备：${TYPE_LABELS[typeKey] || typeKey}`;
  }
  return reason;
}

export default function NLBar() {
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (value, confirm = false) => {
    const input = (value ?? text).trim();
    if (!input) return;
    setLoading(true);
    setError('');
    try {
      const token = confirm ? result?.confirmationToken : undefined;
      const data = await nlApi.execute(input, confirm, undefined, token);
      setResult(data);
      if (data.blockedByWhitelist) {
        setError(data.message || '该操作不在 Assist 白名单内');
      } else if (data.requiresConfirmation) {
        setError('该指令属于危险操作，请确认目标设备后执行。');
      } else {
        setError('');
      }
    } catch (err) {
      setResult(null);
      setError(err.detail || '指令执行失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="nl-bar" data-testid="nl-bar">
      <div className="nl-title">
        <Sparkles size={16} />
        自然语言控制
        <span>关键词解析 · 大模型不可用时自动降级</span>
      </div>
      <div className="nl-input">
        <input
          value={text}
          placeholder="例如：把客厅空调调到26度"
          onChange={(event) => {
            setText(event.target.value);
            setResult(null);
            setError('');
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter') submit();
          }}
          data-testid="nl-input"
        />
        <button
          className="btn-primary"
          onClick={() => submit()}
          disabled={loading}
          data-testid="nl-submit"
        >
          <Send size={14} /> {loading ? '解析中' : '执行'}
        </button>
      </div>
      <div className="nl-examples">
        {EXAMPLES.map((example) => (
          <button key={example} onClick={() => { setText(example); submit(example); }}>
            {example}
          </button>
        ))}
      </div>

      {error && <div className="alert error compact">{error}</div>}

      {result?.blockedByWhitelist && (
        <div className="nl-blocked" data-testid="nl-blocked">
          <ShieldAlert size={14} />
          <span>白名单拦截</span>
          {(result.blocked || []).map((item) => (
            <code key={item.deviceId}>
              {item.deviceName}（{TYPE_LABELS[item.typeKey] || item.typeKey}）
            </code>
          ))}
        </div>
      )}

      {result?.requiresConfirmation && (
        <div className="nl-confirm" data-testid="nl-confirm-panel">
          <div className="nl-danger-reasons">
            {(result.dangerousReasons || []).map((reason) => (
              <span key={reason}>{dangerReasonLabel(reason)}</span>
            ))}
          </div>
          <div className="nl-targets" data-testid="nl-targets">
            {(result.targets || []).map((target) => (
              <span key={target.deviceId}>
                {target.deviceName}
                {target.roomName ? `（${target.roomName}）` : ''}
              </span>
            ))}
          </div>
          <button
            className="btn-primary"
            onClick={() => submit(text, true)}
            disabled={loading}
            data-testid="nl-confirm"
          >
            <ShieldAlert size={14} /> 确认执行
          </button>
        </div>
      )}

      {result && !result.requiresConfirmation && !result.blockedByWhitelist && (
        <div className="nl-result">
          <span className={`nl-source ${result.parsed?.source}`}>
            {result.parsed?.source === 'llm' ? '大模型解析' : '关键词降级解析'}
          </span>
          <code>
            {result.parsed?.intent?.room || '全部房间'} / {TYPE_LABELS[result.parsed?.intent?.type] || result.parsed?.intent?.type || '全部设备'} /{' '}
            {CAPABILITY_LABELS[result.parsed?.intent?.capability] || result.parsed?.intent?.capability} ={' '}
            {formatCapabilityValue(result.parsed?.intent?.capability, result.parsed?.intent?.value)}
          </code>
          {result.confirmed && <span className="nl-confirmed">已确认</span>}
          <span className={result.ok ? 'ok' : 'warn'}>
            {result.ok ? `已执行 ${result.results?.length || 0} 个设备` : result.message || '部分失败'}
          </span>
        </div>
      )}
    </section>
  );
}
