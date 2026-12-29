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

export default function OrganisationLinkScreen({ activate }: { activate: boolean }) {
  const { updateUser } = useAuth();
  const api = useApi();
  const [token] = useState(() => window.location.hash.slice(1));
  const [busy, setBusy] = useState(false);
  const [verified, setVerified] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (token) window.history.replaceState(null, '', window.location.pathname);
  }, [token]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get('password') ?? '');
    if (activate && password !== form.get('confirmation')) {
      setProblem('The passwords do not match.');
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      if (activate) {
        updateUser(await api.auth.activateOrganisation(token, String(form.get('displayName') ?? '').trim(), password));
        navigate('/account/authenticator', { replace: true });
      } else {
        await api.auth.verifyOrganisation(token);
        setVerified(true);
      }
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 id="auth-title">{activate ? 'Set up your administrator account' : 'Verify your work email'}</h1>
      {problem && <Notice tone="error">{problem}</Notice>}
      {verified && <Notice tone="success">Email verified. Watch your inbox for the setup link after your business is approved.</Notice>}
      {!token && <Notice tone="warning">Open the complete link from your organisation registration email.</Notice>}
      {token && !verified && <form onSubmit={(event) => void submit(event)}>
        {activate && <>
          <TextField label="Your name" name="displayName" autoComplete="name" maxLength={100} required />
          <TextField label="Password" name="password" type="password" autoComplete="new-password"
            minLength={12} maxLength={128} required />
          <TextField label="Confirm password" name="confirmation" type="password" autoComplete="new-password"
            minLength={12} maxLength={128} required />
        </>}
        <Button type="submit" disabled={busy}>{activate ? 'Continue to authenticator setup' : 'Verify email'}</Button>
      </form>}
      <p><Link to="/login">Back to sign in</Link></p>
    </AuthLayout>
  );
}
