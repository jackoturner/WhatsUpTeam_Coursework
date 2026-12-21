import type { ReactNode } from 'react';
import mascot from '../../../assets/whatsup-teams-mascot.png';
import styles from './LoginScreen.module.css';

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.loginLayout}>
      <section className={styles.branding} aria-label="What's Up Teams">
        <div className={styles.brandHeading}>
          <img className={styles.brandMark} src={mascot} alt="" />
          <span>What&apos;s Up Teams</span>
        </div>
        <p className={styles.brandTitle}>Secure messaging for your organisation</p>
        <div className={styles.illustration}>
          <img src={mascot} alt="What's Up Teams mascot holding a security shield" />
        </div>
        <p className={styles.brandSubtitle}>Private conversations, internal file sharing and access managed by your organisation.</p>
      </section>
      <div className={styles.formPanel}>
        <section className={styles.loginCard} aria-labelledby="auth-title">
          {children}
        </section>
      </div>
    </div>
  );
}
