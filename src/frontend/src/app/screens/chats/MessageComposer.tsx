import { useId, useState } from 'react';
import type { FormEvent, KeyboardEvent } from 'react';
import Button from '../../../components/Button';
import { CHAT_MESSAGE_MAX_LENGTH } from '../../../types/api';
import styles from './MessageComposer.module.css';

interface MessageComposerProps {
  conversationName: string;
  disabled: boolean;
  onSend(body: string): Promise<void>;
}

export default function MessageComposer({
  conversationName,
  disabled,
  onSend,
}: MessageComposerProps) {
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const inputId = useId();

  async function submit() {
    const trimmed = draft.trim();
    if (trimmed === '' || disabled || sending) return;
    setSending(true);
    try {
      await onSend(trimmed);
      setDraft('');
    } finally {
      setSending(false);
    }
  }

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  }

  return (
    <form className={styles.composer} onSubmit={handleFormSubmit} aria-label="Send a message">
      <label htmlFor={inputId} className="visually-hidden">
        Message {conversationName}
      </label>
      <textarea
        id={inputId}
        className={styles.input}
        rows={1}
        maxLength={CHAT_MESSAGE_MAX_LENGTH}
        placeholder={`Message ${conversationName}…`}
        value={draft}
        disabled={disabled}
        onChange={(event) => setDraft(event.target.value)}
        onKeyDown={handleKeyDown}
      />
      <span className={styles.counter} aria-live="off">
        {draft.length}/{CHAT_MESSAGE_MAX_LENGTH}
      </span>
      <Button
        type="submit"
        className={styles.sendButton}
        disabled={disabled || sending || draft.trim() === ''}
      >
        {sending ? 'Sending…' : 'Send'}
      </Button>
    </form>
  );
}
