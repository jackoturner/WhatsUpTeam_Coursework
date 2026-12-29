import { useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Link from '../../../components/Link';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useApi } from '../../../hooks/useApi';
import { errorMessage } from '../../../services/apiError';
import AuthLayout from './AuthLayout';
import styles from './LoginScreen.module.css';

export default function RegisterScreen() {
  const api = useApi();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setSubmitting(true);
    setError(null);
    try {
      await api.auth.register({
        organisationName: String(form.get('organisationName') ?? '').trim(),
        email: String(form.get('email') ?? '').trim(),
        businessAddress: String(form.get('businessAddress') ?? '').trim(),
        registryJurisdiction: String(form.get('registryJurisdiction') ?? '').trim(),
        registryNumber: String(form.get('registryNumber') ?? '').trim(),
      });
      setSubmitted(true);
    } catch (problem) {
      setError(errorMessage(problem));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout>
      <h1 id="auth-title">Register an organisation</h1>
      <p className={styles.formSubtitle}>Verify your work email and submit your business for review. After approval you can set up the first administrator account.</p>
      {error && <Notice tone="error">{error}</Notice>}
      {submitted ? (
        <Notice tone="success">If your application can proceed, look for the verification link in your work inbox.</Notice>
      ) : <form onSubmit={(event) => void submit(event)} aria-label="Register an organisation">
        <TextField label="Organisation name" name="organisationName" autoComplete="organization" maxLength={100} required />
        <TextField label="Work email address" name="email" type="email" autoComplete="email" maxLength={254} required />
        <TextField label="Registered business address" name="businessAddress" autoComplete="street-address" maxLength={255} required />
        <TextField label="Business registry and jurisdiction" name="registryJurisdiction" maxLength={100}
          hint="For example, Companies House, United Kingdom." required />
        <TextField label="Business registration number" name="registryNumber" maxLength={80} required />
        <Button className={styles.submit} type="submit" disabled={submitting}>
          {submitting ? 'Submitting…' : 'Submit application'}
        </Button>
      </form>}
      <p className={styles.authSwitch}>Already have an account? <Link to="/login">Sign in</Link></p>
    </AuthLayout>
  );
}
