import Link from '../../../components/Link';
import AuthLayout from './AuthLayout';
import styles from './LoginScreen.module.css';

export default function RecoveryScreen() {
  return (
    <AuthLayout>
      <h1 id="auth-title">Recover account</h1>
      <p className={styles.formSubtitle}>Contact your system administrator to recover your account.</p>
      <p className={styles.authSwitch}><Link to="/login">Back to sign in</Link></p>
    </AuthLayout>
  );
}
