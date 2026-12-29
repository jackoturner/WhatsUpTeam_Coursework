import { useCallback, useEffect, useState } from 'react';
import Button from '../../../components/Button';
import Card from '../../../components/Card';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import type { ExternalReport } from '../../../types/api';
import styles from './ExternalMessages.module.css';

export default function ExternalReportsPanel() {
  const api = useApi();
  const { handleError } = useAuth();
  const [reports, setReports] = useState<ExternalReport[] | null>(null);
  const [selected, setSelected] = useState<ExternalReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [more, setMore] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async (before?: number) => {
    setProblem(null);
    try {
      const items = await api.external.reports(before);
      setReports((current) => before === undefined ? items : [...(current ?? []), ...items]);
      setMore(items.length === 50);
    } catch (error) {
      setProblem(handleError(error));
    }
  }, [api, handleError]);

  useEffect(() => { void load(); }, [load]);

  async function block(report: ExternalReport) {
    setBusy(true);
    setProblem(null);
    try {
      await api.external.blockUser(report.id);
      setSelected(null);
      setNotice(`${report.sender} blocked for this organisation.`);
      await load();
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.page}>
      <Button variant="ghost" onClick={() => void load()} disabled={busy}>Refresh external reports</Button>
      {problem !== null && selected === null && <Notice tone="error">{problem}</Notice>}
      {notice !== null && <Notice tone="success">{notice}</Notice>}
      {reports === null && problem === null && <p aria-busy="true">Loading external reports…</p>}
      {reports?.length === 0 && <p>No external requests or messages have been reported.</p>}
      {reports?.map((report) => (
        <Card key={report.id} title={report.sender}>
          <p>{report.kind === 'request' ? 'Message request' : 'Chat message'} reported by {report.reporter}</p>
          {report.body !== null
            ? <blockquote className={styles.requestNote}>{report.body}</blockquote>
            : <p>The request had no introductory message.</p>}
          <p><strong>Reason</strong> {report.reason}</p>
          {report.blocked ? <p>Domain blocked</p> : (
            <div className={styles.actions}>
              {report.user_blocked ? <span>User blocked</span> : (
                <Button variant="danger" onClick={() => { setProblem(null); setSelected(report); }}>Block user</Button>
              )}
            </div>
          )}
        </Card>
      ))}
      {more && reports && <Button variant="ghost" onClick={() => void load(reports.at(-1)?.id)}>Load earlier reports</Button>}
      <Modal open={selected !== null} title="Block external user" onClose={() => {
        if (!busy) { setSelected(null); setProblem(null); }
      }}>
        {selected !== null && (
          <>
            <p>Block <strong>{selected.sender}</strong> from sending or receiving new requests and messages with your organisation?</p>
            {problem !== null && <Notice tone="error">{problem}</Notice>}
            <Button variant="danger" disabled={busy} onClick={() => void block(selected)}>
              {busy ? 'Blocking…' : 'Confirm block'}
            </Button>
          </>
        )}
      </Modal>
    </div>
  );
}
