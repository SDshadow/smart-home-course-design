import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  Bolt,
  Boxes,
  Clapperboard,
  Gauge,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Mic,
  Plug,
  ScrollText,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Thermometer,
  Wifi,
  WifiOff,
} from 'lucide-react';

import { useAuthStore } from '../../store/useAuthStore';
import { useDeviceStore } from '../../store/useDeviceStore';
import { roleLabel, can } from '../../utils/permissions';

const links = [
  { to: '/dashboard', label: '概览', icon: Gauge },
  { to: '/editor', label: '户型编辑', icon: LayoutDashboard },
  { to: '/devices', label: '设备中心', icon: SlidersHorizontal },
  { to: '/areas', label: '区域', icon: MapIcon },
  { to: '/assist', label: '语音', icon: Mic },
  { to: '/entities', label: '实体', icon: Boxes },
  { to: '/scenes', label: '场景', icon: Clapperboard },
  { to: '/automations', label: '自动化', icon: Bolt },
  { to: '/logbook', label: '日志', icon: ScrollText },
  { to: '/notifications', label: '通知', icon: Bell },
  { to: '/audit', label: '审计', icon: ShieldCheck, adminOnly: true },
  { to: '/environment', label: '环境', icon: Thermometer },
  { to: '/integrations', label: '集成', icon: Plug },
  { to: '/settings', label: '设置', icon: Settings },
];

export default function AppNav() {
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const connected = useDeviceStore((state) => state.connected);
  const unread = useDeviceStore((state) => state.unreadNotifications);
  const navigate = useNavigate();

  return (
    <header className="app-nav">
      <NavLink to="/editor" className="app-nav-brand">
        <span className="app-nav-logo">智</span>
        <span>
          智居管家
          <small>智能家居控制台</small>
        </span>
      </NavLink>

      <nav className="app-nav-links">
        {links
          .filter((link) => !link.adminOnly || can(user, 'admin'))
          .map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => `app-nav-link ${isActive ? 'active' : ''}`}
          >
            {React.createElement(Icon, { size: 15 })}
            {label}
            {to === '/notifications' && unread > 0 && (
              <span className="nav-badge" data-testid="notification-badge">
                {unread > 99 ? '99+' : unread}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="app-nav-right">
        <span className={`ws-pill ${connected ? 'on' : 'off'}`}>
          {connected ? <Wifi size={13} /> : <WifiOff size={13} />}
          {connected ? '实时连接' : '连接中'}
        </span>
        <span className={`app-nav-user role-${user?.role || 'guest'}`}>
          <span className="role-badge" data-testid="role-badge">
            {roleLabel(user?.role)}
          </span>
          {user?.display_name || user?.username || '访客'}
        </span>
        <button
          className="btn-icon"
          title="退出登录"
          onClick={() => {
            logout();
            navigate('/login');
          }}
        >
          <LogOut size={15} />
        </button>
      </div>
    </header>
  );
}
