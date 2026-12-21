import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Link from '../../../components/Link';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { navigate } from '../../../hooks/useRoute';
import { errorMessage } from '../../../services/apiError';
import AuthLayout from './AuthLayout';

export default function AccountLinkScreen() {
  const api = useApi();
  const { logout } = useAuth();
  const [token] = useState(() => window.location.hash.slice(1));
  const [value, setValue] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (token) window.history.replaceState(null, '', window.location.pathname + window.location.search);
  }, [token]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setProblem(null);
    if (value !== confirmation) {
      setProblem('The passwords do not match.');
      return;
    }
    setBusy(true);
    try {
      await api.auth.completeAccountLink(token, value);
      await logout().catch(() => undefined);
      navigate('/login?password_changed=1', { replace: true });
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 id="auth-title">Set your password</h1>
      {problem && <Notice tone="error">{problem}</Notice>}
      {!token && <Notice tone="warning">Open the link from your invitation or password reset email.</Notice>}
      {token && (
        <form onSubmit={(event) => void submit(event)}>
          <TextField label="New password" type="password" autoComplete="new-password" minLength={12} maxLength={128}
            value={value} required onChange={(event) => setValue(event.target.value)} />
          <TextField label="Confirm password" type="password" autoComplete="new-password" minLength={12} maxLength={128}
            value={confirmation} required onChange={(event) => setConfirmation(event.target.value)} />
          <Button type="submit" disabled={busy}>Set password</Button>
        </form>
      )}
      <p><Link to="/login">Back to sign in</Link></p>
    </AuthLayout>
  );
}
