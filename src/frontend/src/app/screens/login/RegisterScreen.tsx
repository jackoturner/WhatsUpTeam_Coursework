import { useState } from 'react';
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
import styles from './LoginScreen.module.css';

export default function RegisterScreen() {
  const api = useApi();
  const { updateUser } = useAuth();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get('password') ?? '');
    if (password !== form.get('passwordConfirmation')) {
      setError('The passwords do not match.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const user = await api.auth.register({
        organisationName: String(form.get('organisationName') ?? '').trim(),
        displayName: String(form.get('displayName') ?? '').trim(),
        email: String(form.get('email') ?? '').trim(),
        password,
      });
      updateUser(user);
      navigate('/admin/users', { replace: true });
    } catch (problem) {
      setError(errorMessage(problem));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout>
      <h1 id="auth-title">Register an organisation</h1>
      <p className={styles.formSubtitle}>Create a workspace and its first organisation administrator. You can assign more administrators in User Management.</p>
      {error && <Notice tone="error">{error}</Notice>}
      <form onSubmit={(event) => void submit(event)} aria-label="Register an organisation">
        <TextField label="Organisation name" name="organisationName" autoComplete="organization" maxLength={100} required />
        <TextField label="Administrator name" name="displayName" autoComplete="name" maxLength={100} required />
        <TextField label="Administrator email" name="email" type="email" autoComplete="username" maxLength={254} required />
        <TextField label="Password" name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128} hint="At least 12 characters." required />
        <TextField label="Confirm password" name="passwordConfirmation" type="password" autoComplete="new-password" minLength={12} maxLength={128} required />
        <Button className={styles.submit} type="submit" disabled={submitting}>
          {submitting ? 'Creating organisation…' : 'Create organisation'}
        </Button>
      </form>
      <p className={styles.authSwitch}>Already have an account? <Link to="/login">Sign in</Link></p>
    </AuthLayout>
  );
}
