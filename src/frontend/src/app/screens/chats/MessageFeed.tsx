import { useEffect, useRef } from 'react';
import mascotImage from '../../../assets/whatsup-teams-mascot.png';
import type { ChatConversation, ChatMessage } from '../../../types/api';
import { formatDateTime } from '../../../utils/format';
import styles from './MessageFeed.module.css';

interface MessageFeedProps {
  conversation: ChatConversation | null;
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  onBackToList(): void;
}

function initials(name: string): string {
  return name.split(/\s+/).map((part) => part[0] ?? '').slice(0, 2).join('').toUpperCase();
}

export default function MessageFeed({
  conversation,
  messages,
  loading,
  error,
  onBackToList,
}: MessageFeedProps) {
  const listRef = useRef<HTMLUListElement>(null);

  useEffect(() => {
    const el = listRef.current;
    if (el !== null) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages, conversation?.id]);

  if (conversation === null) {
    return (
      <div className={styles.welcome}>
        <img src={mascotImage} alt="What's Up Teams mascot" className={styles.mascot} />
        <h2>Welcome to What&apos;s Up Teams</h2>
        <p>Select a direct chat or group from the left sidebar, or start a new conversation.</p>
      </div>
    );
  }

  return (
    <div className={styles.wrapper}>
      <header className={styles.header}>
        <button type="button" className={styles.backBtn} onClick={onBackToList}>
          ← Chats
        </button>
        <span
          className={conversation.kind === 'group' ? styles.groupAvatar : styles.avatar}
          aria-hidden="true"
        >
          {initials(conversation.name) || '?'}
        </span>
        <div className={styles.heading}>
          <h2>{conversation.name}</h2>
          <p>
            {conversation.kind === 'group'
              ? `Group · ${conversation.member_count ?? 'Team'} members`
              : 'Direct conversation'}
          </p>
        </div>
      </header>

      <div className={styles.feedArea}>
        {loading && (
          <p className={styles.stateText} aria-busy="true">
            Loading messages…
          </p>
        )}
        {!loading && error !== null && (
          <p className={styles.errorText} role="alert">
            {error}
          </p>
        )}
        {!loading && error === null && messages.length === 0 && (
          <p className={styles.stateText}>No messages yet. Say hello!</p>
        )}
        {!loading && error === null && messages.length > 0 && (
          <ul className={styles.messages} ref={listRef} aria-live="polite">
            {messages.map((message) => (
              <li
                key={message.id}
                className={message.is_mine ? styles.rowMine : styles.rowTheirs}
              >
                <div className={message.is_mine ? styles.bubbleMine : styles.bubbleTheirs}>
                  <p className={styles.meta}>
                    <strong>{message.is_mine ? 'You' : message.author_name}</strong>
                    <time dateTime={message.created_at}>{formatDateTime(message.created_at)}</time>
                  </p>
                  <p className={styles.body}>{message.body}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
