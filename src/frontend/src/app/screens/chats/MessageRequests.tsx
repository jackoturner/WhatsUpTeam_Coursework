import { useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import type { ExternalDecision, ExternalThread } from '../../../types/api';
import styles from '../external/ExternalMessages.module.css';

const statusText = {
  pending: 'Awaiting acceptance', accepted: 'Accepted', declined: 'Declined',
  cancelled: 'Cancelled', revoked: 'Revoked', blocked: 'Blocked',
};

export default function MessageRequests({ initialTab, threads, onClose, onUpdate, onOpen }: {
  initialTab: 'incoming' | 'sent';
  threads: ExternalThread[];
  onClose(): void;
  onUpdate(thread: ExternalThread): void;
  onOpen(id: number): void;
}) {
  const api = useApi();
  const { handleError } = useAuth();
  const [incoming, setIncoming] = useState(initialTab === 'incoming');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [reportingId, setReportingId] = useState<number | null>(null);
  const [reason, setReason] = useState('');
  const requests = threads.filter((thread) => thread.incoming === incoming);

  async function decide(thread: ExternalThread, decision: ExternalDecision) {
    setBusy(true);
    setProblem(null);
    try {
      onUpdate(await api.external.decide(thread.id, decision));
      if (decision === 'accepted') onOpen(thread.id);
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function reportRequest(event: FormEvent, threadId: number) {
    event.preventDefault();
    if (busy || reason.trim() === '') return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      onUpdate(await api.external.reportRequest(threadId, reason.trim()));
      setReportingId(null);
      setReason('');
      setNotice('Request declined and reported to your organisation administrators.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open title="Message requests" onClose={() => { if (!busy) onClose(); }}>
      <div className={styles.actions} aria-label="Request direction">
        <Button variant={incoming ? 'primary' : 'ghost'} aria-pressed={incoming} onClick={() => setIncoming(true)}>Incoming</Button>
        <Button variant={incoming ? 'ghost' : 'primary'} aria-pressed={!incoming} onClick={() => setIncoming(false)}>Sent</Button>
      </div>
      {problem !== null && <Notice tone="error">{problem}</Notice>}
      {notice !== null && <Notice tone="success">{notice}</Notice>}
      {requests.length === 0 && <p>No {incoming ? 'incoming' : 'sent'} requests.</p>}
      <ul className={styles.list}>
        {requests.map((thread) => (
          <li className={styles.requestCard} key={thread.id}>
            <strong>{thread.contact}</strong>
            <span>{thread.organisation ?? thread.address}</span>
            <span>{statusText[thread.status]}</span>
            {thread.introduction !== null && <blockquote className={styles.requestNote}>{thread.introduction}</blockquote>}
            {thread.status === 'accepted' && <Button variant="ghost" onClick={() => onOpen(thread.id)}>Open conversation</Button>}
            {thread.status === 'pending' && (incoming ? (
              <>
                <p>Accepting lets this contact exchange text messages with you. Your internal workspace stays private.</p>
                <div className={styles.actions}>
                  <Button variant="ghost" disabled={busy} onClick={() => {
                    setProblem(null);
                    setReportingId(thread.id);
                    setReason('');
                  }}>Report request</Button>
                  <Button variant="ghost" disabled={busy} onClick={() => void decide(thread, 'declined')}>Decline</Button>
                  <Button disabled={busy} onClick={() => void decide(thread, 'accepted')}>Accept request</Button>
                </div>
                {reportingId === thread.id && (
                  <form className={styles.reportForm} onSubmit={(event) => void reportRequest(event, thread.id)}>
                    <label className={styles.field}>Reason for reporting
                      <textarea value={reason} onChange={(event) => setReason(event.target.value)}
                        rows={3} maxLength={500} required disabled={busy} />
                    </label>
                    <div className={styles.actions}>
                      <Button variant="ghost" disabled={busy} onClick={() => setReportingId(null)}>Cancel report</Button>
                      <Button type="submit" disabled={busy || reason.trim() === ''}>Report and decline</Button>
                    </div>
                  </form>
                )}
              </>
            ) : <Button variant="ghost" disabled={busy} onClick={() => void decide(thread, 'cancelled')}>Cancel request</Button>)}
          </li>
        ))}
      </ul>
    </Modal>
  );
}
