import { useCallback, useEffect, useId, useState } from 'react';
import type { FormEvent } from 'react';
import Button from '../../../components/Button';
import Modal from '../../../components/Modal';
import PageHeader from '../../../components/PageHeader';
import TextField from '../../../components/TextField';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { navigate } from '../../../hooks/useRoute';
import type { ChatGroup, Contact, GroupMembershipDecision } from '../../../types/api';
import styles from './GroupsScreen.module.css';

type Load<T> = { status: 'loading' } | { status: 'ready'; items: T[] } | { status: 'error'; text: string };

export default function GroupsScreen() {
  const api = useApi();
  const { state, handleError } = useAuth();
  const [groups, setGroups] = useState<Load<ChatGroup>>({ status: 'loading' });
  const [contacts, setContacts] = useState<Load<Contact>>({ status: 'loading' });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [groupName, setGroupName] = useState('');
  const [creating, setCreating] = useState(false);
  const [createMemberIds, setCreateMemberIds] = useState<string[]>([]);
  const [addMemberIds, setAddMemberIds] = useState<string[]>([]);
  const [rename, setRename] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const createId = useId();
  const addId = useId();
  const user = state.status === 'authenticated' ? state.user : null;
  const canListOrganisationGroups = user?.role === 'org_admin';
  const includeManagedGroups = canListOrganisationGroups || user?.role === 'group_manager';

  const refreshGroups = useCallback(async () => {
    const items = await api.groups.list(includeManagedGroups);
    setGroups({ status: 'ready', items });
    setSelectedId((current) => items.some((group) => group.id === current) ? current : items[0]?.id ?? null);
  }, [api, includeManagedGroups]);

  useEffect(() => {
    let active = true;
    Promise.all([api.groups.list(includeManagedGroups), api.contacts.list()])
      .then(([groupItems, contactItems]) => {
        if (!active) return;
        setGroups({ status: 'ready', items: groupItems });
        setContacts({ status: 'ready', items: contactItems });
        setSelectedId((current) => current ?? groupItems[0]?.id ?? null);
      })
      .catch((error: unknown) => {
        if (active) {
          const text = handleError(error);
          setGroups({ status: 'error', text });
          setContacts({ status: 'error', text });
        }
      });
    return () => {
      active = false;
    };
  }, [api, includeManagedGroups, handleError]);

  const selected = groups.status === 'ready'
    ? groups.items.find((group) => group.id === selectedId) ?? null
    : null;
  const nominees = contacts.status === 'ready' ? [...contacts.items] : [];
  if (user !== null && selected !== null && !selected.is_member) {
    nominees.unshift({ ...user, display_name: `${user.display_name} (you)` });
  }
  const selectableContacts = nominees.filter((contact) =>
    !selected?.members.some((member) => member.user_id === contact.id)
    && !selected?.membership_requests.some((request) => request.user_id === contact.id),
  );
  const canCreate = user !== null;

  function toggleSelection(value: string, selectedValues: string[], setValues: (values: string[]) => void) {
    setValues(
      selectedValues.includes(value)
        ? selectedValues.filter((item) => item !== value)
        : [...selectedValues, value],
    );
  }

  async function createGroup(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      const created = await api.groups.create(groupName.trim(), createMemberIds.map(Number));
      await refreshGroups();
      setSelectedId(created.id);
      setGroupName('');
      setCreateMemberIds([]);
      setCreating(false);
      setNotice('Group created.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function renameGroup(event: FormEvent) {
    event.preventDefault();
    if (selected === null) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.groups.rename(selected.id, rename.trim());
      await refreshGroups();
      setNotice('Group name updated.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function requestMembers(event: FormEvent) {
    event.preventDefault();
    if (selected === null || addMemberIds.length === 0) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.groups.requestMembers(selected.id, addMemberIds.map(Number));
      await refreshGroups();
      setAddMemberIds([]);
      setNotice('Membership requests sent for review.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function reviewMembership(requestId: number, decision: GroupMembershipDecision, success: string) {
    if (selected === null) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.groups.reviewMembership(selected.id, requestId, decision);
      await refreshGroups();
      setNotice(success);
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function setManager(managerId: number, assigned: boolean) {
    if (selected === null) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.groups.setManager(selected.id, managerId, assigned);
      await refreshGroups();
      setNotice(assigned ? 'Group manager assigned.' : 'Group manager removed.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  async function removeMember(memberId: number) {
    if (selected === null) return;
    setBusy(true);
    setProblem(null);
    setNotice(null);
    try {
      await api.groups.removeMember(selected.id, memberId);
      await refreshGroups();
      setNotice('Group member removed.');
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (selected !== null) setRename(selected.name);
  }, [selected?.id, selected?.name]);

  if (groups.status === 'loading' || contacts.status === 'loading') {
    return <p aria-busy="true">Loading groups…</p>;
  }
  if (groups.status === 'error' || contacts.status === 'error') {
    return <p className={styles.notice} role="alert">{groups.status === 'error' ? groups.text : contacts.status === 'error' ? contacts.text : ''}</p>;
  }

  return (
    <div className={styles.page}>
      <PageHeader
        title="Groups"
        description={canListOrganisationGroups ? 'Manage groups in your organisation.' : 'View your groups and their members.'}
        icon={<><circle cx="9" cy="8" r="2.5" /><circle cx="17" cy="9" r="2" /><path d="M3 19v-1a6 6 0 0 1 12 0v1zM16 15a5 5 0 0 1 5 5" /></>}
        action={canCreate ? <Button onClick={() => { setProblem(null); setCreating(true); }}>Create group</Button> : undefined}
      />

      {!creating && problem !== null && <p className={styles.notice} role="alert">{problem}</p>}
      {notice !== null && <p className={styles.success} role="status">{notice}</p>}

      <Modal open={canCreate && creating} title="Create a group" onClose={() => {
        if (busy) return;
        setProblem(null);
        setCreating(false);
      }}>
        <form onSubmit={(event) => void createGroup(event)}>
          {problem !== null && <p className={styles.notice} role="alert">{problem}</p>}
          <TextField
            id={createId}
            label="Group name"
            maxLength={100}
            value={groupName}
            onChange={(event) => setGroupName(event.target.value)}
            required
          />
          {contacts.items.length > 0 && (
            <fieldset className={styles.membersField}>
              <legend>Add members (optional)</legend>
              <div className={styles.options}>
                {contacts.items.map((contact) => (
                  <label key={contact.id}>
                    <input
                      type="checkbox"
                      checked={createMemberIds.includes(String(contact.id))}
                      onChange={() => toggleSelection(String(contact.id), createMemberIds, setCreateMemberIds)}
                    />
                    {contact.display_name}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <Button type="submit" disabled={busy || groupName.trim() === ''}>
            {busy ? 'Working…' : 'Create group'}
          </Button>
        </form>
      </Modal>

      <div className={styles.layout}>
        <section className={styles.card} aria-label={canListOrganisationGroups ? 'Organisation groups' : 'Your groups'}>
          <h3>{canListOrganisationGroups ? 'Organisation groups' : 'Your groups'}</h3>
          {groups.items.length === 0 ? (
            <p className={styles.muted}>
              {canListOrganisationGroups ? 'Your organisation has no groups yet.' : 'You have no joined or assigned groups yet.'}
            </p>
          ) : (
            <ul className={styles.groupList}>
              {groups.items.map((group) => (
                <li key={group.id}>
                  <button
                    type="button"
                    className={styles.groupButton}
                    aria-current={group.id === selectedId ? 'true' : undefined}
                    onClick={() => {
                      setSelectedId(group.id);
                      setAddMemberIds([]);
                    }}
                  >
                    <strong>{group.name}</strong>
                    <span>{group.members.length} members</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {selected !== null && (
          <section className={styles.card} aria-label={`${selected.name} group details`}>
            <div className={styles.heading}>
              <h3>{selected.name}</h3>
              {selected.is_member && (
                <Button variant="ghost" onClick={() => navigate(`/chats?conversation=${selected.id}`)}>
                  Open chat
                </Button>
              )}
            </div>

            {selected.can_manage && (
              <>
                <form className={styles.inlineForm} onSubmit={(event) => void renameGroup(event)}>
                  <TextField
                    label="Group name"
                    maxLength={100}
                    value={rename}
                    onChange={(event) => setRename(event.target.value)}
                    required
                  />
                  <Button type="submit" variant="ghost" disabled={busy || rename.trim() === '' || rename.trim() === selected.name}>
                    Rename
                  </Button>
                </form>

                {selectableContacts.length > 0 && (
                  <form className={styles.inlineForm} onSubmit={(event) => void requestMembers(event)}>
                    <fieldset className={styles.membersField}>
                      <legend id={addId}>Request new members</legend>
                      <div className={styles.options}>
                        {selectableContacts.map((contact) => (
                          <label key={contact.id}>
                            <input
                              type="checkbox"
                              checked={addMemberIds.includes(String(contact.id))}
                              onChange={() => toggleSelection(String(contact.id), addMemberIds, setAddMemberIds)}
                            />
                            {contact.display_name}
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    <Button type="submit" variant="ghost" disabled={busy || addMemberIds.length === 0}>
                      Request approval
                    </Button>
                  </form>
                )}
              </>
            )}

            {selected.membership_requests.length > 0 && (
              <>
                <h4>Membership requests</h4>
                <p className={styles.muted}>Approval gives the new member access to existing chat history and attachments.</p>
                <ul className={styles.memberList}>
                  {selected.membership_requests.map((request) => (
                    <li key={request.id}>
                      <span>
                        {request.display_name} <small>@{request.username} · Requested by @{request.requested_by}</small>
                      </span>
                      {request.can_review ? (
                        <div className={styles.requestActions}>
                          <Button
                            variant="ghost"
                            disabled={busy}
                            aria-label={`Approve membership for ${request.username}`}
                            onClick={() => void reviewMembership(request.id, 'approve', 'Membership approved.')}
                          >
                            Approve
                          </Button>
                          <Button
                            variant="ghost"
                            disabled={busy}
                            aria-label={`Decline membership for ${request.username}`}
                            onClick={() => void reviewMembership(request.id, 'decline', 'Membership declined.')}
                          >
                            Decline
                          </Button>
                        </div>
                      ) : request.requested_by === user?.username && (
                        <Button
                          variant="ghost"
                          disabled={busy}
                          aria-label={`Withdraw membership request for ${request.username}`}
                          onClick={() => void reviewMembership(request.id, 'decline', 'Membership request withdrawn.')}
                        >
                          Withdraw
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )}

            {canListOrganisationGroups && contacts.items.some((contact) => contact.role === 'group_manager') && (
              <>
                <h4>Group manager assignments</h4>
                <ul className={styles.memberList}>
                  {contacts.items.filter((contact) => contact.role === 'group_manager').map((contact) => {
                    const assigned = selected.manager_ids.includes(contact.id);
                    return (
                      <li key={contact.id}>
                        <span>{contact.display_name}</span>
                        <Button variant="ghost" disabled={busy}
                          onClick={() => void setManager(contact.id, !assigned)}>
                          {assigned ? 'Remove assignment' : 'Assign manager'}
                        </Button>
                      </li>
                    );
                  })}
                </ul>
              </>
            )}

            <h4>Members</h4>
            <ul className={styles.memberList}>
              {selected.members.map((member) => (
                <li key={member.user_id}>
                  <span>{member.display_name} <small>@{member.username}</small></span>
                  {selected.can_manage && (
                    <Button
                      variant="danger"
                      disabled={busy}
                      aria-label={`Remove ${member.display_name} from ${selected.name}`}
                      onClick={() => void removeMember(member.user_id)}
                    >
                      Remove
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  );
}
