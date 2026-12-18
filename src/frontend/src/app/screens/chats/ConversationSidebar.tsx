import { useMemo, useState } from 'react';
import Button from '../../../components/Button';
import type { ChatConversation } from '../../../types/api';
import { formatDateTime } from '../../../utils/format';
import styles from './ConversationSidebar.module.css';

interface ConversationSidebarProps {
  conversations: ChatConversation[];
  activeId: number | null;
  mobileOpen: boolean;
  socketStatus: 'connecting' | 'open' | 'closed';
  onSelect(conversationId: number): void;
  onOpenNewChat(): void;
  onOpenNewGroup(): void;
  onOpenSettings(): void;
}

function initials(name: string): string {
  return name.split(/\s+/).map((part) => part[0] ?? '').slice(0, 2).join('').toUpperCase();
}

export default function ConversationSidebar({
  conversations,
  activeId,
  mobileOpen,
  socketStatus,
  onSelect,
  onOpenNewChat,
  onOpenNewGroup,
  onOpenSettings,
}: ConversationSidebarProps) {
  const [filter, setFilter] = useState('');

  const filtered = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    if (needle === '') return conversations;
    return conversations.filter((item) => item.name.toLowerCase().includes(needle));
  }, [conversations, filter]);

  const directChats = filtered.filter((item) => item.kind === 'direct');
  const groupChats = filtered.filter((item) => item.kind === 'group');

  function renderItem(conversation: ChatConversation) {
    const isActive = conversation.id === activeId;
    return (
      <li key={conversation.id}>
        <button
          type="button"
          className={styles.item}
          aria-current={isActive ? 'true' : undefined}
          onClick={() => onSelect(conversation.id)}
        >
          <span
            className={conversation.kind === 'group' ? styles.groupAvatar : styles.avatar}
            aria-hidden="true"
          >
            {initials(conversation.name) || '?'}
          </span>
          <span className={styles.meta}>
            <span className={styles.rowTop}>
              <strong className={styles.name}>{conversation.name}</strong>
              {conversation.last_message_at && (
                <time className={styles.time} dateTime={conversation.last_message_at}>
                  {formatDateTime(conversation.last_message_at)}
                </time>
              )}
            </span>
            <span className={styles.preview}>
              {conversation.last_message
                ? conversation.last_message
                : conversation.kind === 'group'
                  ? 'Group chat'
                  : 'Direct message'}
            </span>
          </span>
        </button>
      </li>
    );
  }

  return (
    <aside
      className={`${styles.sidebar} ${mobileOpen ? styles.mobileOpen : ''}`}
      aria-label="Conversations"
    >
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <h1>Chats</h1>
          <span
            className={`${styles.statusDot} ${styles[socketStatus]}`}
            title={`Live connection: ${socketStatus}`}
            aria-label={`Connection status: ${socketStatus}`}
          />
        </div>
        <div className={styles.actions}>
          <Button type="button" className={styles.actionBtn} onClick={onOpenNewChat}>
            + New Chat
          </Button>
          <Button type="button" variant="ghost" className={styles.actionBtn} onClick={onOpenNewGroup}>
            + New Group
          </Button>
        </div>
        <label className="visually-hidden" htmlFor="sidebar-chat-filter">
          Search chats
        </label>
        <input
          id="sidebar-chat-filter"
          type="search"
          className={styles.search}
          placeholder="Search DMs or groups…"
          value={filter}
          onChange={(event) => setFilter(event.target.value)}
        />
      </div>

      <div className={styles.listScroll}>
        {directChats.length > 0 && (
          <section className={styles.section} aria-labelledby="dm-list-heading">
            <h2 id="dm-list-heading">Direct Messages</h2>
            <ul className={styles.list}>{directChats.map(renderItem)}</ul>
          </section>
        )}
        {groupChats.length > 0 && (
          <section className={styles.section} aria-labelledby="group-list-heading">
            <h2 id="group-list-heading">Groups</h2>
            <ul className={styles.list}>{groupChats.map(renderItem)}</ul>
          </section>
        )}
        {filtered.length === 0 && (
          <p className={styles.empty}>
            {conversations.length === 0
              ? 'No conversations yet. Start a DM or create a group!'
              : 'No matching conversations.'}
          </p>
        )}
      </div>

      <footer className={styles.footer}>
        <Button type="button" variant="ghost" className={styles.settingsBtn} onClick={onOpenSettings}>
          User Settings
        </Button>
      </footer>
    </aside>
  );
}
