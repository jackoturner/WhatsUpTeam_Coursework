import { useState } from 'react';
import type { FormEvent } from 'react';
import Link from '../../../components/Link';
import AuthLayout from './AuthLayout';
import Button from '../../../components/Button';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { navigate } from '../../../hooks/useRoute';
import { errorMessage } from '../../../services/apiError';
import styles from './LoginScreen.module.css';

export default function LoginScreen({ search }: { search: URLSearchParams }) {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(email.trim(), password);
      navigate('/chats', { replace: true });
    } catch (loginError) {
      setError(errorMessage(loginError));
      setPassword('');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout>
    <h1 id="auth-title">Sign in to What&apos;s Up Teams</h1>
    <p className={styles.formSubtitle}>Access your organisation&apos;s secure messaging platform.</p>
    {search.get('expired') === '1' && (
      <Notice tone="warning">Your session has ended. Please sign in again.</Notice>
    )}
    {search.get('password_changed') === '1' && (
      <Notice tone="success">Password changed. Sign in with your new password.</Notice>
    )}
    <form onSubmit={(event) => void submit(event)} aria-label="Sign in">
      {error !== null && <Notice tone="error">{error}</Notice>}
      <label className={styles.field} htmlFor="login-email">
        <span>Email address</span>
        <span className={styles.inputWrap}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21a8 8 0 0 1 16 0" />
          </svg>
          <input
            id="login-email"
            name="email"
            type="email"
            autoComplete="username"
            maxLength={254}
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="Enter your email address"
          />
        </span>
      </label>
      <div className={styles.field}>
        <label htmlFor="login-password">Password</label>
        <span className={styles.inputWrap}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
            <rect x="4" y="10" width="16" height="11" rx="2" />
            <path d="M8 10V7a4 4 0 0 1 8 0v3" />
          </svg>
          <input
            id="login-password"
            name="password"
            type={passwordVisible ? 'text' : 'password'}
            autoComplete="current-password"
            maxLength={128}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Enter your password"
          />
          <button
            type="button"
            className={styles.passwordToggle}
            aria-label={passwordVisible ? 'Hide password' : 'Show password'}
            onClick={() => setPasswordVisible((visible) => !visible)}
          >
            {passwordVisible ? 'Hide' : 'Show'}
          </button>
        </span>
      </div>
      <Button className={styles.submit} type="submit" disabled={submitting}>
        {submitting ? 'Signing in…' : 'Sign in'}
      </Button>
    </form>
      <p className={styles.authSwitch}>New workspace? <Link to="/register">Register an organisation</Link></p>
    </AuthLayout>
  );
}
