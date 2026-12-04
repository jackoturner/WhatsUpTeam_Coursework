import { authStorage } from './auth';
import type {
  ApiErrorResponse,
  AuthResponse,
  Conversation,
  CreateConversationRequest,
  CreateOrganisationRequest,
  FileAttachment,
  LoginRequest,
  Message,
  Organisation,
  PaginatedMessagesResponse,
  RegisterRequest,
  SendMessageRequest,
  User,
} from '../types/contract';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: Record<string, string[]> | null;

  constructor(status: number, body: ApiErrorResponse['error']) {
    super(body.message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = body.code;
    this.details = body.details;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = authStorage.getToken();
  const headers = new Headers(options.headers);

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    // credentials: 'include', // Uncomment if using HTTP-only cookies instead of Bearer tokens
  });

  if (!response.ok) {
    let errorBody: ApiErrorResponse['error'] = {
      code: 'INTERNAL_ERROR',
      message: `Request failed with status ${response.status}`,
    };
    try {
      const parsed = (await response.json()) as ApiErrorResponse;
      if (parsed?.error) errorBody = parsed.error;
    } catch {
      // Fallback if response is not JSON
    }
    if (response.status === 401) {
      authStorage.clearToken();
    }
    throw new ApiClientError(response.status, errorBody);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  auth: {
    register: (data: RegisterRequest) =>
      request<AuthResponse>('/auth/register', { method: 'POST', body: JSON.stringify(data) }),
    login: (data: LoginRequest) =>
      request<AuthResponse>('/auth/login', { method: 'POST', body: JSON.stringify(data) }),
    me: () => request<User>('/auth/me'),
  },
  users: {
    search: (query: string) => request<User[]>(`/users?search=${encodeURIComponent(query)}`),
  },
  organisations: {
    list: () => request<Organisation[]>('/organisations'),
    create: (data: CreateOrganisationRequest) =>
      request<Organisation>('/organisations', { method: 'POST', body: JSON.stringify(data) }),
  },
  conversations: {
    list: (orgId: string) => request<Conversation[]>(`/organisations/${orgId}/conversations`),
    create: (orgId: string, data: CreateConversationRequest) =>
      request<Conversation>(`/organisations/${orgId}/conversations`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
  },
  messages: {
    list: (convId: string, cursor?: string) =>
      request<PaginatedMessagesResponse>(
        `/conversations/${convId}/messages${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`
      ),
    send: (convId: string, data: SendMessageRequest) =>
      request<Message>(`/conversations/${convId}/messages`, {
        method: 'POST',
        body: JSON.stringify(data),
      }),
  },
  files: {
    upload: (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      return request<FileAttachment>('/files', { method: 'POST', body: formData });
    },
  },
};