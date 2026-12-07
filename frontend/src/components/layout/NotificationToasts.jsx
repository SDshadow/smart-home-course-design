import React, { useEffect } from 'react';
import { Bell, X } from 'lucide-react';

import { useDeviceStore } from '../../store/useDeviceStore';

export default function NotificationToasts() {
  const notifications = useDeviceStore((state) => state.notifications);
  const dismiss = useDeviceStore((state) => state.dismissNotification);

  useEffect(() => {
    if (notifications.length === 0) return undefined;
    const timer = window.setTimeout(() => {
      dismiss(notifications[notifications.length - 1].id);
    }, 6000);
    return () => window.clearTimeout(timer);
  }, [notifications, dismiss]);

  if (notifications.length === 0) return null;

  return (
    <div className="notification-stack">
      {notifications.slice(0, 4).map((item) => (
        <div key={item.id} className="notification-toast">
          <span className="notification-icon">
            <Bell size={15} />
          </span>
          <div>
            <strong>{item.title}</strong>
            <p>{item.message}</p>
          </div>
          <button className="btn-icon" onClick={() => dismiss(item.id)} aria-label="关闭通知">
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
