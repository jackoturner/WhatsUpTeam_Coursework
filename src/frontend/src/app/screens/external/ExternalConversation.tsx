import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useChatActivity, useMarkConversationRead } from '../../../features/chat/ChatActivity';
import { useApi } from '../../../hooks/useApi';
import { isApiError } from '../../../services/apiError';
import { CHAT_MESSAGE_MAX_LENGTH } from '../../../types/api';
import type { ExternalMessage, ExternalThread } from '../../../types/api';
import { formatDateTime } from '../../../utils/format';
import styles from './ExternalMessages.module.css';

export default function ExternalConversation({ thread, visible, onChanged }: {
  thread: ExternalThread;
  visible: boolean;
  onChanged(): void;
}) {
  const threadId = thread.id;
  const api = useApi();
  const { handleError } = useAuth();
  const { markExternalRead } = useChatActivity();
  const [messages, setMessages] = useState<ExternalMessage[]>([]);
  const [more, setMore] = useState(false);
  const initialPageLoaded = useRef(false);
  const [draft, setDraft] = useState('');
  const [reason, setReason] = useState('');
  const [reporting, setReporting] = useState<ExternalMessage | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [working, setWorking] = useState(false);
  const [confirmRevoke, setConfirmRevoke] = useState(false);
  useMarkConversationRead(markExternalRead, threadId, messages.at(-1)?.id, visible);

  async function revoke() {
    setWorking(true);
    setProblem(null);
    try {
      await api.external.decide(threadId, 'revoked');
      setMessages([]);
      setConfirmRevoke(false);
      onChanged();
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setWorking(false);
    }
  }

  const load = useCallback(async (beforeId?: number) => {
    try {
      const batch = await api.external.messages(threadId, beforeId);
      setMessages((current) => {
        const merged = new Map([...current, ...batch].map((item) => [item.id, item]));
        return [...merged.values()].sort((left, right) => left.id - right.id);
      });
      if (beforeId !== undefined || !initialPageLoaded.current) setMore(batch.length === 50);
      initialPageLoaded.current = true;
    } catch (error) {
      if (isApiError(error, 'forbidden')) setMessages([]);
      setProblem(handleError(error));
    }
  }, [api, handleError, threadId]);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => { if (!document.hidden) void load(); }, 12000);
    return () => window.clearInterval(timer);
  }, [load, thread.last_message_id]);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (working || draft.trim() === '') return;
    setWorking(true);
    setProblem(null);
    try {
      const message = await api.external.send(threadId, draft.trim());
      setMessages((current) => current.some((item) => item.id === message.id) ? current : [...current, message]);
      setDraft('');
      onChanged();
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setWorking(false);
    }
  }

  async function submitReport(event: FormEvent) {
    event.preventDefault();
    if (reporting === null || working || reason.trim() === '') return;
    setWorking(true);
    setProblem(null);
    try {
      await api.external.report(threadId, reporting.id, reason.trim());
      setReporting(null);
      setNotice('Message reported to your organisation administrators.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setWorking(false);
    }
  }

  return (
    <>
      <Notice>External conversation with {thread.organisation ?? thread.address ?? thread.contact}. This chat supports text only.</Notice>
      <Button variant="ghost" onClick={() => setConfirmRevoke(true)}>Revoke connection</Button>
      {problem !== null && reporting === null && !confirmRevoke && <Notice tone="error">{problem}</Notice>}
      {notice !== null && <Notice tone="success">{notice}</Notice>}
      {more && messages[0] && <Button variant="ghost" onClick={() => void load(messages[0].id)}>Load earlier messages</Button>}
      <ul className={styles.messages} aria-label="External conversation" aria-live="polite">
        {messages.map((message) => (
          <li key={message.id} className={message.is_mine ? styles.ownMessage : undefined}>
            <small>{message.is_mine ? 'You · ' : ''}{formatDateTime(message.created_at)}</small>
            <p>{message.body}</p>
            {!message.is_mine && <Button variant="ghost" onClick={() => {
              setReason('');
              setProblem(null);
              setReporting(message);
            }}>Report message</Button>}
          </li>
        ))}
      </ul>
      <form className={styles.fields} onSubmit={(event) => void send(event)}>
        <label className={styles.field}>Message
          <textarea value={draft} onChange={(event) => setDraft(event.target.value)} disabled={working} maxLength={CHAT_MESSAGE_MAX_LENGTH} rows={2} required />
        </label>
        <Button type="submit" disabled={working || draft.trim() === ''}>Send</Button>
      </form>
      <Modal open={confirmRevoke} title="Revoke connection" onClose={() => { if (!working) setConfirmRevoke(false); }}>
        <p>Neither participant will be able to open this conversation or send new messages after revocation.</p>
        {problem !== null && <Notice tone="error">{problem}</Notice>}
        <Button variant="danger" disabled={working} onClick={() => void revoke()}>Confirm revocation</Button>
      </Modal>
      <Modal open={reporting !== null} title="Report external message" onClose={() => {
        if (!working) { setReporting(null); setProblem(null); }
      }}>
        {reporting && <blockquote>{reporting.body}</blockquote>}
        {problem !== null && <Notice tone="error">{problem}</Notice>}
        <form className={styles.fields} onSubmit={(event) => void submitReport(event)}>
          <label className={styles.field}>Reason
            <textarea value={reason} onChange={(event) => setReason(event.target.value)} rows={3} maxLength={500} required />
          </label>
          <Button type="submit" disabled={working || reason.trim() === ''}>Submit report</Button>
        </form>
      </Modal>
    </>
  );
}
