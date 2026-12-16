import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bolt, Check, Clapperboard } from 'lucide-react';

import AppNav from '../components/layout/AppNav';
import { ScenesPanel } from './Scenes';
import { AutomationsPanel } from './Automations';

const TABS = [
  { id: 'scenes', label: '一键场景', icon: Clapperboard },
  { id: 'automations', label: '自动化', icon: Bolt },
];

export default function Linkage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'automations' ? 'automations' : 'scenes';

  const selectTab = (next) => {
    setParams({ tab: next }, { replace: true });
  };

  return (
    <div className="app-page">
      <AppNav />
      <main className="page-body">
        <div className="page-heading">
          <div>
            <h2>智能联动</h2>
            <p>常用模式一键执行，条件规则自动运行，把场景和自动化集中在一个入口。</p>
          </div>
        </div>

        <div className="linkage-tabs" role="tablist" aria-label="智能联动视图">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              className={`linkage-tab lg-choice ${tab === id ? 'active' : ''}`}
              onClick={() => selectTab(id)}
              data-testid={`linkage-tab-${id}`}
            >
              {tab === id ? <Check size={14} /> : React.createElement(Icon, { size: 14 })}
              {label}
            </button>
          ))}
        </div>

        {tab === 'scenes' ? <ScenesPanel /> : <AutomationsPanel />}
      </main>
    </div>
  );
}
