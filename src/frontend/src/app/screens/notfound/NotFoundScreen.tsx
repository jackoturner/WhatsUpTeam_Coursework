import Link from '../../../components/Link';
import { useAuth } from '../../../features/auth/AuthContext';
import styles from '../access-denied/AccessDeniedScreen.module.css';

export default function NotFoundScreen() {
  const { state } = useAuth();
  const signedIn = state.status === 'authenticated';
  return (
    <section className={styles.page} aria-labelledby="not-found-title">
      <h1 id="not-found-title">Page not found</h1>
      <p className={styles.description}>The address may have changed or the page may have moved.</p>
      <Link className={styles.returnLink} to={signedIn ? '/chats' : '/login'}>
        {signedIn ? 'Return to messages' : 'Sign in'}
      </Link>
    </section>
  );
}
