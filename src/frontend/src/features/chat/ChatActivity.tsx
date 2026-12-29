import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useApi } from '../../hooks/useApi';
import { useChatSocket } from '../../hooks/useChatSocket';
import type { ChatConversation, ExternalThread } from '../../types/api';
import { useAuth } from '../auth/AuthContext';

type ConversationList =
  | { status: 'loading' }
  | { status: 'ready'; items: ChatConversation[] }
  | { status: 'error'; text: string };

type MarkRead = (id: number, messageId: number) => void;
type MessageSummary = { id: number; last_received_message_id: number | null };
const EMPTY_CONVERSATIONS: readonly ChatConversation[] = [];

function useUnread(items: readonly MessageSummary[]) {
  const [read, setRead] = useState<ReadonlyMap<number, number> | null>(null);
  const initialise = useCallback((snapshot: readonly MessageSummary[]) => {
    // Use the first inbox as the starting point for this workspace session.
    setRead((current) => current ?? new Map(snapshot.map((item) => [item.id, item.last_received_message_id ?? 0])));
  }, []);
  const markRead: MarkRead = useCallback((id, messageId) => {
    setRead((current) => current === null || messageId <= (current.get(id) ?? 0)
      ? current
      : new Map(current).set(id, messageId));
  }, []);
  const unread = useMemo(() => new Set(read === null ? [] : items
    .filter((item) => (item.last_received_message_id ?? 0) > (read.get(item.id) ?? 0))
    .map((item) => item.id)), [items, read]);
  return { initialise, markRead, unread };
}

interface ChatActivity {
  conversations: ConversationList;
  refreshConversations(): Promise<void>;
  unreadConversations: ReadonlySet<number>;
  markConversationRead: MarkRead;
  threads: ExternalThread[];
  domain: string | null;
  externalUnavailable: boolean;
  refreshExternal(): Promise<void>;
  saveExternal(thread: ExternalThread): void;
  unreadExternal: ReadonlySet<number>;
  markExternalRead: MarkRead;
}

const ChatActivityContext = createContext<ChatActivity | null>(null);

export function ChatActivityProvider({ enabled, children }: { enabled: boolean; children: ReactNode }) {
  const api = useApi();
  const { handleError } = useAuth();
  const [conversations, setConversations] = useState<ConversationList>({ status: 'loading' });
  const [threads, setThreads] = useState<ExternalThread[]>([]);
  const [domain, setDomain] = useState<string | null>(null);
  const [externalUnavailable, setExternalUnavailable] = useState(false);
  const conversationVersion = useRef(0);
  const inboxVersion = useRef(0);
  const { initialise: initialiseConversations, markRead: markConversationRead, unread: unreadConversations } =
    useUnread(conversations.status === 'ready' ? conversations.items : EMPTY_CONVERSATIONS);
  const { initialise: initialiseExternal, markRead: markExternalRead, unread: unreadExternal } = useUnread(threads);

  const refreshConversations = useCallback(async () => {
    const version = ++conversationVersion.current;
    try {
      const items = await api.chats.listConversations();
      if (version !== conversationVersion.current) return;
      initialiseConversations(items);
      setConversations({ status: 'ready', items });
    } catch (error) {
      if (version !== conversationVersion.current) return;
      const text = handleError(error);
      setConversations((current) => current.status === 'ready' ? current : { status: 'error', text });
    }
  }, [api, handleError, initialiseConversations]);

  const refreshExternal = useCallback(async () => {
    const version = ++inboxVersion.current;
    try {
      const inbox = await api.external.inbox();
      if (version !== inboxVersion.current) return;
      initialiseExternal(inbox.threads);
      setThreads(inbox.threads);
      setDomain(inbox.domain);
      setExternalUnavailable(false);
    } catch (error) {
      if (version !== inboxVersion.current) return;
      handleError(error);
      setExternalUnavailable(true);
    }
  }, [api, handleError, initialiseExternal]);

  function saveExternal(thread: ExternalThread) {
    setThreads((current) => [thread, ...current.filter((item) => item.id !== thread.id)]);
    void refreshExternal();
  }

  // Message history and previews remain authoritative on the HTTP API.
  const { status } = useChatSocket({
    enabled: enabled && conversations.status !== 'loading',
    onMessage: refreshConversations,
  });

  useEffect(() => {
    if (!enabled) return;
    function refreshInboxes() {
      void refreshConversations();
      void refreshExternal();
    }
    refreshInboxes();
    window.addEventListener('focus', refreshInboxes);
    return () => {
      conversationVersion.current++;
      inboxVersion.current++;
      window.removeEventListener('focus', refreshInboxes);
    };
  }, [enabled, refreshConversations, refreshExternal]);

  useEffect(() => {
    if (!enabled) return;
    if (status === 'open') void refreshConversations();
    const timer = window.setInterval(() => {
      if (document.hidden) return;
      if (status !== 'open') void refreshConversations();
      void refreshExternal();
    }, 8000);
    return () => window.clearInterval(timer);
  }, [enabled, status, refreshConversations, refreshExternal]);

  return (
    <ChatActivityContext.Provider value={{
      conversations, refreshConversations, unreadConversations, markConversationRead,
      threads, domain, externalUnavailable, refreshExternal, saveExternal, unreadExternal, markExternalRead,
    }}>
      {children}
    </ChatActivityContext.Provider>
  );
}

export function useChatActivity() {
  const activity = useContext(ChatActivityContext);
  if (activity === null) throw new Error('useChatActivity must be used inside ChatActivityProvider.');
  return activity;
}

export function useMarkConversationRead(markRead: MarkRead, id: number | null, messageId: number | undefined, visible: boolean) {
  useEffect(() => {
    if (!visible || id === null || messageId === undefined) return;
    const markVisibleRead = () => {
      if (!document.hidden) markRead(id, messageId);
    };
    markVisibleRead();
    document.addEventListener('visibilitychange', markVisibleRead);
    return () => document.removeEventListener('visibilitychange', markVisibleRead);
  }, [markRead, id, messageId, visible]);
}
