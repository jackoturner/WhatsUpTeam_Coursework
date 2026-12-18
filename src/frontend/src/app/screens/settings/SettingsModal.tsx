import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import Notice from '../../../components/Notice';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { navigate } from '../../../hooks/useRoute';
import styles from './SettingsModal.module.css';

interface SettingsModalProps {
  open: boolean;
  onClose(): void;
}

function roleLabel(role: string): string {
  if (role === 'org_admin') return 'IT Admin';
  return role === 'group_manager' ? 'Group Manager' : 'Employee';
}

export default function SettingsModal({ open, onClose }: SettingsModalProps) {
  const api = useApi();
  const { state, updateUser, logout, handleError } = useAuth();
  const user = state.status === 'authenticated' ? state.user : null;

  const [displayName, setDisplayName] = useState(user?.display_name ?? '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (open && user !== null) {
      setDisplayName(user.display_name);
      setError(null);
      setNotice(null);
    }
  }, [open, user]);

  if (user === null) return null;
  const currentUser = user;

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.auth.updateProfile(displayName.trim());
      updateUser(updated);
      setNotice('Display name updated.');
    } catch (err) {
      setError(handleError(err));
    } finally {
      setBusy(false);
    }
  }

  async function submitPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (newPassword !== confirmPassword) {
      setError('The new passwords do not match.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.auth.changePassword(currentPassword, newPassword);
      await logout();
      navigate('/login?password_changed=1', { replace: true });
    } catch (err) {
      setError(handleError(err));
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="User Settings" subtitle="Manage your profile and password." onClose={onClose}>
      <div className={styles.stack}>
        {error !== null && <Notice tone="error">{error}</Notice>}
        {notice !== null && <Notice tone="success">{notice}</Notice>}

        <dl className={styles.identity}>
          <div><dt>Username</dt><dd>@{currentUser.username}</dd></div>
          <div><dt>Organisation</dt><dd>{currentUser.organisation.name}</dd></div>
          <div><dt>Role</dt><dd>{roleLabel(currentUser.role)}</dd></div>
        </dl>

        <form className={styles.section} onSubmit={(event) => void saveProfile(event)}>
          <h3>Profile</h3>
          <TextField
            label="Display name"
            maxLength={100}
            required
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
          />
          <Button
            type="submit"
            disabled={busy || displayName.trim() === '' || displayName.trim() === currentUser.display_name}
          >
            Save profile
          </Button>
        </form>

        <form className={styles.section} onSubmit={(event) => void submitPassword(event)}>
          <h3>Change password</h3>
          <TextField
            label="Current password"
            type="password"
            maxLength={128}
            required
            value={currentPassword}
            onChange={(event) => setCurrentPassword(event.target.value)}
          />
          <TextField
            label="New password"
            type="password"
            minLength={12}
            maxLength={128}
            required
            hint="At least 12 characters."
            value={newPassword}
            onChange={(event) => setNewPassword(event.target.value)}
          />
          <TextField
            label="Confirm new password"
            type="password"
            minLength={12}
            maxLength={128}
            required
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
          />
          <Button type="submit" variant="ghost" disabled={busy || newPassword.length < 12}>
            Update password
          </Button>
        </form>

        <div className={styles.signOutRow}>
          <Button type="button" variant="danger" disabled={busy} onClick={() => void logout()}>
            Sign out
          </Button>
        </div>
      </div>
    </Modal>
  );
}
