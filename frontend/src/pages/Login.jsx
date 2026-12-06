import React, { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Home, Lock, User } from 'lucide-react';

import { useAuthStore } from '../store/useAuthStore';

export default function Login() {
  const { token, login, loading, error } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('admin123');

  if (token) return <Navigate to={location.state?.from || '/editor'} replace />;

  const submit = async (event) => {
    event.preventDefault();
    try {
      await login(username, password);
      navigate(location.state?.from || '/editor', { replace: true });
    } catch {
      /* error is shown from the store */
    }
  };

  return (
    <div className="login-page">
      <div className="login-orbit login-orbit-a" />
      <div className="login-orbit login-orbit-b" />
      <form className="login-card" onSubmit={submit}>
        <div className="login-brand">
          <span className="login-logo">
            <Home size={22} />
          </span>
          <div>
            <h1>Smart Home</h1>
            <p>智能家居系统 · 软件工程课程设计</p>
          </div>
        </div>

        <label className="login-field">
          <span>
            <User size={14} /> 用户名
          </span>
          <input
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            autoComplete="username"
            required
          />
        </label>

        <label className="login-field">
          <span>
            <Lock size={14} /> 密码
          </span>
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password"
            required
          />
        </label>

        {error && <div className="login-error">{error}</div>}

        <button className="btn-primary login-submit" type="submit" disabled={loading}>
          {loading ? '登录中…' : '进入系统'}
        </button>

        <div className="login-hint">
          演示账号：<code>admin / admin123</code> · <code>member / member123</code>
        </div>
      </form>
    </div>
  );
}
