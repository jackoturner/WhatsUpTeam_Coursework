import { useCallback, useEffect, useState } from 'react';
import Notice from '../../../components/Notice';
import { useAuth } from '../../../features/auth/AuthContext';
import { useApi } from '../../../hooks/useApi';
import { useChatSocket } from '../../../hooks/useChatSocket';
import { navigate, useLocation } from '../../../hooks/useRoute';
import type { ChatConversation, ChatGroup, ChatMessage } from '../../../types/api';
import ConversationSidebar from './ConversationSidebar';
import CreateGroupModal from './CreateGroupModal';
import MessageComposer from './MessageComposer';
import MessageFeed from './MessageFeed';
import NewChatModal from './NewChatModal';
import SettingsModal from '../settings/SettingsModal';
import styles from './ChatsScreen.module.css';

type ModalKind = 'new-chat' | 'new-group' | 'settings' | null;

export default function ChatsScreen({ conversationId }: { conversationId?: string }) {
  const api = useApi();
  const { search } = useLocation();
  const { handleError } = useAuth();

  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [activeId, setActiveId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);

  const [mobileListOpen, setMobileListOpen] = useState(true);
  const [activeModal, setActiveModal] = useState<ModalKind>(null);

  const requestedParam = conversationId ?? search.get('conversation');
  const modalParam = search.get('modal');

  useEffect(() => {
    if (modalParam === 'new-chat' || modalParam === 'new-group' || modalParam === 'settings') {
      setActiveModal(modalParam);
    }
  }, [modalParam]);

  useEffect(() => {
    let active = true;
    setLoadingList(true);
    api.chats
      .listConversations()
      .then((items) => {
        if (!active) return;
        setConversations(items);
        const requestedNum =
          requestedParam !== null && /^\d{1,9}$/.test(requestedParam) ? Number(requestedParam) : null;
        const match = requestedNum !== null ? items.find((c) => c.id === requestedNum) : undefined;
        setActiveId((current) => match?.id ?? current ?? items[0]?.id ?? null);
      })
      .catch((err: unknown) => {
        if (active) setListError(handleError(err));
      })
      .finally(() => {
        if (active) setLoadingList(false);
      });
    return () => {
      active = false;
    };
  }, [api, handleError, requestedParam]);

  useEffect(() => {
    if (activeId === null) {
      setMessages([]);
      return;
    }
    let active = true;
    setLoadingMessages(true);
    setMessagesError(null);
    api.chats
      .listMessages(activeId)
      .then((items) => {
        if (active) setMessages(items);
      })
      .catch((err: unknown) => {
        if (active) setMessagesError(handleError(err));
      })
      .finally(() => {
        if (active) setLoadingMessages(false);
      });
    return () => {
      active = false;
    };
  }, [api, handleError, activeId]);

  const handleIncomingMessage = useCallback(
    (incoming: ChatMessage) => {
      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === incoming.conversation_id
            ? { ...conv, last_message: incoming.body, last_message_at: incoming.created_at }
            : conv,
        ),
      );
      if (incoming.conversation_id === activeId) {
        setMessages((prev) =>
          prev.some((msg) => msg.id === incoming.id) ? prev : [...prev, incoming],
        );
      }
    },
    [activeId],
  );

  const { status: socketStatus, sendMessage: sendOverSocket } = useChatSocket({
    enabled: true,
    onMessage: handleIncomingMessage,
    onError: (detail) => setSendError(detail),
  });

  function closeModal() {
    setActiveModal(null);
    if (modalParam !== null) {
      navigate('/chats', { replace: true });
    }
  }

  function selectConversation(id: number) {
    setActiveId(id);
    setMobileListOpen(false);
    setSendError(null);
  }

  async function handleSend(body: string) {
    if (activeId === null) return;
    setSendError(null);
    if (sendOverSocket(activeId, body)) {
      return;
    }
    try {
      const created = await api.chats.send(activeId, body);
      handleIncomingMessage(created);
    } catch (err) {
      setSendError(handleError(err));
      throw err;
    }
  }

  function handleDirectStarted(conversation: ChatConversation) {
    setConversations((prev) =>
      prev.some((item) => item.id === conversation.id) ? prev : [conversation, ...prev],
    );
    selectConversation(conversation.id);
  }

  function handleGroupCreated(group: ChatGroup) {
    const newConv: ChatConversation = {
      id: group.id,
      kind: 'group',
      name: group.name,
      member_count: group.members.length,
    };
    setConversations((prev) => [newConv, ...prev]);
    selectConversation(newConv.id);
  }

  if (loadingList) {
    return <p className={styles.state} aria-busy="true">Loading chats…</p>;
  }
  if (listError !== null) {
    return <div className={styles.state}><Notice tone="error">{listError}</Notice></div>;
  }

  const activeConversation = conversations.find((item) => item.id === activeId) ?? null;

  return (
    <div className={styles.layout}>
      <ConversationSidebar
        conversations={conversations}
        activeId={activeId}
        mobileOpen={mobileListOpen}
        socketStatus={socketStatus}
        onSelect={selectConversation}
        onOpenNewChat={() => setActiveModal('new-chat')}
        onOpenNewGroup={() => setActiveModal('new-group')}
        onOpenSettings={() => setActiveModal('settings')}
      />

      <section
        className={`${styles.threadPane} ${mobileListOpen ? '' : styles.mobileThreadOpen}`}
        aria-label={activeConversation ? `Chat with ${activeConversation.name}` : 'Chat workspace'}
      >
        <MessageFeed
          conversation={activeConversation}
          messages={messages}
          loading={loadingMessages}
          error={messagesError}
          onBackToList={() => setMobileListOpen(true)}
        />
        {sendError !== null && (
          <div className={styles.errorBanner}>
            <Notice tone="error">{sendError}</Notice>
          </div>
        )}
        {activeConversation !== null && (
          <MessageComposer
            conversationName={activeConversation.name}
            disabled={loadingMessages || messagesError !== null}
            onSend={handleSend}
          />
        )}
      </section>

      <NewChatModal
        open={activeModal === 'new-chat'}
        onClose={closeModal}
        onStarted={handleDirectStarted}
      />
      <CreateGroupModal
        open={activeModal === 'new-group'}
        onClose={closeModal}
        onCreated={handleGroupCreated}
      />
      <SettingsModal open={activeModal === 'settings'} onClose={closeModal} />
    </div>
  );
}
