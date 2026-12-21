// Minimal history-based router: no new dependency, nginx already serves index.html
// for every unknown path (try_files ... /index.html).
import { useSyncExternalStore } from 'react';
import type { Role } from '../types/api';

export type WorkspaceRouteName =
  | 'chats'
  | 'external'
  | 'files'
  | 'contacts'
  | 'groups'
  | 'settings'
  | 'reporting'
  | 'audit'
  | 'admin_users'
  | 'admin_roles'
  | 'admin_organisation';

export type Route =
  | { name: 'chats'; conversationId?: string }
  | { name: Exclude<WorkspaceRouteName, 'chats'> }
  | { name: 'login' | 'register' | 'verify_organisation' | 'activate_organisation' | 'account_setup'
      | 'account_recovery' | 'mfa_setup' | 'not_found' | 'forbidden' };

const STATIC_ROUTES: Record<string, Route> = {
  '/': { name: 'chats' },
  '/chats': { name: 'chats' },
  '/new-message': { name: 'external' },
  '/chat': { name: 'chats' },
  '/login': { name: 'login' },
  '/register': { name: 'register' },
  '/register/verify': { name: 'verify_organisation' },
  '/register/setup': { name: 'activate_organisation' },
  '/account/setup': { name: 'account_setup' },
  '/account/recovery': { name: 'account_recovery' },
  '/account/authenticator': { name: 'mfa_setup' },
  '/files': { name: 'files' },
  '/contacts': { name: 'contacts' },
  '/groups': { name: 'groups' },
  '/settings': { name: 'settings' },
  '/account': { name: 'settings' },
  '/reporting': { name: 'reporting' },
  '/audit': { name: 'audit' },
  '/admin/audit': { name: 'audit' },
  '/admin/users': { name: 'admin_users' },
  '/admin/roles': { name: 'admin_roles' },
  '/admin/organisation': { name: 'admin_organisation' },
  '/403': { name: 'forbidden' },
  '/404': { name: 'not_found' },
};

export function canOpenAdminRoute(role: Role, route: Route['name']): boolean {
  if (route === 'admin_users') return role === 'user_admin' || role === 'org_admin';
  if (route === 'audit') return role === 'security_reviewer' || role === 'org_admin';
  return role === 'org_admin';
}

export function parsePath(pathname: string): Route {
  const staticRoute = STATIC_ROUTES[pathname];
  if (staticRoute !== undefined) {
    return staticRoute;
  }
  const conversation = /^\/chat\/([1-9]\d{0,8})$/.exec(pathname);
  if (conversation !== null) {
    return { name: 'chats', conversationId: conversation[1] };
  }
  return { name: 'not_found' };
}

const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener('popstate', listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener('popstate', listener);
  };
}

function getLocation(): string {
  return window.location.pathname + window.location.search;
}

/** Only internal paths are accepted, so a crafted link can never redirect off-site. */
export function navigate(path: string, options: { replace?: boolean } = {}): void {
  if (!path.startsWith('/') || path.startsWith('//')) {
    return;
  }
  if (options.replace === true) {
    window.history.replaceState(null, '', path);
  } else {
    window.history.pushState(null, '', path);
  }
  listeners.forEach((listener) => listener());
}

export function useLocation(): { route: Route; search: URLSearchParams } {
  const location = useSyncExternalStore(subscribe, getLocation);
  const url = new URL(location, window.location.origin);
  return { route: parsePath(url.pathname), search: url.searchParams };
}
