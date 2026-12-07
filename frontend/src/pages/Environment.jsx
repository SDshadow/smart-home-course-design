import React, { useEffect, useMemo, useState } from 'react';
import { Droplets, Sun, Thermometer, Users } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import Sparkline from '../components/devices/Sparkline';
import { envApi, automationApi } from '../api/endpoints';
import { formatTime } from '../api/client';

export default function Environment() {
  const [latest, setLatest] = useState({ rooms: [] });
  const [history, setHistory] = useState([]);
  const [rules, setRules] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [roomId, setRoomId] = useState(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    temperature: '',
    humidity: '',
    illuminance: '',
    occupancy: 'auto',
    outdoor_temp: '',
  });

  const load = async () => {
    try {
      const [env, ruleList, decisionList] = await Promise.all([
        envApi.latest(),
        automationApi.list(),
        automationApi.decisions(15).catch(() => []),
      ]);
      setLatest(env);
      setRules(ruleList);
      setDecisions(Array.isArray(decisionList) ? decisionList : []);
      if (!roomId && env.rooms?.length) setRoomId(env.rooms[0].roomId);
      setError('');
    } catch (err) {
      setError(err.detail || '环境数据加载失败');
    }
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 10000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!roomId) return;
    envApi
      .history(roomId, 80)
      .then((rows) => setHistory(rows))
      .catch(() => setHistory([]));
  }, [roomId, latest.updatedAt]);

  const temperatures = useMemo(() => history.map((row) => row.temperature), [history]);
  const humidities = useMemo(() => history.map((row) => row.humidity), [history]);

  const applyOverride = async (event) => {
    event.preventDefault();
    const payload = {
      temperature: form.temperature === '' ? null : Number(form.temperature),
      humidity: form.humidity === '' ? null : Number(form.humidity),
      illuminance: form.illuminance === '' ? null : Number(form.illuminance),
      occupancy:
        form.occupancy === 'auto' ? null : form.occupancy === 'true',
      outdoor_temp: form.outdoor_temp === '' ? null : Number(form.outdoor_temp),
    };
    try {
      await envApi.simulate(payload);
      await load();
      setError('');
    } catch (err) {
      setError(err.detail || '环境注入失败');
    }
  };

  const toggleRule = async (rule) => {
    try {
      await automationApi.toggle(rule.id, !rule.enabled);
      setRules((items) =>
        items.map((item) => (item.id === rule.id ? { ...item, enabled: !item.enabled } : item)),
      );
    } catch (err) {
      setError(err.detail || '规则更新失败');
    }
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>环境感知与自适应</h2>
            <p>模拟温度、湿度、光照与人体存在，自动策略按优先级执行，并尊重手动接管。</p>
          </div>
          <div className="live-banner on">
            <span className="status-led on" /> 模拟器运行中
          </div>
        </div>

        {error && <div className="alert error">{error}</div>}

        <section className="env-grid">
          {latest.rooms?.map((room) => (
            <article key={room.roomId} className={`env-card ${room.roomId === roomId ? 'active' : ''}`}>
              <header>
                <h3>{room.roomName}</h3>
                <span>{formatTime(room.ts)}</span>
              </header>
              <div className="env-metrics">
                <div>
                  <Thermometer size={16} />
                  <strong>{room.temperature ?? '--'}℃</strong>
                  <span>温度</span>
                </div>
                <div>
                  <Droplets size={16} />
                  <strong>{room.humidity ?? '--'}%</strong>
                  <span>湿度</span>
                </div>
                <div>
                  <Sun size={16} />
                  <strong>{room.illuminance ?? '--'}lx</strong>
                  <span>光照</span>
                </div>
                <div>
                  <Users size={16} />
                  <strong>{room.occupancy ? '有人' : '无人'}</strong>
                  <span>人体存在</span>
                </div>
              </div>
              <button className="link-button" onClick={() => setRoomId(room.roomId)}>
                查看该房间曲线
              </button>
            </article>
          ))}
        </section>

        <div className="two-column">
          <section className="panel">
            <h3>环境曲线 · {latest.rooms?.find((room) => room.roomId === roomId)?.roomName || '--'}</h3>
            <div className="chart-block">
              <span>温度</span>
              <Sparkline points={temperatures} unit="℃" color="#fb7185" />
            </div>
            <div className="chart-block">
              <span>湿度</span>
              <Sparkline points={humidities} unit="%" color="#38bdf8" />
            </div>
          </section>

          <section className="panel">
            <h3>环境注入（演示用）</h3>
            <form className="override-form" onSubmit={applyOverride}>
              <label>
                室内温度 ℃
                <input
                  type="number"
                  step="0.1"
                  value={form.temperature}
                  placeholder="自动"
                  onChange={(event) => setForm({ ...form, temperature: event.target.value })}
                />
              </label>
              <label>
                湿度 %
                <input
                  type="number"
                  step="0.1"
                  value={form.humidity}
                  placeholder="自动"
                  onChange={(event) => setForm({ ...form, humidity: event.target.value })}
                />
              </label>
              <label>
                光照 lx
                <input
                  type="number"
                  value={form.illuminance}
                  placeholder="自动"
                  onChange={(event) => setForm({ ...form, illuminance: event.target.value })}
                />
              </label>
              <label>
                人体存在
                <select
                  value={form.occupancy}
                  onChange={(event) => setForm({ ...form, occupancy: event.target.value })}
                >
                  <option value="auto">自动</option>
                  <option value="true">有人</option>
                  <option value="false">无人</option>
                </select>
              </label>
              <label>
                室外温度 ℃
                <input
                  type="number"
                  step="0.1"
                  value={form.outdoor_temp}
                  placeholder="34"
                  onChange={(event) => setForm({ ...form, outdoor_temp: event.target.value })}
                />
              </label>
              <button className="btn-primary" type="submit">
                应用环境覆盖
              </button>
            </form>
            <p className="hint">留空表示继续自动模拟；覆盖值会持续生效，直到再次修改。</p>
          </section>
        </div>

        <section className="panel">
          <h3>自动规则</h3>
          <div className="rule-list">
            {rules.map((rule) => (
              <div key={rule.id} className={`rule-row ${rule.enabled ? '' : 'disabled'}`}>
                <div>
                  <strong>{rule.name}</strong>
                  <span>优先级 {rule.priority} · 冷却 {rule.cooldownS}s</span>
                </div>
                <button
                  className={`switch ${rule.enabled ? 'on' : ''}`}
                  onClick={() => toggleRule(rule)}
                  aria-pressed={rule.enabled}
                >
                  <span className="switch-knob" />
                </button>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <h3>最近的自动决策</h3>
          <p className="hint">每条记录回答「哪条规则、因为什么、动了哪些设备、为什么跳过」。</p>
          {decisions.length === 0 ? (
            <p className="hint">还没有自动执行记录。把环境调到规则阈值附近（例如湿度 &gt; 65%）就会产生。</p>
          ) : (
            <ul className="decision-list">
              {decisions.map((item) => (
                <li key={item.id}>
                  <div>
                    <strong>{item.detail?.ruleName || item.agent}</strong>
                    <span className="muted">
                      {' '}
                      · 优先级 {item.detail?.priority ?? '-'} · 房间{' '}
                      {(item.detail?.rooms || []).join('、') || '-'} · 成功 {item.detail?.ok ?? 0} /
                      失败 {item.detail?.failed ?? 0} / 跳过 {item.detail?.skipped ?? 0}
                    </span>
                  </div>
                  <div className="muted" style={{ fontSize: '0.72rem' }}>
                    {new Date(item.ts).toLocaleString('zh-CN')}
                    {(item.detail?.items || [])
                      .filter((action) => action.skipReason)
                      .slice(0, 1)
                      .map((action, index) => (
                        <span key={index}> · 跳过原因：{action.skipReason}</span>
                      ))}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  );
}
