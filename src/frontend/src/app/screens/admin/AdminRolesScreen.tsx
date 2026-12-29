import PageHeader from '../../../components/PageHeader';
import { ROLE_LABELS, ROLES } from '../../../types/api';
import styles from './AdminUsersScreen.module.css';

const ALL_ROLES = ['Member only', 'Member only', 'Member only', 'Member only', 'Member only'];
const PERMISSIONS = [
  { name: 'Read and send chat messages or access attachments', values: ALL_ROLES },
  { name: 'Create a group in this organisation', values: ['Yes', 'Yes', 'Yes', 'Yes', 'Yes'] },
  { name: 'Approve a new group member', values: ALL_ROLES },
  { name: 'Edit group settings and request or remove members', values: ['—', 'Assigned groups', '—', '—', 'All groups'] },
  { name: 'Assign group managers', values: ['—', '—', '—', '—', 'Yes'] },
  { name: 'Invite, disable, or reactivate accounts', values: ['—', '—', 'Employees', '—', 'All users'] },
  { name: 'Assign privileged roles and manage organisation policy', values: ['—', '—', '—', '—', 'Yes'] },
  { name: 'View reported content and organisation audit events', values: ['—', '—', '—', 'Yes', '—'] },
];

export default function AdminRolesScreen() {
  return (
    <div className={styles.page}>
      <PageHeader title="Roles and permissions" description="Access in your organisation"
        icon={<path d="M12 3 20 6v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6zM9 12l2 2 4-4" />} />
      <section className={styles.card} aria-labelledby="permissions-heading">
        <h2 id="permissions-heading">Permission matrix</h2>
        <p className={styles.muted}>
          Group approvals require a current member other than the requester. Group management assignments cover settings only.
          Security reviewers can see individual reported messages and requests.
        </p>
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr><th scope="col">Permission</th>{ROLES.map((role) => <th key={role} scope="col">{ROLE_LABELS[role]}</th>)}</tr>
            </thead>
            <tbody>
              {PERMISSIONS.map(({ name, values }) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  {ROLES.map((role, index) => <td key={role}>{values[index]}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
