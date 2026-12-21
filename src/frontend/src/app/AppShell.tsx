import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import mascot from '../assets/whatsup-teams-mascot.png';
import Link from '../components/Link';
import { useAuth } from '../features/auth/AuthContext';
import { useChatActivity } from '../features/chat/ChatActivity';
import { canOpenAdminRoute } from '../hooks/useRoute';
import type { Route } from '../hooks/useRoute';
import styles from './AppShell.module.css';

const TITLES: Record<Route['name'], string> = {
  chats: 'Messages',
  external: 'External messages',
  files: 'File library',
  contacts: 'Contacts',
  groups: 'Groups',
  settings: 'Account settings',
  reporting: 'Report a message',
  audit: 'Security audit',
  admin_users: 'User management',
  admin_roles: 'Roles and permissions',
  admin_organisation: 'Organisation',
  login: 'Sign in',
  register: 'Register an organisation',
  verify_organisation: 'Verify your work email',
  activate_organisation: 'Set up your administrator account',
  account_setup: 'Set your password',
  account_recovery: 'Recover your account',
  mfa_setup: 'Set up your authenticator',
  not_found: 'Page not found',
  forbidden: 'Access denied',
};

const WORKSPACE = [
  { route: 'chats', to: '/chats', icon: 'M3 4h18v12H8l-5 4V4Z' },
  { route: 'files', to: '/files', icon: 'M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6 M9 16h6' },
  { route: 'contacts', to: '/contacts', icon: 'M8 8a4 4 0 1 0 8 0 4 4 0 0 0-8 0Z M4 21a8 8 0 0 1 16 0' },
  { route: 'groups', to: '/groups', icon: 'M5 8a3 3 0 1 0 6 0 3 3 0 0 0-6 0Z M2 20a6 6 0 0 1 12 0 M15 5a3 3 0 0 1 0 6 M16 14a6 6 0 0 1 6 6' },
] as const;

const ADMINISTRATION = [
  { route: 'admin_users', to: '/admin/users', icon: WORKSPACE[2].icon },
  { route: 'admin_roles', to: '/admin/roles', icon: 'M12 2l8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6l8-4Z M9 12l2 2 4-4' },
  { route: 'admin_organisation', to: '/admin/organisation', icon: 'M5 21V3h14v18H5z M9 7h1 M14 7h1 M9 11h1 M14 11h1 M9 21v-6h6v6' },
  { route: 'audit', to: '/admin/audit', icon: 'M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5' },
] as const;

const settingsIcon = 'M12 4a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z M4 20a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6 M9 20h6';

function NavIcon({ path }: { path: string }) {
  return (
    <svg className={styles.navIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={path} />
    </svg>
  );
}

export default function AppShell({ route, children }: { route: Route; children: ReactNode }) {
  const { state, logout } = useAuth();
  const { unreadConversations, unreadExternal } = useChatActivity();
  const unread = unreadConversations.size + unreadExternal.size;
  const unreadLabel = unread === 1 ? '1 unread conversation' : `${unread} unread conversations`;
  const [menuCollapsed, setMenuCollapsed] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const accountRef = useRef<HTMLDetailsElement>(null);
  const user = state.status === 'authenticated' ? state.user : null;
  const authForm = [
    'login', 'register', 'verify_organisation', 'activate_organisation', 'account_setup', 'account_recovery', 'mfa_setup',
  ].includes(route.name);

  useEffect(() => {
    document.title = `${unread > 0 ? `(${unread}) ` : ''}${TITLES[route.name]} · What's Up Teams`;
  }, [route.name, unread]);

  useEffect(() => {
    mainRef.current?.focus();
    if (accountRef.current) accountRef.current.open = false;
  }, [route.name]);

  if (user === null || authForm || route.name === 'not_found') {
    return (
      <div className={styles.publicShell}>
        <a className={styles.skip} href="#main">Skip to content</a>
        {!authForm && (
          <header className={styles.publicHeader}>
            <Link to="/" className={styles.publicBrand}>What&apos;s Up Teams</Link>
            {user === null && <Link to="/login">Sign in</Link>}
          </header>
        )}
        <main id="main" ref={mainRef} tabIndex={-1} className={authForm ? styles.authMain : styles.publicMain}>
          {children}
        </main>
      </div>
    );
  }

  const initials = user.display_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase();
  const adminItems = ADMINISTRATION.filter((item) => canOpenAdminRoute(user.role, item.route));
  const renderNav = (items: readonly { route: Route['name']; to: string; icon: string }[]) => (
    <ul className={styles.navList}>
      {items.map((item) => {
        const showUnread = item.route === 'chats' && unread > 0;
        const label = showUnread ? `Messages, ${unreadLabel}` : TITLES[item.route];
        return (
          <li key={item.route}>
            <Link to={item.to} className={styles.navLink} aria-label={label}
              title={menuCollapsed ? label : undefined}
              aria-current={route.name === item.route ? 'page' : undefined}>
              <NavIcon path={item.icon} />
              <span>{TITLES[item.route]}</span>
              {showUnread && <span className={styles.unreadBadge} aria-hidden="true">{unread}</span>}
            </Link>
          </li>
        );
      })}
    </ul>
  );
  return (
    <div className={`${styles.shell} ${menuCollapsed ? styles.menuCollapsed : ''}`}>
      <a className={styles.skip} href="#main">Skip to content</a>
      <div className="visually-hidden" role="status">{unread > 0 ? unreadLabel : ''}</div>
      <Link to="/chats" className={styles.brand} aria-label="What's Up Teams">
        <img src={mascot} alt="" />
        <span>What&apos;s Up Teams</span>
      </Link>
      <header className={styles.topbar}>
        <button type="button" className={styles.menuToggle} aria-controls="workspace-menu"
          aria-expanded={!menuCollapsed} aria-label={menuCollapsed ? 'Expand main menu' : 'Collapse main menu'}
          title={menuCollapsed ? 'Expand main menu' : 'Collapse main menu'}
          onClick={() => setMenuCollapsed((collapsed) => !collapsed)}>
          <NavIcon path="M3 5h18v14H3z M9 5v14 M5.5 9h1 M5.5 12h1 M5.5 15h1" />
        </button>
        <div className={styles.tenant} title={user.organisation.name}>
          <NavIcon path={ADMINISTRATION[1].icon} />
          <span>{user.organisation.name}</span>
        </div>
        <details className={styles.account} ref={accountRef}>
          <summary className={styles.accountButton} aria-label={`Account menu for ${user.display_name}`}>
            {user.avatar_url ? <img className={styles.avatar} src={user.avatar_url} alt="" /> : <span className={styles.avatar}>{initials}</span>}
            <span className={styles.accountName}>{user.display_name}</span>
          </summary>
          <div className={styles.accountMenu}>
            <Link to="/settings" onClick={() => { if (accountRef.current) accountRef.current.open = false; }}>Account settings</Link>
            <button type="button" onClick={() => void logout()}>Sign out</button>
          </div>
        </details>
      </header>

      <aside id="workspace-menu" className={styles.sidebar}>
        <nav className={styles.navigation} aria-label="Workspace navigation">
          <p className={styles.navSectionLabel}>Workspace</p>
          {renderNav(WORKSPACE)}
          {adminItems.length > 0 && (
            <>
              <p className={styles.navSectionLabel}>Administration</p>
              {renderNav(adminItems)}
            </>
          )}
        </nav>
        <div className={styles.sidebarFooter}>
          <Link to="/settings" className={styles.navLink} aria-label="Account settings"
            title={menuCollapsed ? 'Account settings' : undefined} aria-current={route.name === 'settings' ? 'page' : undefined}>
            <NavIcon path={settingsIcon} /><span>Account settings</span>
          </Link>
          <button className={styles.navLink} type="button" aria-label="Sign out"
            title={menuCollapsed ? 'Sign out' : undefined} onClick={() => void logout()}>
            <NavIcon path="M11 4H4v16h7 M10 12h11 M17 8l4 4-4 4" /><span>Sign out</span>
          </button>
        </div>
      </aside>

      <main id="main" ref={mainRef} tabIndex={-1} className={route.name === 'chats' ? `${styles.main} ${styles.chatMain}` : styles.main}>
        {children}
      </main>
    </div>
  );
}
