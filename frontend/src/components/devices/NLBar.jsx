import React, { useState } from 'react';
import { Send, Sparkles } from 'lucide-react';

import { nlApi } from '../../api/endpoints';
import { CAPABILITY_LABELS, TYPE_LABELS, formatCapabilityValue } from '../../constants/labels';

const EXAMPLES = ['把客厅空调调到26度', '打开主卧灯', '关闭所有灯', '把客厅湿度设到55'];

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
      const data = await nlApi.execute(input, confirm);
      setResult(data);
      if (data.requiresConfirmation) {
        setError('该指令影响多个设备，请点击“确认执行”。');
      }
    } catch (err) {
      setError(err.detail || '指令执行失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="nl-bar">
      <div className="nl-title">
        <Sparkles size={16} />
        自然语言控制
        <span>关键词解析 · 大模型不可用时自动降级</span>
      </div>
      <div className="nl-input">
        <input
          value={text}
          placeholder="例如：把客厅空调调到26度"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') submit();
          }}
        />
        <button className="btn-primary" onClick={() => submit()} disabled={loading}>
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

      {result?.requiresConfirmation && (
        <button className="btn-primary" onClick={() => submit(text, true)}>
          确认执行
        </button>
      )}

      {result && !result.requiresConfirmation && (
        <div className="nl-result">
          <span className={`nl-source ${result.parsed?.source}`}>
            {result.parsed?.source === 'llm' ? '大模型解析' : '关键词降级解析'}
          </span>
          <code>
            {result.parsed?.intent?.room || '全部房间'} / {TYPE_LABELS[result.parsed?.intent?.type] || result.parsed?.intent?.type || '全部设备'} /{' '}
            {CAPABILITY_LABELS[result.parsed?.intent?.capability] || result.parsed?.intent?.capability} ={' '}
            {formatCapabilityValue(result.parsed?.intent?.capability, result.parsed?.intent?.value)}
          </code>
          <span className={result.ok ? 'ok' : 'warn'}>
            {result.ok ? `已执行 ${result.results?.length || 0} 个设备` : result.message || '部分失败'}
          </span>
        </div>
      )}
    </section>
  );
}
