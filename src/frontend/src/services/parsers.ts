import { ROLES } from '../types/api';
import type {
  AuditEvent,
  ChatConversation,
  ChatGroup,
  ChatMessage,
  Contact,
  ExternalMessage,
  ExternalPolicy,
  ExternalReport,
  ExternalThread,
  GroupMember,
  GroupMembershipRequest,
  ManagedUser,
  MessageAttachment,
  MessageReport,
  Organisation,
  Page,
  ReportableMessage,
  Role,
  User,
  WsChatEvent,
} from '../types/api';
import {
  isRecord,
  isSafeRelativeUrl,
  readArray,
  readBoolean,
  readNullableNumber,
  readNullableString,
  readNumber,
  readRecord,
  readString,
} from '../utils/guards';
import type { JsonRecord } from '../utils/guards';

function asRecord(value: unknown): JsonRecord {
  if (!isRecord(value)) {
    throw new TypeError('Expected an object.');
  }
  return value;
}

export function parseExternalThread(value: unknown): ExternalThread {
  const record = asRecord(value);
  const status = readString(record, 'status');
  if (status !== 'pending' && status !== 'accepted' && status !== 'declined'
    && status !== 'cancelled' && status !== 'revoked' && status !== 'blocked') throw new TypeError('Invalid request status.');
  return {
    id: readNumber(record, 'id'), contact: readString(record, 'contact'),
    address: readNullableString(record, 'address'), status, incoming: readBoolean(record, 'incoming'),
    organisation: readNullableString(record, 'organisation'),
    introduction: readNullableString(record, 'introduction'),
    last_message: readNullableString(record, 'last_message'),
    last_message_at: readNullableString(record, 'last_message_at'),
    last_message_id: readNullableNumber(record, 'last_message_id'),
    last_received_message_id: readNullableNumber(record, 'last_received_message_id'),
  };
}

export function parseExternalPolicy(value: unknown): ExternalPolicy {
  const record = asRecord(value);
  const mode = readString(record, 'mode');
  if (mode !== 'disabled' && mode !== 'trusted' && mode !== 'registered') throw new TypeError('Invalid external policy.');
  const domains = (key: string) => readArray(record, key).map((domain) => {
    if (typeof domain !== 'string') throw new TypeError('Invalid external domain.');
    return domain;
  });
  return { mode, trusted_domains: domains('trusted_domains'), registered_domains: domains('registered_domains') };
}

export function parseExternalInbox(value: unknown) {
  const record = asRecord(value);
  return { domain: readNullableString(record, 'domain'), threads: readArray(record, 'threads').map(parseExternalThread) };
}

export function parseExternalMessage(value: unknown): ExternalMessage {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'), body: readString(record, 'body'),
    created_at: readString(record, 'created_at'), is_mine: readBoolean(record, 'is_mine'),
  };
}

export function parseExternalReport(value: unknown): ExternalReport {
  const record = asRecord(value);
  const kind = readString(record, 'kind');
  if (kind !== 'request' && kind !== 'message') throw new TypeError('Invalid external report kind.');
  return {
    id: readNumber(record, 'id'), kind, sender: readString(record, 'sender'), reporter: readString(record, 'reporter'),
    domain: readNullableString(record, 'domain'), reason: readString(record, 'reason'),
    body: readNullableString(record, 'body'), blocked: readBoolean(record, 'blocked'),
    user_blocked: readBoolean(record, 'user_blocked'),
  };
}

export function parseExternalList<T>(parse: (item: unknown) => T) {
  return (value: unknown): T[] => {
    if (!Array.isArray(value)) throw new TypeError('Expected a list.');
    return value.map(parse);
  };
}

function isRole(value: string): value is Role {
  return (ROLES as readonly string[]).includes(value);
}

/** API links are kept only when they stay on our own origin. */
function sameOriginUrl(record: JsonRecord, key: string): string | null {
  const value = readNullableString(record, key);
  return isSafeRelativeUrl(value) ? value : null;
}

export function parseOrganisation(value: unknown): Organisation {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    name: readString(record, 'name'),
    require_confidential_attachments: record.require_confidential_attachments === undefined
      ? false : readBoolean(record, 'require_confidential_attachments'),
  };
}

export function parseUser(value: unknown): User {
  const record = asRecord(value);
  const role = readString(record, 'role');
  if (!isRole(role)) {
    throw new TypeError('Unknown role.');
  }
  return {
    id: readNumber(record, 'id'),
    username: readString(record, 'username'),
    email: readNullableString(record, 'email'),
    display_name: readString(record, 'display_name'),
    role,
    organisation: parseOrganisation(readRecord(record, 'organisation')),
    avatar_url: sameOriginUrl(record, 'avatar_url'),
    mfa_setup_required: readBoolean(record, 'mfa_setup_required'),
  };
}

export function parseReportable(value: unknown): ReportableMessage {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    conversation_name: readString(record, 'conversation_name'),
    author_name: readString(record, 'author_name'),
    body: readString(record, 'body'),
    created_at: readString(record, 'created_at'),
    detected_domain: readNullableString(record, 'detected_domain'),
  };
}

export function parseConversation(value: unknown): ChatConversation {
  const record = asRecord(value);
  const kind = readString(record, 'kind');
  if (kind !== 'direct' && kind !== 'group') {
    throw new TypeError('Unknown conversation kind.');
  }
  const lastMessage =
    record.last_message === undefined ? null : readNullableString(record, 'last_message');
  const lastMessageAt =
    record.last_message_at === undefined ? null : readNullableString(record, 'last_message_at');
  const memberCount =
    typeof record.member_count === 'number' && Number.isFinite(record.member_count)
      ? record.member_count
      : null;
  return {
    id: readNumber(record, 'id'),
    kind,
    name: readString(record, 'name'),
    last_message: lastMessage,
    last_message_at: lastMessageAt,
    last_message_id: readNullableNumber(record, 'last_message_id'),
    last_received_message_id: readNullableNumber(record, 'last_received_message_id'),
    member_count: memberCount,
  };
}

export function parseContact(value: unknown): Contact {
  const record = asRecord(value);
  const role = readString(record, 'role');
  if (!isRole(role)) {
    throw new TypeError('Unknown role.');
  }
  return {
    id: readNumber(record, 'id'),
    username: readString(record, 'username'),
    email: readNullableString(record, 'email'),
    display_name: readString(record, 'display_name'),
    role,
    avatar_url: sameOriginUrl(record, 'avatar_url'),
  };
}

export function parseGroupMember(value: unknown): GroupMember {
  const record = asRecord(value);
  const role = readString(record, 'role');
  if (!isRole(role)) {
    throw new TypeError('Unknown role.');
  }
  return {
    user_id: readNumber(record, 'user_id'),
    username: readString(record, 'username'),
    display_name: readString(record, 'display_name'),
    role,
  };
}

function parseGroupMembershipRequest(value: unknown): GroupMembershipRequest {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    user_id: readNumber(record, 'user_id'),
    username: readString(record, 'username'),
    display_name: readString(record, 'display_name'),
    requested_by: readString(record, 'requested_by'),
    can_review: readBoolean(record, 'can_review'),
  };
}

export function parseGroup(value: unknown): ChatGroup {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    name: readString(record, 'name'),
    members: readArray(record, 'members').map(parseGroupMember),
    can_manage: readBoolean(record, 'can_manage'),
    is_member: readBoolean(record, 'is_member'),
    membership_requests: readArray(record, 'membership_requests').map(parseGroupMembershipRequest),
    manager_ids: readArray(record, 'manager_ids').map((value) => {
      if (typeof value !== 'number') throw new TypeError('Invalid manager ID.');
      return value;
    }),
  };
}

export function parseChatMessage(value: unknown): ChatMessage {
  const record = asRecord(value);
  const rawAttachments = record.attachments === undefined ? [] : readArray(record, 'attachments');
  return {
    id: readNumber(record, 'id'),
    conversation_id: readNumber(record, 'conversation_id'),
    author_name: readString(record, 'author_name'),
    body: readString(record, 'body'),
    created_at: readString(record, 'created_at'),
    is_mine: readBoolean(record, 'is_mine'),
    attachments: rawAttachments.map(parseAttachment),
  };
}

export function parseWsChatEvent(value: unknown): WsChatEvent {
  const record = asRecord(value);
  const type = readString(record, 'type');
  if (type === 'message.created') {
    return {
      type: 'message.created',
      message: parseChatMessage(readRecord(record, 'message')),
    };
  }
  if (type === 'error') {
    return {
      type: 'error',
      detail: readString(record, 'detail'),
    };
  }
  throw new TypeError('Unknown WebSocket event type.');
}

export function parseAttachment(value: unknown): MessageAttachment {
  const record = asRecord(value);
  const downloadUrl = readNullableString(record, 'download_url');
  const previewUrl = readString(record, 'preview_url');
  const canDownload = readBoolean(record, 'can_download');
  const isConfidential = readBoolean(record, 'is_confidential');
  if (!isSafeRelativeUrl(previewUrl) || (downloadUrl !== null && !isSafeRelativeUrl(downloadUrl))) {
    throw new TypeError('Unsafe attachment URL.');
  }
  if (canDownload !== (downloadUrl !== null) || canDownload === isConfidential) {
    throw new TypeError('Invalid attachment permissions.');
  }
  return {
    id: readNumber(record, 'id'),
    filename: readString(record, 'filename'),
    content_type: readString(record, 'content_type'),
    size_bytes: readNumber(record, 'size_bytes'),
    is_confidential: isConfidential,
    created_at: readString(record, 'created_at'),
    can_download: canDownload,
    can_unshare: record.can_unshare === undefined ? false : readBoolean(record, 'can_unshare'),
    preview_url: previewUrl,
    download_url: downloadUrl,
  };
}

export function parseReport(value: unknown): MessageReport {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    message_id: readNumber(record, 'message_id'),
    conversation_name: readString(record, 'conversation_name'),
    reporter_username: readString(record, 'reporter_username'),
    reason: readString(record, 'reason'),
    message_body: readString(record, 'message_body'),
    created_at: readString(record, 'created_at'),
    review_status: readReviewStatus(record, 'review_status'),
    reviewed_by_username: readNullableString(record, 'reviewed_by_username'),
    reviewed_at: readNullableString(record, 'reviewed_at'),
  };
}

function readReviewStatus(record: JsonRecord, key: string): MessageReport['review_status'] {
  const status = readString(record, key);
  if (status !== 'open' && status !== 'in_review' && status !== 'resolved') {
    throw new TypeError('Unknown report status.');
  }
  return status;
}

export function parseAuditEvent(value: unknown): AuditEvent {
  const record = asRecord(value);
  return {
    id: readNumber(record, 'id'),
    event_type: readString(record, 'event_type'),
    actor_username: readNullableString(record, 'actor_username'),
    timestamp: readString(record, 'timestamp'),
    source_ip: readString(record, 'source_ip'),
    details: readString(record, 'details'),
    outcome: record.outcome === undefined ? 'success' : readString(record, 'outcome'),
    reason_code: readNullableString(record, 'reason_code'),
    request_id: readNullableString(record, 'request_id'),
    target_type: readNullableString(record, 'target_type'),
    target_id: readNullableNumber(record, 'target_id'),
  };
}

export function parseManagedUser(value: unknown): ManagedUser {
  const record = asRecord(value);
  const role = readString(record, 'role');
  if (!isRole(role)) {
    throw new TypeError('Unknown role.');
  }
  return {
    id: readNumber(record, 'id'),
    username: readString(record, 'username'),
    email: readNullableString(record, 'email'),
    display_name: readString(record, 'display_name'),
    role,
    is_active: readBoolean(record, 'is_active'),
    is_invited: readBoolean(record, 'is_invited'),
  };
}

/** Parses `{ "<key>": [ ... ] }` list envelopes. */
export function listOf<T>(key: string, parseItem: (value: unknown) => T) {
  return (value: unknown): T[] => readArray(asRecord(value), key).map(parseItem);
}

export function pageOf<T>(key: string, parseItem: (value: unknown) => T) {
  return (value: unknown): Page<T> => {
    const record = asRecord(value);
    return {
      items: readArray(record, key).map(parseItem),
      total: readNumber(record, 'total'),
      offset: readNumber(record, 'offset'),
      limit: readNumber(record, 'limit'),
    };
  };
}
