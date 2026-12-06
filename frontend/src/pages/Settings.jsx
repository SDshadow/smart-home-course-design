import React, { useEffect, useState } from 'react';
import { Save, Settings as SettingsIcon } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { automationApi, catalogApi } from '../api/endpoints';
import { useCatalogStore } from '../store/useCatalogStore';

const EMPTY_TYPE = {
  key: 'humidifier',
  name: '加湿器',
  category: 'devices',
  subType: 'humidifier',
  icon: 'HUM',
  width: 40,
  height: 40,
  depth: 60,
  color: '#BAE6FD',
  capabilities: JSON.stringify(
    {
      power: { type: 'bool', label: '开关', default: false, writable: true },
      target_humidity: {
        type: 'int',
        label: '目标湿度',
        min: 30,
        max: 70,
        default: 50,
        unit: '%',
        writable: true,
      },
      current_humidity: { type: 'float', label: '当前湿度', unit: '%', writable: false },
    },
    null,
    2,
  ),
};

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [comfort, setComfort] = useState(null);
  const [environment, setEnvironment] = useState(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [typeForm, setTypeForm] = useState(EMPTY_TYPE);
  const loadCatalog = useCatalogStore((state) => state.load);

  const load = async () => {
    try {
      const data = await automationApi.settings();
      setSettings(data);
      setComfort(data.comfort);
      setEnvironment(data.environment);
      setError('');
    } catch (err) {
      setError(err.detail || '配置加载失败');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const saveComfort = async () => {
    try {
      await automationApi.updateSetting('comfort', comfort);
      setMessage('温控参数已保存，下一次场景/自动化执行立即生效');
      load();
    } catch (err) {
      setError(err.detail || '保存失败');
    }
  };

  const saveEnvironment = async () => {
    try {
      await automationApi.updateSetting('environment', environment);
      setMessage('环境参数已保存（室外温度、月份会参与温控计算）');
      load();
    } catch (err) {
      setError(err.detail || '保存失败');
    }
  };

  const createType = async (event) => {
    event.preventDefault();
    try {
      const capabilities = JSON.parse(typeForm.capabilities);
      await catalogApi.createType({
        ...typeForm,
        width: Number(typeForm.width),
        height: Number(typeForm.height),
        depth: Number(typeForm.depth),
        capabilities,
        model: { shape: 'box', height: Number(typeForm.depth), emissive: 'power' },
      });
      await loadCatalog(true);
      setMessage(`设备类型「${typeForm.name}」已注册，侧边栏与 3D 画布无需改代码即可使用`);
      setError('');
    } catch (err) {
      setError(err.detail || err.message || '新增类型失败');
    }
  };

  const setComfortField = (key, value) => setComfort({ ...comfort, [key]: value });

  const setRange = (key, index, value) => {
    const range = [...comfort[key]];
    range[index] = Number(value);
    setComfort({ ...comfort, [key]: range });
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>系统设置</h2>
            <p>修改温控参数与季节配置，无需重启服务，下一次执行立即生效。</p>
          </div>
          <div className="live-banner on">
            <SettingsIcon size={15} /> 配置驱动
          </div>
        </div>

        {message && <div className="alert success">{message}</div>}
        {error && <div className="alert error">{error}</div>}

        <div className="two-column">
          <section className="panel">
            <h3>舒适温控模型</h3>
            {!comfort && <div className="muted">加载中…</div>}
            {comfort && (
              <div className="settings-form">
                <label>
                  夏季舒适下限 / 上限（℃）
                  <div className="range-inputs">
                    <input
                      type="number"
                      value={comfort.summer_range?.[0] ?? 24}
                      onChange={(event) => setRange('summer_range', 0, event.target.value)}
                    />
                    <input
                      type="number"
                      value={comfort.summer_range?.[1] ?? 28}
                      onChange={(event) => setRange('summer_range', 1, event.target.value)}
                    />
                  </div>
                </label>
                <label>
                  冬季舒适下限 / 上限（℃）
                  <div className="range-inputs">
                    <input
                      type="number"
                      value={comfort.winter_range?.[0] ?? 18}
                      onChange={(event) => setRange('winter_range', 0, event.target.value)}
                    />
                    <input
                      type="number"
                      value={comfort.winter_range?.[1] ?? 22}
                      onChange={(event) => setRange('winter_range', 1, event.target.value)}
                    />
                  </div>
                </label>
                <label>
                  滞回缓冲带（℃）
                  <input
                    type="number"
                    step="0.1"
                    value={comfort.hysteresis ?? 1}
                    onChange={(event) => setComfortField('hysteresis', Number(event.target.value))}
                  />
                </label>
                <label>
                  湿度修正系数
                  <input
                    type="number"
                    step="0.01"
                    value={comfort.humidity_coeff ?? 0.04}
                    onChange={(event) =>
                      setComfortField('humidity_coeff', Number(event.target.value))
                    }
                  />
                </label>
                <button className="btn-primary" onClick={saveComfort}>
                  <Save size={14} /> 保存温控参数
                </button>
              </div>
            )}
          </section>

          <section className="panel">
            <h3>季节与环境</h3>
            {environment && (
              <div className="settings-form">
                <label>
                  当前月份（1-12）
                  <input
                    type="number"
                    min="1"
                    max="12"
                    value={environment.month ?? new Date().getMonth() + 1}
                    onChange={(event) =>
                      setEnvironment({ ...environment, month: Number(event.target.value) })
                    }
                  />
                </label>
                <label>
                  室外温度（℃）
                  <input
                    type="number"
                    step="0.1"
                    value={environment.outdoor_temp ?? 34}
                    onChange={(event) =>
                      setEnvironment({ ...environment, outdoor_temp: Number(event.target.value) })
                    }
                  />
                </label>
                <p className="hint">
                  当前生效值：月 {environment.month} · 室外 {environment.outdoor_temp}℃ ·
                  覆盖项 {Object.keys(environment.override || {}).length} 个
                </p>
                <button className="btn-primary" onClick={saveEnvironment}>
                  <Save size={14} /> 保存环境参数
                </button>
              </div>
            )}
          </section>
        </div>

        <section className="panel">
          <h3>注册新的设备类型（扩展性演示）</h3>
          <p className="hint">
            只提交能力描述，侧边栏、控制面板、3D 画布都会按配置自适应，不需要修改前端代码。
          </p>
          <form className="type-form" onSubmit={createType}>
            <div className="type-form-grid">
              <label>
                类型 key
                <input
                  value={typeForm.key}
                  onChange={(event) => setTypeForm({ ...typeForm, key: event.target.value })}
                  required
                />
              </label>
              <label>
                显示名称
                <input
                  value={typeForm.name}
                  onChange={(event) => setTypeForm({ ...typeForm, name: event.target.value })}
                  required
                />
              </label>
              <label>
                分类
                <input
                  value={typeForm.category}
                  onChange={(event) => setTypeForm({ ...typeForm, category: event.target.value })}
                />
              </label>
              <label>
                图标文字
                <input
                  value={typeForm.icon}
                  onChange={(event) => setTypeForm({ ...typeForm, icon: event.target.value })}
                />
              </label>
              <label>
                宽 / 高 / 深（cm）
                <div className="range-inputs">
                  <input
                    type="number"
                    value={typeForm.width}
                    onChange={(event) => setTypeForm({ ...typeForm, width: event.target.value })}
                  />
                  <input
                    type="number"
                    value={typeForm.height}
                    onChange={(event) => setTypeForm({ ...typeForm, height: event.target.value })}
                  />
                  <input
                    type="number"
                    value={typeForm.depth}
                    onChange={(event) => setTypeForm({ ...typeForm, depth: event.target.value })}
                  />
                </div>
              </label>
              <label>
                颜色
                <input
                  value={typeForm.color}
                  onChange={(event) => setTypeForm({ ...typeForm, color: event.target.value })}
                />
              </label>
            </div>
            <label>
              能力描述（JSON）
              <textarea
                rows={12}
                value={typeForm.capabilities}
                onChange={(event) => setTypeForm({ ...typeForm, capabilities: event.target.value })}
              />
            </label>
            <button className="btn-primary" type="submit">
              注册设备类型
            </button>
          </form>
        </section>

        {settings && (
          <details className="raw-settings">
            <summary>查看当前配置 JSON</summary>
            <pre>{JSON.stringify(settings, null, 2)}</pre>
          </details>
        )}
      </main>
    </div>
  );
}
