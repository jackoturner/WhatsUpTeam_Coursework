import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import type { ExternalPolicy, ExternalPolicyMode } from '../../../types/api';
import styles from './ExternalMessages.module.css';

const modes: { value: ExternalPolicyMode; label: string }[] = [
  { value: 'disabled', label: 'Disable external messaging' },
  { value: 'trusted', label: 'Allow trusted organisations only' },
  { value: 'registered', label: 'Allow all registered organisations' },
];

export default function ExternalAccessPanel() {
  const api = useApi();
  const { handleError } = useAuth();
  const [policy, setPolicy] = useState<ExternalPolicy | null>(null);
  const [mode, setMode] = useState<ExternalPolicyMode>('registered');
  const [trusted, setTrusted] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState(false);

  useEffect(() => {
    let active = true;
    api.external.policy()
      .then((item) => {
        if (!active) return;
        setPolicy(item);
        setMode(item.mode);
        setTrusted(item.trusted_domains);
      })
      .catch((error: unknown) => { if (active) setProblem(handleError(error)); });
    return () => { active = false; };
  }, [api, handleError]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setProblem(null);
    setNotice(false);
    try {
      const updated = await api.external.updatePolicy(mode, trusted);
      setPolicy(updated);
      setMode(updated.mode);
      setTrusted(updated.trusted_domains);
      setNotice(true);
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setSaving(false);
    }
  }

  if (policy === null) return problem ? <Notice tone="error">{problem}</Notice> : <p aria-busy="true">Loading external access…</p>;

  return (
    <form className={styles.page} onSubmit={(event) => void save(event)}>
      <div>
        <h2>External access</h2>
        <p>Control which registered organisations your members can exchange messages with.</p>
      </div>
      {problem !== null && <Notice tone="error">{problem}</Notice>}
      {notice && <Notice tone="success">External access policy saved.</Notice>}
      <fieldset className={styles.requestCard} disabled={saving}>
        <legend>External communication policy</legend>
        {modes.map((item) => (
          <label key={item.value}>
            <input type="radio" name="policy" checked={mode === item.value} onChange={() => setMode(item.value)} /> {item.label}
          </label>
        ))}
      </fieldset>
      <fieldset className={styles.requestCard} disabled={saving || mode !== 'trusted'}>
        <legend>Trusted organisations</legend>
        {policy.registered_domains.length === 0 && <p>No external domains are registered.</p>}
        {policy.registered_domains.map((domain) => (
          <label key={domain}>
            <input type="checkbox" checked={trusted.includes(domain)}
              onChange={(event) => setTrusted(event.target.checked ? [...trusted, domain] : trusted.filter((item) => item !== domain))} /> {domain}
          </label>
        ))}
      </fieldset>
      <Notice>Recipient consent is required. External chats support text only. Requests, decisions, and policy changes are audited.</Notice>
      <div><Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save policy'}</Button></div>
    </form>
  );
}
