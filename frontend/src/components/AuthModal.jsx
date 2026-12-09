import React, { useState } from 'react';
import { Lock, X, FlaskConical, ShieldCheck } from 'lucide-react';
import { fetchCurrentUser, loginUser } from '../api';
import './AuthModal.css';

export default function AuthModal({ isOpen, onClose, onLoginSuccess }) {
  const showDemoAccounts = import.meta.env.VITE_ENABLE_DEMO_ACCOUNTS !== 'false' && !import.meta.env.PROD;
  const [username, setUsername] = useState(showDemoAccounts ? 'researcher_demo' : '');
  const [password, setPassword] = useState(showDemoAccounts ? 'DemoResearcher2026!' : '');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      const data = await loginUser(username.trim(), password);
      const user = data.user || (await fetchCurrentUser()) || { username: username.trim(), role: 'researcher' };
      onLoginSuccess(user);
      onClose();
    } catch (err) {
      setError(err.message || 'Login failed. Please check credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleQuickFill = (u, p) => {
    setUsername(u);
    setPassword(p);
    setError(null);
  };

  return (
    <div className="auth-modal-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="auth-modal-title">
      <div className="auth-modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="auth-modal-header">
          <div className="auth-modal-title-row">
            <Lock size={17} strokeWidth={2} className="auth-modal-icon" aria-hidden="true" />
            <h3 id="auth-modal-title">Principal Authentication</h3>
          </div>
          <button type="button" className="auth-close-btn" onClick={onClose} aria-label="Close sign in dialog">
            <X size={17} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="auth-modal-form">
          {error && <div className="auth-error-banner" role="alert">{error}</div>}

          <div className="auth-form-field">
            <label htmlFor="auth-username">Username</label>
            <input
              id="auth-username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="e.g. researcher_demo"
              required
            />
          </div>

          <div className="auth-form-field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              required
            />
          </div>

          {showDemoAccounts && (
            <div className="auth-quick-fill">
              <span>Quick Fill Demo Accounts</span>
              <div className="auth-quick-buttons">
                <button
                  type="button"
                  className="btn-quick-fill"
                  onClick={() => handleQuickFill('researcher_demo', 'DemoResearcher2026!')}
                >
                  <FlaskConical size={14} strokeWidth={2} aria-hidden="true" />
                  <span>Researcher</span>
                </button>
                <button
                  type="button"
                  className="btn-quick-fill"
                  onClick={() => handleQuickFill('admin_demo', 'DemoAdmin2026!')}
                >
                  <ShieldCheck size={14} strokeWidth={2} aria-hidden="true" />
                  <span>Admin</span>
                </button>
              </div>
            </div>
          )}

          <div className="auth-modal-actions">
            <button type="button" className="btn-auth-cancel" onClick={onClose} disabled={isLoading}>
              Cancel
            </button>
            <button type="submit" className="btn-auth-submit" disabled={isLoading}>
              {isLoading ? 'Authenticating...' : 'Sign In'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
