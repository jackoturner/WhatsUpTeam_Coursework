import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import mascotImage from '../assets/whatsup-teams-mascot.png';
import Button from '../components/Button';
import Link from '../components/Link';
import { useAuth } from '../features/auth/AuthContext';
import type { Route } from '../hooks/useRoute';
import { navigate } from '../hooks/useRoute';
import styles from './AppShell.module.css';

interface AppShellProps {
  route: Route;
  children: ReactNode;
}

const ROUTE_TITLES: Record<Route['name'], string> = {
  chats: 'Messages',
  files: 'File library',
  contacts: 'Contacts',
  groups: 'Groups',
  settings: 'Account settings',
  reporting: 'Report a message',
  audit: 'Security audit',
  admin_users: 'User management',
  admin_roles: 'Roles and permissions',
  admin_organisation: 'Organisation settings',
  login: 'Sign in',
  not_found: 'Page not found',
  forbidden: 'Access denied',
};

export default function AppShell({ route, children }: AppShellProps) {
  const { state, logout } = useAuth();
  const mainRef = useRef<HTMLElement>(null);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const user = state.status === 'authenticated' ? state.user : null;
  const isWorkspace = user !== null && route.name !== 'login' && route.name !== 'not_found';

  useEffect(() => {
    document.title = `${ROUTE_TITLES[route.name]} · What's Up Teams`;
    mainRef.current?.focus();
    setAccountMenuOpen(false);
  }, [route.name]);

  useEffect(() => {
    if (!accountMenuOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') setAccountMenuOpen(false);
    }
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [accountMenuOpen]);

  if (!isWorkspace || user === null) {
    return (
      <div className={styles.publicShell}>
        <a className={styles.skip} href="#main">Skip to content</a>
        {route.name !== 'login' && (
          <header className={styles.publicHeader}>
            <Link to="/" className={styles.publicBrand}>What&apos;s Up Teams</Link>
            {route.name !== 'not_found' && <Link to="/login" className={styles.signIn}>Sign in</Link>}
          </header>
        )}
        <main
          id="main"
          ref={mainRef}
          tabIndex={-1}
          className={route.name === 'login' ? styles.loginMain : styles.publicMain}
        >
          {children}
        </main>
      </div>
    );
  }

  const initials = user.display_name
    .split(/\s+/)
    .map((part) => part[0] ?? '')
    .slice(0, 2)
    .join('')
    .toUpperCase();
  const isAdmin = user.role === 'org_admin';
  const roleLabel = isAdmin ? 'IT Administrator' : user.role === 'group_manager' ? 'Group Manager' : 'Employee';


  return (
    <div className={styles.shell}>
      <a className={styles.skip} href="#main">Skip to content</a>
      <header className={styles.topbar}>
        <Link to="/chats" className={styles.brand} aria-label="What's Up Teams home">
          <span className={styles.brandMark} aria-hidden="true">
            <img src={mascotImage} alt="" />
          </span>
          <span className={styles.brandText}>What&apos;s Up Teams</span>
        </Link>
        <div className={styles.tenant} title={user.organisation.name}>
          <span className={styles.tenantMark} aria-hidden="true">
            <svg viewBox="0 0 20 20" fill="none">
              <path d="M10 2 17 5v4c0 4-2.8 7-7 9-4.2-2-7-5-7-9V5z" stroke="currentColor" strokeWidth="1.8" />
              <path d="m7 10 2 2 4-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span className={styles.tenantName}>{user.organisation.name}</span>
        </div>
        <div className={styles.topbarActions}>
          {route.name !== 'chats' && (
            <Link to="/chats" className={styles.backToChats}>Back to chats</Link>
          )}
          <div className={styles.account}>
          <button
            type="button"
            className={styles.accountButton}
            aria-expanded={accountMenuOpen}
            aria-haspopup="menu"
            onClick={() => setAccountMenuOpen((open) => !open)}
          >
            {user.avatar_url ? (
              <img className={styles.avatarImage} src={user.avatar_url} alt="" />
            ) : (
              <span className={styles.avatar}>{initials || 'U'}</span>
            )}
            <span className={styles.accountName}>{user.display_name}</span>
            <svg className={styles.chevron} viewBox="0 0 16 16" aria-hidden="true">
              <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.7" />
            </svg>
          </button>
          {accountMenuOpen && (
            <div className={styles.accountMenu} role="menu">
              <p className={styles.accountMenuIdentity}>{user.display_name}<span>{roleLabel}</span></p>
              <button
                  type="button"
                  role="menuitem"
                  className={styles.accountMenuLink}
                  onClick={() => {
                    setAccountMenuOpen(false);
                    navigate('/chats?modal=settings');
                  }}
                >
                  Settings
                </button>
                {isAdmin && (
                  <Link to="/admin/users" role="menuitem" className={styles.accountMenuLink}>
                    Admin console
                  </Link>
                )}
              <Button
                role="menuitem"
                variant="ghost"
                className={styles.menuSignOut}
                onClick={() => void logout()}
              >
                Sign out
              </Button>
            </div>
          )}
          </div>
        </div>
      </header>


      <div className={styles.workspace}>
        <main
          id="main"
          ref={mainRef}
          tabIndex={-1}
          className={route.name === 'chats' ? `${styles.main} ${styles.chatMain}` : styles.main}
        >
          <section className={styles.pagePanel} aria-label={`${ROUTE_TITLES[route.name]} content`}>
            {children}
          </section>
        </main>
      </div>
    </div>
  );
}
