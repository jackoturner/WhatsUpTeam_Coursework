// --- Standard Error Shape ---
export type ErrorCode =
  | 'BAD_REQUEST'
  | 'UNAUTHORIZED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'VALIDATION_ERROR'
  | 'INTERNAL_ERROR';

export interface ApiErrorResponse {
  error: {
    code: ErrorCode | string;
    message: string;
    details?: Record<string, string[]> | null;
  };
}

// --- Core Database Entities ---
export interface User {
  id: string;
  email: string;
  username: string;
  avatarUrl: string | null;
  createdAt: string;
}

export interface Organisation {
  id: string;
  name: string;
  ownerId: string;
  createdAt: string;
}

export interface OrganisationMember {
  organisationId: string;
  userId: string;
  role: 'ADMIN' | 'MEMBER';
  user?: Pick<User, 'id' | 'username' | 'avatarUrl'>;
}

export interface Conversation {
  id: string;
  organisationId: string;
  title: string | null;
  isGroup: boolean;
  lastMessage?: Message | null;
  createdAt: string;
}

export interface FileAttachment {
  id: string;
  uploaderId: string;
  fileName: string;
  mimeType: string;
  sizeBytes: number;
  url: string;
  createdAt: string;
}

export interface Message {
  id: string;
  conversationId: string;
  senderId: string;
  sender?: Pick<User, 'id' | 'username' | 'avatarUrl'>;
  content: string;
  file?: FileAttachment | null;
  createdAt: string;
  updatedAt?: string;
}

// --- REST Request & Response Payloads ---
export interface RegisterRequest {
  email: string;
  username: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface AuthResponse {
  user: User;
  token: string;
}

export interface CreateOrganisationRequest {
  name: string;
}

export interface CreateConversationRequest {
  participantIds: string[];
  title?: string;
}

export interface SendMessageRequest {
  content: string;
  fileId?: string;
}

export interface PaginatedMessagesResponse {
  messages: Message[];
  nextCursor: string | null;
}

// --- WebSocket Conventions ---
export type WsClientEvent =
  | { event: 'message:send'; payload: { conversationId: string; content: string; fileId?: string } }
  | { event: 'typing:start'; payload: { conversationId: string } }
  | { event: 'typing:stop'; payload: { conversationId: string } };

export type WsServerEvent =
  | { event: 'message:new'; payload: Message }
  | { event: 'typing:update'; payload: { conversationId: string; userId: string; isTyping: boolean } }
  | { event: 'presence:update'; payload: { userId: string; status: 'online' | 'offline' } }
  | { event: 'error'; payload: ApiErrorResponse['error'] };