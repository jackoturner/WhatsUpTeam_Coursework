import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import type { ChatGroup, Contact } from '../../../types/api';
import styles from './ChatModals.module.css';

interface CreateGroupModalProps {
  open: boolean;
  onClose(): void;
  onCreated(group: ChatGroup): void;
}

export default function CreateGroupModal({ open, onClose, onCreated }: CreateGroupModalProps) {
  const api = useApi();
  const { handleError } = useAuth();
  const [name, setName] = useState('');
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loadingContacts, setLoadingContacts] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoadingContacts(true);
    setError(null);
    api.contacts
      .list()
      .then((items) => {
        if (active) setContacts(items);
      })
      .catch((err: unknown) => {
        if (active) setError(handleError(err));
      })
      .finally(() => {
        if (active) setLoadingContacts(false);
      });
    return () => {
      active = false;
    };
  }, [open, api, handleError]);

  function toggleMember(userId: number) {
    setSelectedIds((prev) =>
      prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId],
    );
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed === '' || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.groups.create(trimmed, selectedIds);
      setName('');
      setSelectedIds([]);
      onCreated(created);
      onClose();
    } catch (err) {
      setError(handleError(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open={open} title="Create Group" subtitle="Start a multi-member group conversation." onClose={onClose}>
      <form className={styles.stack} onSubmit={(event) => void submit(event)}>
        {error !== null && <Notice tone="error">{error}</Notice>}
        <TextField
          label="Group name"
          maxLength={100}
          required
          placeholder="e.g. Incident Response"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <fieldset className={styles.memberFieldset}>
          <legend>Select members (optional)</legend>
          {loadingContacts && <p className={styles.muted} aria-busy="true">Loading contacts…</p>}
          {!loadingContacts && contacts.length === 0 && (
            <p className={styles.muted}>No other active users available.</p>
          )}
          {!loadingContacts && contacts.length > 0 && (
            <div className={styles.checkboxList}>
              {contacts.map((contact) => (
                <label key={contact.id} className={styles.checkboxRow}>
                  <input
                    type="checkbox"
                    checked={selectedIds.includes(contact.id)}
                    onChange={() => toggleMember(contact.id)}
                  />
                  <span>
                    {contact.display_name} <small>@{contact.username}</small>
                  </span>
                </label>
              ))}
            </div>
          )}
        </fieldset>
        <div className={styles.footerActions}>
          <Button type="button" variant="ghost" disabled={submitting} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={submitting || name.trim() === ''}>
            {submitting ? 'Creating…' : 'Create Group'}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
