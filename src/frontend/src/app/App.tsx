import { useEffect } from 'react';
import { AuthProvider, useAuth } from '../features/auth/AuthContext';
import { ChatActivityProvider } from '../features/chat/ChatActivity';
import { ApiContext } from '../hooks/useApi';
import { canOpenAdminRoute, navigate, useLocation } from '../hooks/useRoute';
import type { Route } from '../hooks/useRoute';
import { protectedViewerHost } from '../services/protectedPreview';
import type { WhatsUpApi } from '../types/api';
import AppShell from './AppShell';
import AccessDeniedScreen from './screens/access-denied/AccessDeniedScreen';
import AuditScreen from './screens/audit/AuditScreen';
import AdminOrganisationScreen from './screens/admin/AdminOrganisationScreen';
import AdminRolesScreen from './screens/admin/AdminRolesScreen';
import AdminUsersScreen from './screens/admin/AdminUsersScreen';
import ChatsScreen from './screens/chats/ChatsScreen';
import ContactsScreen from './screens/contacts/ContactsScreen';
import FilesScreen from './screens/files/FilesScreen';
import GroupsScreen from './screens/groups/GroupsScreen';
import LoginScreen from './screens/login/LoginScreen';
import RegisterScreen from './screens/login/RegisterScreen';
import OrganisationLinkScreen from './screens/login/OrganisationLinkScreen';
import AccountLinkScreen from './screens/login/AccountLinkScreen';
import RecoveryScreen from './screens/login/RecoveryScreen';
import MfaSetupScreen from './screens/login/MfaSetupScreen';
import NotFoundScreen from './screens/notfound/NotFoundScreen';
import ReportingScreen from './screens/reporting/ReportingScreen';
import SettingsScreen from './screens/settings/SettingsScreen';

// Every route missing from this list needs a session, so new screens are protected by default.
const PUBLIC_ROUTES: ReadonlySet<Route['name']> = new Set([
  'login', 'register', 'verify_organisation', 'activate_organisation', 'account_setup', 'account_recovery', 'not_found', 'forbidden',
]);
const GUEST_ONLY_ROUTES: ReadonlySet<Route['name']> = new Set(['login', 'register']);
const ADMIN_ROUTES: ReadonlySet<Route['name']> = new Set([
  'audit',
  'admin_users',
  'admin_roles',
  'admin_organisation',
]);

function Redirect({ to }: { to: string }) {
  useEffect(() => {
    navigate(to, { replace: true });
  }, [to]);
  return null;
}

function Screen({ route, search }: { route: Route; search: URLSearchParams }) {
  switch (route.name) {
    case 'login':
      return <LoginScreen search={search} />;
    case 'register':
      return <RegisterScreen />;
    case 'verify_organisation':
      return <OrganisationLinkScreen key="verify" activate={false} />;
    case 'activate_organisation':
      return <OrganisationLinkScreen key="activate" activate />;
    case 'account_setup':
      return <AccountLinkScreen />;
    case 'account_recovery':
      return <RecoveryScreen />;
    case 'mfa_setup':
      return <MfaSetupScreen />;
    case 'forbidden':
      return <AccessDeniedScreen />;
    case 'not_found':
      return <NotFoundScreen />;
    case 'reporting':
      // Keyed on the message so a different message always starts with an empty form.
      return <ReportingScreen key={search.get('message') ?? ''} search={search} />;
    case 'audit':
      return <AuditScreen />;
    case 'admin_users':
      return <AdminUsersScreen />;
    case 'admin_roles':
      return <AdminRolesScreen />;
    case 'admin_organisation':
      return <AdminOrganisationScreen />;
    case 'chats':
      return <ChatsScreen conversationId={route.conversationId} />;
    case 'external':
      return <Redirect to="/chats?new=1" />;
    case 'files':
      return <FilesScreen />;
    case 'contacts':
      return <ContactsScreen />;
    case 'groups':
      return <GroupsScreen />;
    case 'settings':
      return <SettingsScreen />;
    default:
      return <NotFoundScreen />;
  }
}

/** Route guard for the user experience only; the API re-checks every request. */
function Router() {
  const { route, search } = useLocation();
  const { state } = useAuth();
  const workspaceReady = state.status === 'authenticated' && !state.user.mfa_setup_required;

  useEffect(() => {
    if (workspaceReady) protectedViewerHost()?.postMessage({ type: 'workspace-ready' });
  }, [workspaceReady]);

  if (state.status === 'loading') {
    return <p aria-busy="true">Loading WhatsUpTeam…</p>;
  }

  const signedIn = state.status === 'authenticated';
  if (signedIn && state.user.mfa_setup_required && route.name !== 'mfa_setup') {
    return <Redirect to="/account/authenticator" />;
  }
  if (signedIn && !state.user.mfa_setup_required && route.name === 'mfa_setup') {
    return <Redirect to="/settings" />;
  }
  if (signedIn && GUEST_ONLY_ROUTES.has(route.name)) {
    return <Redirect to="/chats" />;
  }
  if (
    state.status === 'authenticated'
    && ADMIN_ROUTES.has(route.name)
    && !canOpenAdminRoute(state.user.role, route.name)
  ) {
    return <Redirect to="/403" />;
  }
  if (!signedIn && !PUBLIC_ROUTES.has(route.name)) {
    return <Redirect to="/login" />;
  }

  return (
    <ChatActivityProvider key={signedIn ? state.user.id : 'guest'} enabled={signedIn && !state.user.mfa_setup_required}>
      <AppShell route={route}>
        <Screen route={route} search={search} />
      </AppShell>
    </ChatActivityProvider>
  );
}

export default function App({ api }: { api: WhatsUpApi }) {
  return (
    <ApiContext.Provider value={api}>
      <AuthProvider>
        <Router />
      </AuthProvider>
    </ApiContext.Provider>
  );
}
