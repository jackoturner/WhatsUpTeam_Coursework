import { useEffect, useId, useRef, useState } from 'react';
import type { KeyboardEvent, FormEvent } from 'react';
import Button from '../../../components/Button';
import { AttachmentPreviewAction, AttachmentPreviewDialog, ReshareAttachmentDialog } from '../../../components/AttachmentDialogs';
import Link from '../../../components/Link';
import { useAuth } from '../../../features/auth/AuthContext';
import { useChatActivity, useMarkConversationRead } from '../../../features/chat/ChatActivity';
import { useApi } from '../../../hooks/useApi';
import { navigate, useLocation } from '../../../hooks/useRoute';
import { CHAT_MESSAGE_MAX_LENGTH } from '../../../types/api';
import type { ChatConversation, ChatGroup, ChatMessage, ExternalThread, MessageAttachment } from '../../../types/api';
import { formatDateTime } from '../../../utils/format';
import ExternalConversation from '../external/ExternalConversation';
import MessageRequests from './MessageRequests';
import NewMessageDialog from './NewMessageDialog';
import styles from './ChatsScreen.module.css';

type Load<T> = { status: 'loading' } | { status: 'ready'; items: T[] } | { status: 'error'; text: string };

const FILTERS = ['All chats', 'Internal', 'External', 'Groups'] as const;

function initials(name: string): string {
  return name.split(/\s+/).map((part) => part[0] ?? '').slice(0, 2).join('').toUpperCase();
}

function conversationLabel(conversation: ChatConversation): string {
  return conversation.name;
}

function FileIcon() {
  return (
    <svg className={styles.fileIcon} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6 M9 16h6" />
    </svg>
  );
}

export default function ChatsScreen({ conversationId }: { conversationId?: string }) {
  const api = useApi();
  const { search } = useLocation();
  const { handleError, state } = useAuth();
  const requireConfidential = state.status === 'authenticated' && state.user.organisation.require_confidential_attachments;
  const {
    conversations, refreshConversations, unreadConversations, markConversationRead,
    threads, domain, externalUnavailable, refreshExternal, saveExternal, unreadExternal,
  } = useChatActivity();
  const [groups, setGroups] = useState<Load<ChatGroup>>({ status: 'loading' });
  const [selection, setSelection] = useState<{ id: number | null; requestedId: number | null } | null>(null);
  const [messageHistory, setMessages] = useState<{ id: number; load: Load<ChatMessage> } | null>(null);
  const [attachmentHistory, setAttachments] = useState<{ id: number; load: Load<MessageAttachment> } | null>(null);
  const [draft, setDraft] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [classification, setClassification] = useState<'confidential' | 'non-confidential' | null>(null);
  const [sending, setSending] = useState(false);
  const [previewingAttachment, setPreviewingAttachment] = useState<MessageAttachment | null>(null);
  const [resharingAttachment, setResharingAttachment] = useState<MessageAttachment | null>(null);
  const [shareProblem, setShareProblem] = useState<string | null>(null);
  const [shareNotice, setShareNotice] = useState<string | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(() => window.matchMedia('(min-width: 1101px)').matches);
  const [mobileListOpen, setMobileListOpen] = useState(true);
  const [compactChat, setCompactChat] = useState(() => window.matchMedia('(max-width: 760px)').matches);
  const [externalId, setExternalId] = useState<number | null>(null);
  const [showNew, setShowNew] = useState(search.get('new') === '1');
  const [requestTab, setRequestTab] = useState<'incoming' | 'sent' | null>(null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>('All chats');
  const [query, setQuery] = useState('');
  const [problem, setProblem] = useState<string | null>(null);
  const threadRef = useRef<HTMLUListElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const requestedId = conversationId ?? search.get('conversation');
  const requestedConversationId =
    requestedId !== null && requestedId !== undefined && /^\d{1,9}$/.test(requestedId)
      ? Number(requestedId)
      : null;

  const active = conversations.status === 'ready'
    ? conversations.items.find((conversation) => conversation.id === selection?.id)
    : undefined;
  const activeId = active?.id ?? null;
  const latestMessageId = active?.last_message_id;
  const activeExternal = threads.find((thread) => thread.id === externalId);
  const internalThreadOpen = activeExternal === undefined;
  const threadVisible = !compactChat || !mobileListOpen;
  const messages: Load<ChatMessage> = messageHistory !== null && messageHistory.id === activeId
    ? messageHistory.load : { status: 'loading' };
  const attachments: Load<MessageAttachment> = attachmentHistory !== null && attachmentHistory.id === activeId
    ? attachmentHistory.load : { status: 'loading' };
  useMarkConversationRead(
    markConversationRead, activeId, messages.status === 'ready' ? messages.items.at(-1)?.id : undefined,
    threadVisible && internalThreadOpen,
  );

  function openExternal(id: number) {
    setExternalId(id);
    setRequestTab(null);
    setMobileListOpen(false);
  }

  function closeNew() {
    setShowNew(false);
    if (search.get('new') === '1') navigate('/chats', { replace: true });
  }

  useEffect(() => {
    const mediaQuery = window.matchMedia('(min-width: 1101px)');
    const compactQuery = window.matchMedia('(max-width: 760px)');
    function syncDetails(event: MediaQueryListEvent) {
      setDetailsOpen(event.matches);
    }
    function syncCompact(event: MediaQueryListEvent) {
      setCompactChat(event.matches);
    }
    mediaQuery.addEventListener('change', syncDetails);
    compactQuery.addEventListener('change', syncCompact);
    return () => {
      mediaQuery.removeEventListener('change', syncDetails);
      compactQuery.removeEventListener('change', syncCompact);
    };
  }, []);

  useEffect(() => {
    void refreshConversations();
  }, [refreshConversations, requestedConversationId]);

  useEffect(() => {
    if (conversations.status !== 'ready') return;
    setSelection((current) => {
      if (current?.requestedId === requestedConversationId
        && conversations.items.some((item) => item.id === current.id)) return current;
      const requested = conversations.items.find((item) => item.id === requestedConversationId);
      if (requested !== undefined) return { id: requested.id, requestedId: requestedConversationId };
      const firstRead = conversations.items.find((item) => !unreadConversations.has(item.id));
      return { id: firstRead?.id ?? null, requestedId: null };
    });
  }, [conversations, requestedConversationId, unreadConversations]);

  useEffect(() => {
    let active = true;
    api.groups
      .list()
      .then((items) => {
        if (active) setGroups({ status: 'ready', items });
      })
      .catch((error: unknown) => {
        if (active) setGroups({ status: 'error', text: handleError(error) });
      });
    return () => {
      active = false;
    };
  }, [api, handleError]);

  useEffect(() => {
    if (activeId === null || !internalThreadOpen) return;
    let active = true;
    api.chats
      .listMessages(activeId)
      .then((items) => {
        if (active) setMessages({ id: activeId, load: { status: 'ready', items } });
      })
      .catch((error: unknown) => {
        if (active) setMessages({ id: activeId, load: { status: 'error', text: handleError(error) } });
      });
    return () => {
      active = false;
    };
  }, [api, handleError, activeId, latestMessageId, internalThreadOpen]);

  useEffect(() => {
    if (activeId === null || !internalThreadOpen) return;
    let active = true;
    api.chats
      .listAttachments(activeId)
      .then((items) => {
        if (active) setAttachments({ id: activeId, load: { status: 'ready', items } });
      })
      .catch((error: unknown) => {
        if (active) setAttachments({ id: activeId, load: { status: 'error', text: handleError(error) } });
      });
    return () => {
      active = false;
    };
  }, [api, handleError, activeId, latestMessageId, internalThreadOpen]);

  useEffect(() => {
    const thread = threadRef.current;
    if (thread !== null) thread.scrollTop = thread.scrollHeight;
  }, [messages]);

  function selectConversation(id: number) {
    if (sending) return;
    setExternalId(null);
    if (id === activeId) {
      setMobileListOpen(false);
      return;
    }
    setSelection({ id, requestedId: requestedConversationId });
    setMobileListOpen(false);
    setProblem(null);
  }

  function clearAttachment() {
    setFile(null);
    setClassification(null);
    if (fileInputRef.current !== null) fileInputRef.current.value = '';
  }

  const attachmentClassification = requireConfidential ? 'confidential' : classification;
  const canSend = !sending && activeId !== null && messages.status === 'ready'
    && (file === null ? draft.trim() !== '' : attachmentClassification !== null);

  async function send() {
    if (!canSend || activeId === null) return;
    setSending(true);
    setProblem(null);
    try {
      const body = draft.trim();
      const sent = file === null
        ? await api.chats.send(activeId, body)
        : await api.chats.uploadAttachment(activeId, file, attachmentClassification === 'confidential', body);
      setMessages((current) => {
        if (current?.id !== activeId || current.load.status !== 'ready'
          || current.load.items.some((item) => item.id === sent.id)) return current;
        return { id: activeId, load: { status: 'ready', items: [...current.load.items, sent] } };
      });
      void refreshConversations();
      setDraft('');
      clearAttachment();
    } catch (error) {
      setProblem(handleError(error));
    } finally {
      setSending(false);
    }
  }

  async function reshareAttachment(
    sourceConversationId: number,
    attachment: MessageAttachment,
    targetConversationId: number,
  ): Promise<boolean> {
    setShareProblem(null);
    setShareNotice(null);
    try {
      await api.chats.reshareAttachment(sourceConversationId, attachment.id, targetConversationId);
      void refreshConversations();
      const target = conversations.status === 'ready'
        ? conversations.items.find((conversation) => conversation.id === targetConversationId)
        : undefined;
      setShareNotice(`Attachment shared with ${target?.name ?? 'the selected conversation'}.`);
      return true;
    } catch (error) {
      setShareProblem(handleError(error));
      return false;
    }
  }

  function handleMessageKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void send();
    }
  }

  function submitMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send();
  }

  if (conversations.status === 'loading') {
    return <p className={styles.state} aria-busy="true">Loading conversations…</p>;
  }
  if (conversations.status === 'error') {
    return <p className={styles.notice} role="alert">{conversations.text}</p>;
  }
  const showDetails = detailsOpen && activeExternal === undefined && active !== undefined;
  const needle = query.trim().toLowerCase();
  const matches = (...fields: (string | null | undefined)[]) =>
    fields.some((value) => value?.toLowerCase().includes(needle));
  const directConversations = conversations.items.filter((conversation) =>
    conversation.kind === 'direct' && matches(conversation.name, conversation.last_message));
  const groupConversations = conversations.items.filter((conversation) =>
    conversation.kind === 'group' && matches(conversation.name, conversation.last_message));
  const matchingExternal = threads.filter((thread) =>
    (thread.status === 'accepted' || (thread.status === 'pending' && !thread.incoming))
    && matches(thread.contact, thread.address, thread.last_message));
  const pending = threads.filter((thread) => thread.incoming && thread.status === 'pending').length;
  const activeGroup = groups.status === 'ready'
    ? groups.items.find((group) => group.id === activeId)
    : undefined;

  function renderConversation(conversation: ChatConversation) {
    return (
      <li key={conversation.id}>
        <button
          type="button"
          className={styles.conversation}
          aria-current={conversation.id === activeId && activeExternal === undefined ? 'true' : undefined}
          disabled={sending}
          onClick={() => selectConversation(conversation.id)}
        >
          <span className={conversation.kind === 'group' ? styles.groupAvatar : styles.avatar} aria-hidden="true">
            {initials(conversationLabel(conversation))}
          </span>
          <span className={styles.conversationInfo}>
            <strong>{conversationLabel(conversation)}</strong>
            <small>{conversation.last_message ?? (conversation.kind === 'group' ? 'Group conversation' : 'Direct conversation')}</small>
          </span>
          {unreadConversations.has(conversation.id) && <span className={styles.unreadBadge}>Unread</span>}
        </button>
      </li>
    );
  }

  function renderExternal(thread: ExternalThread) {
    return (
      <li key={`external-${thread.id}`}>
        <button type="button" className={styles.conversation}
          aria-current={thread.id === activeExternal?.id ? 'true' : undefined}
          onClick={() => thread.status === 'accepted' ? openExternal(thread.id) : setRequestTab('sent')}>
          <span className={styles.avatar} aria-hidden="true">{initials(thread.contact)}</span>
          <span className={styles.conversationInfo}>
            <strong>{thread.contact} <span className={styles.externalBadge}>External</span></strong>
            <small>{thread.status === 'pending' ? 'Awaiting request acceptance' : thread.last_message ?? thread.organisation ?? thread.address}</small>
          </span>
          {unreadExternal.has(thread.id) && <span className={styles.unreadBadge}>Unread</span>}
        </button>
      </li>
    );
  }

  const recent = [
    ...(filter === 'All chats' || filter === 'Internal' ? directConversations.map((chat) => ({
      date: chat.last_message_at, element: renderConversation(chat),
    })) : []),
    ...(filter === 'All chats' || filter === 'External' ? matchingExternal.map((thread) => ({
      date: thread.last_message_at, element: renderExternal(thread),
    })) : []),
  ].sort((left, right) => (right.date ?? '').localeCompare(left.date ?? ''));
  const showGroups = (filter === 'All chats' || filter === 'Groups') && groupConversations.length > 0;

  return (
    <div className={`${styles.chat} ${showDetails ? '' : styles.chatDetailsHidden}`}>
      <aside
        className={`${styles.list} ${mobileListOpen ? styles.mobileListOpen : ''}`}
        aria-label="Conversation list"
      >
        <div className={styles.listHeader}>
          <h1>Messages</h1>
          <Button onClick={() => setShowNew(true)}>＋ New message</Button>
          <input className={styles.chatSearch} type="search" aria-label="Search conversations"
            placeholder="Search conversations" value={query} onChange={(event) => setQuery(event.target.value)} />
          <div className={styles.filters} aria-label="Chat filters">
            {FILTERS.map((item) => (
              <button type="button" key={item} aria-pressed={filter === item} onClick={() => setFilter(item)}>{item}</button>
            ))}
          </div>
          <Button variant="ghost" onClick={() => setRequestTab('incoming')}>
            Message requests {pending > 0 && <span className={styles.requestCount}>{pending}</span>}
          </Button>
          {externalUnavailable && <p role="status">External conversations are temporarily unavailable.</p>}
        </div>
        {recent.length > 0 && (
          <section className={styles.conversationSection} aria-labelledby="direct-heading">
            <h2 id="direct-heading">Recent chats</h2>
            <ul className={styles.conversations}>{recent.map((entry) => entry.element)}</ul>
          </section>
        )}
        {showGroups && (
          <section className={styles.conversationSection} aria-labelledby="groups-heading">
            <h2 id="groups-heading">Groups</h2>
            <ul className={styles.conversations}>{groupConversations.map(renderConversation)}</ul>
          </section>
        )}
        {!showGroups && recent.length === 0 && <p className={styles.noMatches}>No conversations match this view.</p>}
      </aside>

      <section
        className={`${styles.thread} ${mobileListOpen ? '' : styles.mobileThreadOpen}`}
        aria-label={`Conversation ${activeExternal?.contact ?? active?.name ?? ''}`.trim()}
      >
        {activeExternal !== undefined ? (
          <>
            <header className={styles.threadHeader}>
              <button type="button" className={styles.backToList} onClick={() => setMobileListOpen(true)}>‹ Chats</button>
              <div className={styles.threadHeading}>
                <h2>{activeExternal.contact} <span className={styles.externalBadge}>External</span></h2>
                <p>{activeExternal.organisation ?? activeExternal.address}</p>
              </div>
            </header>
            <div className={styles.externalPane}>
              {activeExternal.status === 'accepted'
                ? <ExternalConversation key={activeExternal.id} thread={activeExternal}
                    visible={threadVisible} onChanged={refreshExternal} />
                : <p role="status">This external connection is {activeExternal.status}.</p>}
            </div>
          </>
        ) : active === undefined ? (
          <div className={styles.emptyThread}>
            <p>Select a conversation to view messages.</p>
          </div>
        ) : (
          <>
            <header className={styles.threadHeader}>
              <button
                type="button"
                className={styles.backToList}
                onClick={() => setMobileListOpen(true)}
              >
                Back to conversations
              </button>
              <span className={active.kind === 'group' ? styles.groupAvatar : styles.avatar} aria-hidden="true">
                {initials(conversationLabel(active))}
              </span>
              <div className={styles.threadHeading}>
                <h2>{conversationLabel(active)}</h2>
                <p>{activeGroup ? `${activeGroup.members.length} members` : 'Private conversation'}</p>
              </div>
              <Button
                variant="ghost"
                className={styles.detailsToggle}
                aria-expanded={detailsOpen}
                onClick={() => setDetailsOpen((open) => !open)}
              >
                {detailsOpen ? 'Hide details' : 'Details'}
              </Button>
            </header>

            {messages.status === 'loading' && <p className={styles.state} aria-busy="true">Loading messages…</p>}
            {messages.status === 'error' && <p className={styles.notice} role="alert">{messages.text}</p>}
            {messages.status === 'ready' && messages.items.length === 0 && (
              <p className={styles.emptyThread}>No messages yet. Send the first message.</p>
            )}
            {messages.status === 'ready' && messages.items.length > 0 && (
              <ul className={styles.messages} ref={threadRef} aria-live="polite">
                {messages.items.map((message) => (
                  <li key={message.id} className={message.is_mine ? styles.mine : styles.theirs}>
                    <span className={styles.messageAvatar} aria-hidden="true">{initials(message.author_name)}</span>
                    <div className={styles.messageContent}>
                      <p className={styles.meta}>
                        <span className={styles.author}>{message.author_name}</span>
                        <time dateTime={message.created_at}>{formatDateTime(message.created_at)}</time>
                      </p>
                      <p className={styles.body}>{message.body}</p>
                      {message.attachments.map((attachment) => (
                        <div className={styles.messageAttachment} key={attachment.id}>
                          <span className={attachment.is_confidential ? styles.confidential : styles.nonConfidential}>
                            {attachment.is_confidential ? 'Confidential · preview only' : 'Non-confidential'}
                          </span>
                          <div className={styles.attachmentName}>
                            <FileIcon />
                            <strong>{attachment.filename}</strong>
                          </div>
                          <div className={styles.attachmentActions}>
                            <AttachmentPreviewAction attachment={attachment} onPreview={setPreviewingAttachment} />
                            {attachment.can_download && attachment.download_url !== null && (
                              <a href={attachment.download_url} className={styles.downloadAttachment}>Download</a>
                            )}
                            <Button
                              variant="ghost"
                              onClick={() => {
                                setShareProblem(null);
                                setResharingAttachment(attachment);
                              }}
                            >
                              Share internally
                            </Button>
                          </div>
                        </div>
                      ))}
                      {!message.is_mine && (
                        <Link to={`/reporting?message=${message.id}`} className={styles.report}>
                          Report message
                        </Link>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {problem !== null && <p className={styles.notice} role="alert">{problem}</p>}
            {shareNotice !== null && <p className={styles.success} role="status">{shareNotice}</p>}
            <div className={styles.composerArea}>
              {file !== null && (
                <div className={styles.draftAttachment}>
                  <label className={styles.classificationLabel} htmlFor={`${inputId}-classification`}>
                    {requireConfidential ? 'Classification required by your organisation' : 'File classification'}
                  </label>
                  <select
                    id={`${inputId}-classification`}
                    value={attachmentClassification ?? ''}
                    onChange={(event) => {
                      const value = event.target.value;
                      setClassification(value === '' ? null : value as 'confidential' | 'non-confidential');
                    }}
                    disabled={sending || requireConfidential}
                  >
                    <option value="">Choose classification</option>
                    <option value="confidential">Confidential</option>
                    <option value="non-confidential">Non-confidential</option>
                  </select>
                  <div className={styles.fileSelection}>
                    <FileIcon />
                    <span className={styles.fileDescription}>
                      <strong title={file.name}>{file.name}</strong>
                      <small>{Math.max(1, Math.ceil(file.size / 1024))} KB</small>
                    </span>
                    <button
                      type="button"
                      aria-label="Remove selected file"
                      onClick={clearAttachment}
                      disabled={sending}
                    >
                      ×
                    </button>
                  </div>
                </div>
              )}
              <form className={styles.composer} onSubmit={submitMessage} aria-label="Send a message">
                <Button
                  variant="ghost"
                  className={styles.attachButton}
                  aria-label="Attach file"
                  title="Attach file"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={sending || activeId === null}
                >
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                    <path d="m8 12.5 6.7-6.7a3 3 0 0 1 4.2 4.2l-8.5 8.5a5 5 0 0 1-7.1-7.1l8.2-8.2" />
                  </svg>
                </Button>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp,.txt"
                  onChange={(event) => {
                    setFile(event.target.files?.[0] ?? null);
                    setClassification(null);
                  }}
                  disabled={sending || activeId === null}
                  hidden
                />
                <label htmlFor={inputId} className="visually-hidden">Message</label>
                <textarea
                  id={inputId}
                  className={styles.input}
                  rows={1}
                  autoComplete="off"
                  maxLength={CHAT_MESSAGE_MAX_LENGTH}
                  placeholder={`Message ${conversationLabel(active)}…`}
                  value={draft}
                  disabled={sending || activeId === null || messages.status !== 'ready'}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={handleMessageKeyDown}
                />
                <Button type="submit" className={styles.sendButton} disabled={!canSend}>
                  {sending ? 'Sending…' : 'Send'}
                </Button>
              </form>
            </div>
          </>
        )}
      </section>

      {active !== undefined && activeExternal === undefined && (
        <aside
          className={`${styles.details} ${detailsOpen ? '' : styles.detailsHidden}`}
          aria-label="Conversation details"
        >
          <div className={styles.detailsHeader}>
            <h2>Conversation details</h2>
            <button type="button" aria-label="Close conversation details" onClick={() => setDetailsOpen(false)}>×</button>
          </div>
          <div className={styles.detailsIdentity}>
            <span className={active.kind === 'group' ? styles.detailGroupAvatar : styles.detailAvatar} aria-hidden="true">
              {initials(conversationLabel(active))}
            </span>
            <h3>{conversationLabel(active)}</h3>
            <p>{active.kind === 'group' ? 'Group conversation' : 'Direct conversation'}</p>
          </div>
          {activeGroup !== undefined && (
            <section className={styles.detailSection}>
              <div className={styles.sectionHeading}>
                <h3>Members ({activeGroup.members.length})</h3>
                {activeGroup.can_manage && <Link to="/groups">Manage</Link>}
              </div>
              <ul className={styles.memberList}>
                {activeGroup.members.slice(0, 7).map((member) => (
                  <li key={member.user_id}>
                    <span className={styles.memberAvatar} aria-hidden="true">{initials(member.display_name)}</span>
                    <span>{member.display_name}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className={styles.detailSection}>
            <h3>Shared files ({attachments.status === 'ready' ? attachments.items.length : '…'})</h3>
            {attachments.status === 'loading' && <p className={styles.detailMuted} aria-busy="true">Loading files…</p>}
            {attachments.status === 'error' && <p className={styles.notice} role="alert">{attachments.text}</p>}
            {attachments.status === 'ready' && attachments.items.length === 0 && (
              <p className={styles.detailMuted}>No shared files yet.</p>
            )}
            {attachments.status === 'ready' && attachments.items.length > 0 && (
              <ul className={styles.fileList}>
                {attachments.items.map((attachment) => (
                  <li key={attachment.id}>
                    <span className={styles.fileItemName}>
                      {attachment.filename}
                      {attachment.is_confidential && <span className={styles.confidential}>Confidential</span>}
                    </span>
                    <div className={styles.attachmentActions}>
                      <AttachmentPreviewAction attachment={attachment} onPreview={setPreviewingAttachment} />
                      {attachment.can_download && attachment.download_url !== null && (
                        <a href={attachment.download_url} className={styles.downloadAttachment}>Download</a>
                      )}
                      <Button
                        variant="ghost"
                        onClick={() => {
                          setShareProblem(null);
                          setResharingAttachment(attachment);
                        }}
                      >
                        Share
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </aside>
      )}
      <AttachmentPreviewDialog
        attachment={previewingAttachment}
        onClose={() => setPreviewingAttachment(null)}
      />
      {conversations.status === 'ready' && active !== undefined && resharingAttachment !== null && (
        <ReshareAttachmentDialog
          attachment={resharingAttachment}
          sourceConversationId={active.id}
          conversations={conversations.items}
          error={shareProblem}
          onClose={() => setResharingAttachment(null)}
          onShare={(targetConversationId) =>
            reshareAttachment(active.id, resharingAttachment, targetConversationId)}
        />
      )}
      {showNew && <NewMessageDialog domain={domain} onClose={closeNew}
        onInternal={(id) => { closeNew(); selectConversation(id); navigate(`/chats?conversation=${id}`); }}
        onExternal={(thread) => {
          closeNew();
          saveExternal(thread);
          if (thread.status === 'accepted') openExternal(thread.id);
          else setRequestTab(thread.incoming ? 'incoming' : 'sent');
        }} />}
      {requestTab !== null && <MessageRequests key={requestTab} initialTab={requestTab} threads={threads}
        onClose={() => setRequestTab(null)} onUpdate={saveExternal} onOpen={openExternal} />}
    </div>
  );
}
