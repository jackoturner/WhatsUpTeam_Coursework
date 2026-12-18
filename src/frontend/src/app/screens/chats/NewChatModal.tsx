import { useEffect, useMemo, useState } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import type { ChatConversation, Contact } from '../../../types/api';
import styles from './ChatModals.module.css';

interface NewChatModalProps {
  open: boolean;
  onClose(): void;
  onStarted(conversation: ChatConversation): void;
}

export default function NewChatModal({ open, onClose, onStarted }: NewChatModalProps) {
  const api = useApi();
  const { handleError } = useAuth();
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState('');
  const [startingId, setStartingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let active = true;
    setLoading(true);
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
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, api, handleError]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (needle === '') return contacts;
    return contacts.filter(
      (c) => c.display_name.toLowerCase().includes(needle) || c.username.toLowerCase().includes(needle),
    );
  }, [contacts, query]);

  async function startDirect(contact: Contact) {
    setStartingId(contact.id);
    setError(null);
    try {
      const conversation = await api.chats.startDirect(contact.id);
      onStarted(conversation);
      onClose();
    } catch (err) {
      setError(handleError(err));
    } finally {
      setStartingId(null);
    }
  }

  return (
    <Modal open={open} title="New Direct Chat" subtitle="Message a colleague in your organisation." onClose={onClose}>
      <div className={styles.stack}>
        <label className="visually-hidden" htmlFor="new-chat-search">Search colleagues</label>
        <input
          id="new-chat-search"
          type="search"
          className={styles.searchInput}
          placeholder="Search by name or @username…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {error !== null && <Notice tone="error">{error}</Notice>}
        {loading && <p className={styles.muted} aria-busy="true">Loading colleagues…</p>}
        {!loading && filtered.length === 0 && (
          <p className={styles.muted}>No active colleagues found.</p>
        )}
        {!loading && filtered.length > 0 && (
          <ul className={styles.contactList}>
            {filtered.map((contact) => (
              <li key={contact.id} className={styles.contactRow}>
                <div>
                  <strong>{contact.display_name}</strong>
                  <span className={styles.username}>@{contact.username}</span>
                </div>
                <Button
                  type="button"
                  disabled={startingId !== null}
                  onClick={() => void startDirect(contact)}
                >
                  {startingId === contact.id ? 'Opening…' : 'Chat'}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Modal>
  );
}
