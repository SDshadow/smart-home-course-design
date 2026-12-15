import {
  Bell,
  Bolt,
  Box,
  Boxes,
  Gauge,
  LayoutDashboard,
  Mic,
  Plug,
  ScrollText,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Thermometer,
} from 'lucide-react';

// Primary navigation: only the pages a household member uses day to day.
export const APP_LINKS = [
  { to: '/dashboard', label: '概览', icon: Gauge },
  { to: '/editor', label: '户型编辑', icon: LayoutDashboard },
  { to: '/devices', label: '设备中心', icon: SlidersHorizontal },
  { to: '/view3d', label: '3D 全景', icon: Box },
  { to: '/assist', label: '语音', icon: Mic },
  { to: '/entities', label: '实体', icon: Boxes },
  { to: '/linkage', label: '智能联动', icon: Bolt },
];

// Operations and configuration pages live in the “更多” menu so they do not
// crowd the primary navigation, while remaining available on direct routes.
export const MORE_LINKS = [
  { to: '/logbook', label: '日志', icon: ScrollText },
  { to: '/notifications', label: '通知', icon: Bell },
  { to: '/audit', label: '审计', icon: ShieldCheck, adminOnly: true },
  { to: '/environment', label: '环境', icon: Thermometer },
  { to: '/integrations', label: '集成', icon: Plug },
  { to: '/settings', label: '设置', icon: Settings },
];
