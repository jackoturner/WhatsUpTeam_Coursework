import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { EXTERNAL_INTRODUCTION_MAX_LENGTH } from '../../../types/api';
import type { Contact, ExternalThread } from '../../../types/api';
import styles from '../external/ExternalMessages.module.css';

interface Props {
  domain: string | null;
  onClose(): void;
  onInternal(id: number): void;
  onExternal(thread: ExternalThread): void;
}

export default function NewMessageDialog({ domain, onClose, onInternal, onExternal }: Props) {
  const api = useApi();
  const { handleError } = useAuth();
  const [contacts, setContacts] = useState<Contact[] | null>(null);
  const [query, setQuery] = useState('');
  const [introduction, setIntroduction] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.contacts.list()
      .then((items) => { if (active) setContacts(items); })
      .catch((error: unknown) => { if (active) setProblem(handleError(error)); });
    return () => { active = false; };
  }, [api, handleError]);

  const needle = query.trim().toLowerCase();
  const recipientDomain = needle.split('@')[1];
  const exactAddress = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(needle);
  const exactContact = (contacts ?? []).find((item) => item.email === needle);
  const matches = (contacts ?? []).filter((item) =>
    item.display_name.toLowerCase().includes(needle) || item.email?.includes(needle),
  ).slice(0, 8);
  const external = contacts !== null && exactAddress && exactContact === undefined && recipientDomain !== domain;

  async function start(contact?: Contact) {
    if (busy || (contact === undefined && !external)) return;
    setBusy(true);
    setProblem(null);
    try {
      if (contact !== undefined) onInternal((await api.chats.startDirect(contact.id)).id);
      else onExternal(await api.external.requestContact(needle, introduction.trim()));
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void start(exactContact);
  }

  return (
    <Modal open title="New message" onClose={() => { if (!busy) onClose(); }}>
      <form onSubmit={submit}>
        <TextField label="To" placeholder="Search a name or enter a full email address"
          autoComplete="off" maxLength={254} value={query} onChange={(event) => setQuery(event.target.value)} />
        {problem !== null && <Notice tone="error">{problem}</Notice>}
        {contacts === null && problem === null && <p aria-busy="true">Loading colleagues…</p>}
        {matches.length > 0 && (
          <>
            <h3>Your organisation</h3>
            <ul className={styles.list}>
              {matches.map((contact) => (
                <li key={contact.id}>
                  <button type="button" className={styles.thread} disabled={busy} onClick={() => void start(contact)}>
                    <strong>{contact.display_name}</strong>
                    {contact.email && <span>{contact.email}</span>}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        {external && (
          <div className={styles.requestActions}>
            <Notice>Your note is visible with the request. Further messages require acceptance.</Notice>
            <label className={styles.field}>
              Message (optional)
              <textarea value={introduction} onChange={(event) => setIntroduction(event.target.value)}
                maxLength={EXTERNAL_INTRODUCTION_MAX_LENGTH} rows={3} disabled={busy || domain === null} />
            </label>
            <small>{introduction.length}/{EXTERNAL_INTRODUCTION_MAX_LENGTH} characters</small>
            <Button type="submit" disabled={busy || domain === null}>Send conversation request</Button>
            {domain === null && <p>Your account email must use your workspace's registered domain to send external requests.</p>}
          </div>
        )}
        {!external && needle !== '' && matches.length === 0 && contacts !== null && (
          <p>No colleagues matched. Enter the full email address for an external contact.</p>
        )}
      </form>
    </Modal>
  );
}
