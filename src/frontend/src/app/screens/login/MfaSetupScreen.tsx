import { useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { navigate } from '../../../hooks/useRoute';
import { errorMessage } from '../../../services/apiError';
import AuthLayout from './AuthLayout';

export default function MfaSetupScreen() {
  const api = useApi();
  const { logout, updateUser } = useAuth();
  const [password, setPassword] = useState('');
  const [setup, setSetup] = useState<{ secret: string; qr_base64: string } | null>(null);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      if (!setup) {
        setSetup(await api.auth.startMfa(password));
        setPassword('');
      } else {
        updateUser(await api.auth.confirmMfa(code));
        setSetup(null);
        setCode('');
        navigate('/settings', { replace: true });
      }
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 id="auth-title">Set up your authenticator</h1>
      {problem && <Notice tone="error">{problem}</Notice>}
      <form onSubmit={(event) => void submit(event)}>
        {setup ? (
          <>
            <p>In your authenticator app, add an account and scan this code.</p>
            <img src={`data:image/svg+xml;base64,${setup.qr_base64}`}
              alt="Authenticator setup QR code" width={180} height={180} />
            <details>
              <summary>Enter the setup key manually</summary>
              <p>Choose a time-based account and enter <code>{setup.secret}</code>.</p>
            </details>
            <TextField label="Six-digit code" value={code} onChange={(event) => setCode(event.target.value)}
              inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required />
          </>
        ) : (
          <TextField label="Current password" value={password} onChange={(event) => setPassword(event.target.value)}
            autoComplete="current-password" type="password" maxLength={128} required />
        )}
        <Button type="submit" disabled={busy}>{setup ? 'Verify code' : 'Get setup QR code'}</Button>
        <Button type="button" variant="ghost" disabled={busy} onClick={() => void logout()}>Sign out</Button>
      </form>
    </AuthLayout>
  );
}
