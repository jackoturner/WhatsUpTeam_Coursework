import { useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Link from '../../../components/Link';
import Modal from '../../../components/Modal';
import PageHeader from '../../../components/PageHeader';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { ROLES } from '../../../types/api';
import type { AuditEvent, ManagedUser, Role } from '../../../types/api';
import { formatDateTime } from '../../../utils/format';
import styles from './AdminUsersScreen.module.css';

type Load<T> =
  | { status: 'loading' }
  | { status: 'ready'; items: T[] }
  | { status: 'error'; text: string };
type UserEdit = { user: ManagedUser; role: Role; isActive: boolean; email: string };
const PAGE_SIZE = 10;

function roleLabel(role: Role): string {
  if (role === 'org_admin') return 'Organisation administrator';
  return role === 'group_manager' ? 'Group Manager' : 'Employee';
}

function eventLabel(event: AuditEvent): string {
  return event.event_type.replaceAll('_', ' ');
}

export default function AdminUsersScreen() {
  const api = useApi();
  const { handleError } = useAuth();
  const [load, setLoad] = useState<Load<ManagedUser>>({ status: 'loading' });
  const [recentEvents, setRecentEvents] = useState<Load<AuditEvent>>({ status: 'loading' });
  const [editing, setEditing] = useState<UserEdit | null>(null);
  const [email, setEmail] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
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

  useEffect(() => {
    let active = true;
    api.admin.listAuditEvents({ offset: 0 })
      .then((result) => {
        if (active) setRecentEvents({ status: 'ready', items: result.items.slice(0, 5) });
      })
      .catch((error: unknown) => {
        if (active) setRecentEvents({ status: 'error', text: handleError(error) });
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
      const matchesStatus = statusFilter === 'all'
        || (statusFilter === 'active' ? user.is_active : !user.is_active);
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
      await api.admin.createUser({ email, displayName, password, role });
      await refresh();
      setEmail('');
      setDisplayName('');
      setPassword('');
      setRole('employee');
      setShowCreate(false);
      setPage(0);
      setNotice('User created.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function saveUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editing === null) return;
    const { user, role, isActive, email } = editing;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      const assignedEmail = email.trim();
      await api.admin.updateUser(user.id, { role, isActive, ...(assignedEmail ? { email: assignedEmail } : {}) });
      await refresh();
      setEditing(null);
      setNotice(`Updated ${user.display_name}.`);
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
    setPassword('');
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
        action={<Button onClick={() => { setProblem(null); setShowCreate(true); }}>Add user</Button>}
        icon={<><circle cx="9" cy="8" r="3" /><path d="M3 20v-1a6 6 0 0 1 12 0v1zM17 8h4M19 6v4M17 16h4" /></>}
      />
      {!showCreate && editing === null && problem !== null && <p className={styles.error} role="alert">{problem}</p>}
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
              {ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}
            </select>
            <label className="visually-hidden" htmlFor="user-status-filter">Filter users by status</label>
            <select id="user-status-filter" className={styles.filterSelect} value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setPage(0); }}>
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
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
                        <td>{roleLabel(user.role)}</td>
                        <td>
                          <span className={user.is_active ? styles.statusActive : styles.statusInactive}>
                            {user.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td>
                          <Button variant="ghost" aria-label={`Edit ${user.display_name}`} onClick={() => {
                            setProblem(null);
                            setEditing({ user, role: user.role, isActive: user.is_active, email: '' });
                          }}>
                            Edit
                          </Button>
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
                <div className={styles.summaryCard}><strong>{managerCount}</strong><span>Group managers</span></div>
                <div className={styles.summaryCard}><strong>{adminCount}</strong><span>Organisation administrators</span></div>
              </div>
            ) : (
              <p className={styles.muted} aria-busy={load.status === 'loading'}>
                {load.status === 'loading' ? 'Loading organisation users…' : 'User totals are unavailable.'}
              </p>
            )}
          </section>
          <section className={styles.card} aria-labelledby="recent-events-heading">
            <div className={styles.cardHeading}>
              <h2 id="recent-events-heading">Recent security events</h2>
              <Link to="/admin/audit?tab=audit">View audit log</Link>
            </div>
            {recentEvents.status === 'loading' && <p className={styles.muted} aria-busy="true">Loading recent events…</p>}
            {recentEvents.status === 'error' && <p className={styles.error} role="alert">{recentEvents.text}</p>}
            {recentEvents.status === 'ready' && recentEvents.items.length === 0 && (
              <p className={styles.muted}>No audit events are available.</p>
            )}
            {recentEvents.status === 'ready' && recentEvents.items.length > 0 && (
              <ul className={styles.eventList}>
                {recentEvents.items.map((event) => (
                  <li key={event.id}>
                    <strong>{eventLabel(event)}</strong>
                    <span>{event.actor_username ?? 'System'} · {formatDateTime(event.timestamp)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      </div>

      <Modal open={showCreate} title="Add user" onClose={closeUserDialog}>
        <form onSubmit={(event) => void createUser(event)}>
          {problem !== null && <p className={styles.error} role="alert">{problem}</p>}
          <div className={styles.formGrid}>
            <TextField label="Email address" type="email" autoComplete="off" maxLength={254} required value={email} onChange={(event) => setEmail(event.target.value)} />
            <TextField label="Display name" autoComplete="name" maxLength={100} required value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
            <TextField label="Initial password" type="password" autoComplete="new-password" minLength={12} maxLength={128} required hint="At least 12 characters." value={password} onChange={(event) => setPassword(event.target.value)} />
            <label className={styles.field}>
              Role
              <select value={role} onChange={(event) => setRole(event.target.value as Role)}>
                {ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}
              </select>
            </label>
          </div>
          <Button type="submit" disabled={busy || password.length < 12}>
            {busy ? 'Creating…' : 'Create user'}
          </Button>
        </form>
      </Modal>
      <Modal open={editing !== null} title="Edit user" subtitle={editing?.user.display_name} onClose={closeUserDialog}>
        {editing !== null && (
          <form onSubmit={(event) => void saveUser(event)}>
            {problem !== null && <p className={styles.error} role="alert">{problem}</p>}
            {editing.user.email === null && (
              <TextField label="Assign sign-in email" type="email" maxLength={254} autoComplete="off"
                value={editing.email} onChange={(event) => setEditing({ ...editing, email: event.target.value })} />
            )}
            <label className={styles.field}>
              Role
              <select value={editing.role} onChange={(event) => setEditing({ ...editing, role: event.target.value as Role })}>
                {ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}
              </select>
            </label>
            <label className={styles.field}>
              Account status
              <select value={editing.isActive ? 'active' : 'inactive'} onChange={(event) => setEditing({ ...editing, isActive: event.target.value === 'active' })}>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </label>
            <Button type="submit" disabled={busy || (
              editing.email.trim() === '' && editing.role === editing.user.role && editing.isActive === editing.user.is_active
            )}>
              {busy ? 'Saving…' : 'Save changes'}
            </Button>
          </form>
        )}
      </Modal>
    </div>
  );
}
