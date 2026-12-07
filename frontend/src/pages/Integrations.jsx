import React, { useEffect, useState } from 'react';
import { Clock, PlugZap, RadioTower, RefreshCw, Send, Wifi, WifiOff } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { integrationApi } from '../api/endpoints';
import { formatTime } from '../api/client';

function InfoRow({ label, value }) {
  return (
    <div className="attribute-row">
      <span>{label}</span>
      <strong>{value ?? '--'}</strong>
    </div>
  );
}

export default function Integrations() {
  const [status, setStatus] = useState(null);
  const [topics, setTopics] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState('');

  const load = async () => {
    try {
      const [nextStatus, nextTopics] = await Promise.all([
        integrationApi.status(),
        integrationApi.topics(),
      ]);
      setStatus(nextStatus);
      setTopics(nextTopics);
      setError('');
    } catch (err) {
      setError(err.detail || '集成状态加载失败');
    }
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 8000);
    return () => window.clearInterval(timer);
  }, []);

  const runAction = async (kind) => {
    setBusy(kind);
    setError('');
    setMessage('');
    try {
      const data =
        kind === 'reconnect'
          ? await integrationApi.reconnect()
          : await integrationApi.republish();
      setStatus((previous) => ({ ...previous, ...data }));
      if (kind === 'reconnect') {
        setMessage(
          data.requested
            ? '已请求重连，正在等待 Broker 握手…'
            : '当前 MQTT 未启用或客户端未启动，未发起重连',
        );
      } else {
        setMessage(`已重新发布 ${data.republished ?? 0} 条实体配置/状态消息`);
      }
      window.setTimeout(load, 1200);
    } catch (err) {
      setError(err.detail || '操作失败');
    } finally {
      setBusy('');
    }
  };

  const connected = Boolean(status?.enabled && status?.connected);
  const badgeClass = !status ? '' : connected ? 'on' : 'off';
  const badgeText = !status
    ? '加载中'
    : !status.enabled
      ? 'MQTT 未启用'
      : status.connected
        ? 'MQTT 已连接'
        : 'MQTT 未连接';

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>集成管理</h2>
            <p>查看 MQTT 连接、主题与可用性状态，手动重连或重新发布 HA Discovery。</p>
          </div>
          <div className={`live-banner ${badgeClass}`}>
            {connected ? <Wifi size={15} /> : <WifiOff size={15} />}
            {badgeText}
          </div>
        </div>

        {message && <div className="alert success">{message}</div>}
        {error && <div className="alert error">{error}</div>}

        <section className="stat-row">
          <article className="stat-card">
            <PlugZap size={20} />
            <div>
              <strong>{status?.connected ? '在线' : '离线'}</strong>
              <span>Broker 连接</span>
            </div>
          </article>
          <article className="stat-card">
            <RadioTower size={20} />
            <div>
              <strong>{status?.importedEntities ?? 0}</strong>
              <span>外部导入实体</span>
            </div>
          </article>
          <article className="stat-card">
            <RefreshCw size={20} />
            <div>
              <strong>{status?.reconnects ?? 0}</strong>
              <span>重连次数</span>
            </div>
          </article>
        </section>

        <div className="two-column">
          <section className="panel">
            <h3>连接信息</h3>
            <div className="attribute-table">
              <InfoRow label="Broker" value={status ? `${status.host}:${status.port}` : null} />
              <InfoRow label="基础主题" value={status?.baseTopic} />
              <InfoRow label="TLS" value={status ? (status.tls ? '已启用' : '明文') : null} />
              <InfoRow label="认证" value={status ? (status.auth ? '用户名/密码' : '匿名') : null} />
              <InfoRow label="HA Discovery" value={status?.haDiscovery ? '开启' : '关闭'} />
              <InfoRow label="发现前缀" value={status?.discoveryPrefix} />
              <InfoRow label="已发布消息" value={status?.published ?? 0} />
              <InfoRow label="待处理触发器" value={status?.pendingTriggers ?? 0} />
              <InfoRow label="最后连接" value={status ? formatTime(status.lastConnectedAt) : null} />
              <InfoRow
                label="最后心跳"
                value={status ? formatTime(status.lastHeartbeatAt) : null}
              />
            </div>
            {status?.lastError && <div className="alert error compact">{status.lastError}</div>}
          </section>

          <section className="panel">
            <h3>可用性与导入</h3>
            <div className="attribute-table">
              <InfoRow
                label="外部发现导入"
                value={status?.discoveryImport ? '开启' : '关闭'}
              />
              <InfoRow label="导入实体" value={status?.importedEntities ?? 0} />
              <InfoRow label="导入消息" value={status?.importedMessages ?? 0} />
              <InfoRow
                label="离线超时"
                value={status ? `${status.deviceOfflineTimeout}s` : null}
              />
              <InfoRow label="桥可用性主题" value={status?.bridgeAvailabilityTopic} />
              <InfoRow label="心跳主题" value={status?.heartbeatTopic} />
              <InfoRow label="最后断开" value={status ? formatTime(status.lastDisconnectedAt) : null} />
            </div>
            <div className="heading-actions">
              <button
                className="btn-primary"
                disabled={!status?.enabled || busy !== ''}
                onClick={() => runAction('reconnect')}
              >
                <RefreshCw size={14} />
                {busy === 'reconnect' ? '重连中…' : '手动重连'}
              </button>
              <button
                className="btn-ghost"
                disabled={!status?.enabled || busy !== ''}
                onClick={() => runAction('republish')}
              >
                <Send size={14} />
                {busy === 'republish' ? '发布中…' : '重新发布发现'}
              </button>
            </div>
            <p className="hint">
              重连会重建 MQTT 客户端并重新发布实体发现；外部设备可用性由 LWT/心跳与离线超时共同判定。
            </p>
          </section>
        </div>

        <section className="panel">
          <h3>主题订阅</h3>
          <div className="topic-chips">
            {(topics?.subscriptions || []).map((topic) => (
              <code key={topic}>{topic}</code>
            ))}
          </div>
          <div className="topic-chips">
            {(topics?.discoveryPatterns || []).map((topic) => (
              <code key={topic} className="discovery">
                {topic}
              </code>
            ))}
            {topics?.heartbeatTopic && <code>{topics.heartbeatTopic}</code>}
            {topics?.bridgeAvailabilityTopic && <code>{topics.bridgeAvailabilityTopic}</code>}
          </div>
        </section>

        <section className="panel">
          <h3>
            <RadioTower size={15} /> 实体主题
          </h3>
          <div className="topic-row topic-head">
            <span>实体</span>
            <span>状态主题</span>
            <span>命令主题</span>
          </div>
          <div className="topic-scroll">
            {(topics?.entities || []).map((item) => (
              <div className="topic-row" key={item.entityId}>
                <strong>{item.entityId}</strong>
                <code>{item.stateTopic}</code>
                <code>{item.commandTopic || '—'}</code>
              </div>
            ))}
            {topics && topics.entities?.length === 0 && <div className="muted">暂无实体主题</div>}
          </div>
          <p className="hint">
            <Clock size={12} /> 页面每 8 秒刷新一次状态；实体主题随实体列表自动生成。
          </p>
        </section>
      </main>
    </div>
  );
}
