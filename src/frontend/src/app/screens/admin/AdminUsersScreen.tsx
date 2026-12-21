import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import PageHeader from '../../../components/PageHeader';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { ROLE_LABELS, ROLES } from '../../../types/api';
import type { ManagedUser, Role } from '../../../types/api';
import styles from './AdminUsersScreen.module.css';

type Load<T> =
  | { status: 'loading' }
  | { status: 'ready'; items: T[] }
  | { status: 'error'; text: string };
type UserEdit = { user: ManagedUser; role: Role; accountStatus: string; email: string };
const PAGE_SIZE = 10;

function accountStatus(user: ManagedUser): string {
  return user.is_invited ? 'invited' : user.is_active ? 'active' : 'inactive';
}

export default function AdminUsersScreen() {
  const api = useApi();
  const { handleError, state } = useAuth();
  const canAssignRoles = state.status === 'authenticated' && state.user.role === 'org_admin';
  const [load, setLoad] = useState<Load<ManagedUser>>({ status: 'loading' });
  const [editing, setEditing] = useState<UserEdit | null>(null);
  const [recoveryTarget, setRecoveryTarget] = useState<ManagedUser | null>(null);
  const [verificationReference, setVerificationReference] = useState('');
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [role, setRole] = useState<Role>('employee');
  const [query, setQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [page, setPage] = useState(0);
  const [showCreate, setShowCreate] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function refresh() {
    const users = await api.admin.listUsers();
    setLoad({ status: 'ready', items: users });
  }

  useEffect(() => {
    let active = true;
    api.admin.listUsers()
      .then((users) => {
        if (!active) return;
        setLoad({ status: 'ready', items: users });
      })
      .catch((error: unknown) => {
        if (active) setLoad({ status: 'error', text: handleError(error) });
      });
    return () => {
      active = false;
    };
  }, [api, handleError]);

  const filteredUsers = useMemo(() => {
    if (load.status !== 'ready') return [];
    const needle = query.trim().toLowerCase();
    return load.items.filter((user) => {
      const matchesQuery = needle === ''
        || user.display_name.toLowerCase().includes(needle)
        || user.email?.toLowerCase().includes(needle) === true;
      const matchesRole = roleFilter === 'all' || user.role === roleFilter;
      const matchesStatus = statusFilter === 'all' || statusFilter === accountStatus(user);
      return matchesQuery && matchesRole && matchesStatus;
    });
  }, [load, query, roleFilter, statusFilter]);
  const pageCount = Math.max(1, Math.ceil(filteredUsers.length / PAGE_SIZE));
  const pageUsers = filteredUsers.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.admin.createUser({ email, displayName, role });
      await refresh();
      setEmail('');
      setDisplayName('');
      setRole('employee');
      setShowCreate(false);
      setPage(0);
      setNotice('Invitation queued for delivery.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function saveUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editing === null) return;
    const { user, role, accountStatus: nextStatus, email } = editing;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      const assignedEmail = email.trim();
      await api.admin.updateUser(user.id, {
        role: role !== user.role ? role : undefined,
        isActive: nextStatus !== accountStatus(user) ? nextStatus === 'active' : undefined,
        email: assignedEmail || undefined,
      });
      await refresh();
      setEditing(null);
      setNotice(`Updated ${user.display_name}.`);
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function resendInvitation(userId: number) {
    setBusy(true);
    setNotice(null);
    setProblem(null);
    try {
      await api.admin.resendInvitation(userId);
      setNotice('New invitation queued for delivery.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function sendRecovery(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (recoveryTarget === null) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.admin.recoverEmployee(recoveryTarget.id, verificationReference.trim());
      setRecoveryTarget(null);
      setNotice('Recovery link queued for the employee’s work email.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  function closeUserDialog() {
    if (busy) return;
    setEditing(null);
    setShowCreate(false);
    setProblem(null);
  }

  const activeCount = load.status === 'ready' ? load.items.filter((user) => user.is_active).length : 0;
  const managerCount = load.status === 'ready' ? load.items.filter((user) => user.role === 'group_manager').length : 0;
  const adminCount = load.status === 'ready' ? load.items.filter((user) => user.role === 'org_admin' && user.is_active).length : 0;

  return (
    <div className={styles.page}>
      <PageHeader
        title="User management"
        description="Manage organisation members, roles and account status."
        action={<Button onClick={() => { setProblem(null); setShowCreate(true); }}>Invite user</Button>}
        icon={<><circle cx="9" cy="8" r="3" /><path d="M3 20v-1a6 6 0 0 1 12 0v1zM17 8h4M19 6v4M17 16h4" /></>}
      />
      {!showCreate && editing === null && recoveryTarget === null && problem !== null && (
        <p className={styles.error} role="alert">{problem}</p>
      )}
      {notice !== null && <p className={styles.success} role="status">{notice}</p>}

      <div className={styles.contentGrid}>
        <section className={styles.card} aria-label="Organisation users">
          <div className={styles.filters}>
            <label className="visually-hidden" htmlFor="user-search">Search users</label>
            <input
              id="user-search"
              className={styles.search}
              type="search"
              placeholder="Search name or email"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setPage(0);
              }}
            />
            <label className="visually-hidden" htmlFor="user-role-filter">Filter users by role</label>
            <select id="user-role-filter" className={styles.filterSelect} value={roleFilter} onChange={(event) => { setRoleFilter(event.target.value); setPage(0); }}>
              <option value="all">All roles</option>
              {(canAssignRoles ? ROLES : ['employee'] as const).map((item) => (
                <option key={item} value={item}>{ROLE_LABELS[item]}</option>
              ))}
            </select>
            <label className="visually-hidden" htmlFor="user-status-filter">Filter users by status</label>
            <select id="user-status-filter" className={styles.filterSelect} value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setPage(0); }}>
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="invited">Invited</option>
              <option value="inactive">Disabled</option>
            </select>
          </div>

          {load.status === 'loading' && <p aria-busy="true">Loading users…</p>}
          {load.status === 'error' && <p className={styles.error} role="alert">{load.text}</p>}
          {load.status === 'ready' && (
            <>
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead><tr><th scope="col">User</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead>
                  <tbody>
                    {pageUsers.map((user) => (
                      <tr key={user.id}>
                        <td className={styles.userName}>
                          <strong>{user.display_name}</strong>
                          <span>{user.email ?? "Email not assigned"}</span>
                        </td>
                        <td>{ROLE_LABELS[user.role]}</td>
                        <td>
                          <span className={user.is_active ? styles.statusActive : styles.statusInactive}>
                            {user.is_invited ? 'Invited' : user.is_active ? 'Active' : 'Disabled'}
                          </span>
                        </td>
                        <td>
                          <Button variant="ghost" aria-label={`Edit ${user.display_name}`} onClick={() => {
                            setProblem(null);
                            setEditing({ user, role: user.role, accountStatus: accountStatus(user), email: '' });
                          }}>
                            Edit
                          </Button>
                          {user.is_invited && <Button variant="ghost" disabled={busy}
                            onClick={() => void resendInvitation(user.id)}>Resend invitation</Button>}
                          {user.role === 'employee' && user.is_active && user.email && (
                            <Button variant="ghost" disabled={busy} onClick={() => {
                              setVerificationReference('');
                              setProblem(null);
                              setRecoveryTarget(user);
                            }}>Recover account</Button>
                          )}
                        </td>
                      </tr>
                    ))}
                    {pageUsers.length === 0 && <tr><td colSpan={4}>No users match these filters.</td></tr>}
                  </tbody>
                </table>
              </div>
              <div className={styles.pagination}>
                <span>{filteredUsers.length === 0 ? 0 : page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, filteredUsers.length)} of {filteredUsers.length} users</span>
                <Button variant="ghost" disabled={page === 0} onClick={() => setPage((current) => current - 1)}>Previous</Button>
                <span>Page {page + 1} of {pageCount}</span>
                <Button variant="ghost" disabled={page + 1 >= pageCount} onClick={() => setPage((current) => current + 1)}>Next</Button>
              </div>
            </>
          )}
        </section>

        <aside className={styles.sideColumn}>
          <section className={styles.card} aria-label="Organisation access overview">
            <h2>Access overview</h2>
            {load.status === 'ready' ? (
              <div className={styles.summaryGrid}>
                <div className={styles.summaryCard}><strong>{activeCount}</strong><span>Active users</span></div>
                {canAssignRoles && <div className={styles.summaryCard}><strong>{managerCount}</strong><span>Group managers</span></div>}
                {canAssignRoles && <div className={styles.summaryCard}><strong>{adminCount}</strong><span>Organisation administrators</span></div>}
              </div>
            ) : (
              <p className={styles.muted} aria-busy={load.status === 'loading'}>
                {load.status === 'loading' ? 'Loading organisation users…' : 'User totals are unavailable.'}
              </p>
            )}
          </section>
        </aside>
      </div>

      <Modal open={recoveryTarget !== null} title="Recover employee account"
        subtitle={recoveryTarget?.display_name} onClose={() => {
          if (!busy) { setRecoveryTarget(null); setProblem(null); }
        }}>
        <form onSubmit={(event) => void sendRecovery(event)}>
          <p>Verify the employee’s identity through your organisation’s IT process before sending this link.</p>
          <p>When the employee completes recovery, they’ll be signed out everywhere and will need to set up a new authenticator.</p>
          {problem && <p className={styles.error} role="alert">{problem}</p>}
          <TextField label="Identity verification ticket reference" maxLength={100} required
            value={verificationReference} onChange={(event) => setVerificationReference(event.target.value)} />
          <Button type="submit" disabled={busy || verificationReference.trim() === ''}>Send recovery link</Button>
        </form>
      </Modal>

      <Modal open={showCreate} title="Invite user" onClose={closeUserDialog}>
        <form onSubmit={(event) => void createUser(event)}>
          {problem !== null && <p className={styles.error} role="alert">{problem}</p>}
          <div className={styles.formGrid}>
            <TextField label="Email address" type="email" autoComplete="off" maxLength={254} required value={email} onChange={(event) => setEmail(event.target.value)} />
            <TextField label="Display name" autoComplete="name" maxLength={100} required value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
            {canAssignRoles && <label className={styles.field}>
              Role
              <select value={role} onChange={(event) => setRole(event.target.value as Role)}>
                {ROLES.map((item) => <option key={item} value={item}>{ROLE_LABELS[item]}</option>)}
              </select>
            </label>}
          </div>
          <Button type="submit" disabled={busy}>
            {busy ? 'Inviting…' : 'Send invitation'}
          </Button>
        </form>
      </Modal>
      <Modal open={editing !== null} title="Edit user" subtitle={editing?.user.display_name} onClose={closeUserDialog}>
        {editing !== null && (
          <form onSubmit={(event) => void saveUser(event)}>
            {problem !== null && <p className={styles.error} role="alert">{problem}</p>}
            {canAssignRoles && editing.user.email === null && (
              <TextField label="Assign sign-in email" type="email" maxLength={254} autoComplete="off"
                value={editing.email} onChange={(event) => setEditing({ ...editing, email: event.target.value })} />
            )}
            {canAssignRoles && <label className={styles.field}>
              Role
              <select value={editing.role} onChange={(event) => setEditing({ ...editing, role: event.target.value as Role })}>
                {ROLES.map((item) => <option key={item} value={item}>{ROLE_LABELS[item]}</option>)}
              </select>
            </label>}
            <label className={styles.field}>
              Account status
              <select value={editing.accountStatus} onChange={(event) => setEditing({ ...editing, accountStatus: event.target.value })}>
                {editing.user.is_invited ? <option value="invited">Invited</option> : <option value="active">Active</option>}
                <option value="inactive">Disabled</option>
              </select>
            </label>
            <Button type="submit" disabled={busy || (
              editing.email.trim() === '' && editing.role === editing.user.role && editing.accountStatus === accountStatus(editing.user)
            )}>
              {busy ? 'Saving…' : 'Save changes'}
            </Button>
          </form>
        )}
      </Modal>
    </div>
  );
}
