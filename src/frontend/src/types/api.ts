// Shapes of the sign-in contract. The backend owns authentication and authorization rules.

export type Role = 'employee' | 'group_manager' | 'user_admin' | 'security_reviewer' | 'org_admin';

export const ROLES: readonly Role[] = ['employee', 'group_manager', 'user_admin', 'security_reviewer', 'org_admin'];
export const ROLE_LABELS: Record<Role, string> = {
  employee: 'Employee', group_manager: 'Group manager', user_admin: 'User administrator',
  security_reviewer: 'Security reviewer', org_admin: 'Organisation administrator',
};

export interface Organisation {
  id: number;
  name: string;
  require_confidential_attachments: boolean;
}

export interface MessageAttachment {
  id: number;
  filename: string;
  content_type: string;
  size_bytes: number;
  is_confidential: boolean;
  created_at: string;
  can_download: boolean;
  can_unshare: boolean;
  preview_url: string;
  download_url: string | null;
}

export interface User {
  id: number;
  username: string;
  email: string | null;
  display_name: string;
  role: Role;
  organisation: Organisation;
  avatar_url: string | null;
  mfa_setup_required: boolean;
}

export type ReportReason = 'phishing' | 'sensitive_data' | 'malicious_file' | 'policy' | 'other';

export const REPORT_REASONS: readonly ReportReason[] = [
  'phishing',
  'sensitive_data',
  'malicious_file',
  'policy',
  'other',
];

export const REPORT_REASON_LABELS: Record<ReportReason, string> = {
  phishing: 'Possible phishing (suspicious link or email)',
  sensitive_data: 'Sensitive data request or leakage',
  malicious_file: 'Malicious attachment or file',
  policy: 'Policy violation',
  other: 'Other',
};

/** The message a user reports, as the report screen shows it. */
export interface ReportableMessage {
  id: number;
  conversation_name: string;
  author_name: string;
  body: string;
  created_at: string;
  /** Domain of an external address found in the message, or null. */
  detected_domain: string | null;
}

export interface ReportInput {
  messageId: number;
  reason: ReportReason;
  details: string;
}

export interface MessageReport {
  id: number;
  message_id: number;
  conversation_name: string;
  reporter_username: string;
  reason: string;
  message_body: string;
  created_at: string;
  review_status: 'open' | 'in_review' | 'resolved';
  reviewed_by_username: string | null;
  reviewed_at: string | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export interface AuditEvent {
  id: number;
  event_type: string;
  actor_username: string | null;
  timestamp: string;
  source_ip: string;
  details: string;
  outcome: string;
  reason_code: string | null;
  request_id: string | null;
  target_type: string | null;
  target_id: number | null;
}

export type AuditOutcome = 'success' | 'denied' | 'failed';

export interface ManagedUser {
  id: number;
  username: string;
  email: string | null;
  display_name: string;
  role: Role;
  is_active: boolean;
  is_invited: boolean;
}

export const CHAT_MESSAGE_MAX_LENGTH = 500;
export const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024;
export const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

export interface ChatConversation {
  id: number;
  kind: 'direct' | 'group';
  name: string;
  last_message?: string | null;
  last_message_at?: string | null;
  last_message_id: number | null;
  last_received_message_id: number | null;
  member_count?: number | null;
}

export type WsChatEvent =
  | { type: 'message.created'; message: ChatMessage }
  | { type: 'error'; detail: string };

export interface Contact {
  id: number;
  username: string;
  email: string | null;
  display_name: string;
  role: Role;
  avatar_url: string | null;
}

export interface GroupMember {
  user_id: number;
  username: string;
  display_name: string;
  role: Role;
}

export interface GroupMembershipRequest {
  id: number;
  user_id: number;
  username: string;
  display_name: string;
  requested_by: string;
  can_review: boolean;
}

export type GroupMembershipDecision = 'approve' | 'decline';

export interface ChatGroup {
  id: number;
  name: string;
  members: GroupMember[];
  can_manage: boolean;
  is_member: boolean;
  membership_requests: GroupMembershipRequest[];
  manager_ids: number[];
}

export interface ChatMessage {
  id: number;
  conversation_id: number;
  author_name: string;
  body: string;
  created_at: string;
  is_mine: boolean;
  attachments: MessageAttachment[];
}

export interface OrganisationRegistration {
  organisationName: string;
  email: string;
  businessAddress: string;
  registryJurisdiction: string;
  registryNumber: string;
}

export type ExternalDecision = 'accepted' | 'declined' | 'cancelled' | 'revoked';
export const EXTERNAL_INTRODUCTION_MAX_LENGTH = 200;
export type ExternalPolicyMode = 'disabled' | 'trusted' | 'registered';

export interface ExternalPolicy {
  mode: ExternalPolicyMode;
  trusted_domains: string[];
  registered_domains: string[];
}

export interface ExternalThread {
  id: number;
  contact: string;
  address: string | null;
  status: 'pending' | 'blocked' | ExternalDecision;
  incoming: boolean;
  organisation: string | null;
  introduction: string | null;
  last_message: string | null;
  last_message_at: string | null;
  last_message_id: number | null;
  last_received_message_id: number | null;
}

export interface ExternalMessage {
  id: number;
  body: string;
  created_at: string;
  is_mine: boolean;
}

export interface ExternalReport {
  id: number;
  kind: 'request' | 'message';
  domain: string | null;
  sender: string;
  reporter: string;
  reason: string;
  body: string | null;
  blocked: boolean;
  user_blocked: boolean;
}

export interface WhatsUpApi {
  auth: {
    register(payload: OrganisationRegistration): Promise<void>;
    verifyOrganisation(token: string): Promise<void>;
    activateOrganisation(token: string, displayName: string, password: string): Promise<User>;
    me(): Promise<User>;
    login(email: string, password: string): Promise<User | { mfa_required: true }>;
    verifyLogin(code: string): Promise<User>;
    completeAccountLink(token: string, password: string): Promise<void>;
    startMfa(password: string): Promise<{ secret: string; qr_base64: string }>;
    confirmMfa(code: string): Promise<User>;
    logout(): Promise<void>;
    updateProfile(displayName: string): Promise<User>;
    changePassword(currentPassword: string, newPassword: string): Promise<void>;
    uploadAvatar(file: File): Promise<User>;
    removeAvatar(): Promise<void>;
  };
  chats: {
    listConversations(): Promise<ChatConversation[]>;
    startDirect(contactId: number): Promise<ChatConversation>;
    listMessages(conversationId: number): Promise<ChatMessage[]>;
    send(conversationId: number, body: string): Promise<ChatMessage>;
    listAttachments(conversationId: number): Promise<MessageAttachment[]>;
    uploadAttachment(conversationId: number, file: File, confidential: boolean, caption?: string): Promise<ChatMessage>;
    unshareAttachment(conversationId: number, fileId: number): Promise<void>;
    reshareAttachment(
      sourceConversationId: number,
      fileId: number,
      targetConversationId: number,
    ): Promise<ChatMessage>;
  };
  contacts: {
    list(): Promise<Contact[]>;
  };
  external: {
    inbox(): Promise<{ domain: string | null; threads: ExternalThread[] }>;
    requestContact(address: string, introduction?: string): Promise<ExternalThread>;
    decide(threadId: number, decision: ExternalDecision): Promise<ExternalThread>;
    reportRequest(threadId: number, reason: string): Promise<ExternalThread>;
    messages(threadId: number, beforeId?: number): Promise<ExternalMessage[]>;
    send(threadId: number, body: string): Promise<ExternalMessage>;
    report(threadId: number, messageId: number, reason: string): Promise<void>;
    reports(beforeId?: number): Promise<ExternalReport[]>;
    blockDomain(reportId: number): Promise<void>;
    blockUser(reportId: number): Promise<void>;
    policy(): Promise<ExternalPolicy>;
    updatePolicy(mode: ExternalPolicyMode, trustedDomains: string[]): Promise<ExternalPolicy>;
  };
  groups: {
    list(includeManaged?: boolean): Promise<ChatGroup[]>;
    create(name: string, memberIds: number[]): Promise<ChatGroup>;
    rename(groupId: number, name: string): Promise<ChatGroup>;
    requestMembers(groupId: number, memberIds: number[]): Promise<ChatGroup>;
    reviewMembership(groupId: number, requestId: number, decision: GroupMembershipDecision): Promise<ChatGroup>;
    setManager(groupId: number, managerId: number, assigned: boolean): Promise<ChatGroup>;
    removeMember(groupId: number, memberId: number): Promise<ChatGroup>;
  };
  reports: {
    reportable(messageId: number): Promise<ReportableMessage>;
    submit(input: ReportInput): Promise<void>;
  };
  admin: {
    listReports(options: { offset: number; reviewStatus: string }): Promise<Page<MessageReport>>;
    updateReport(reportId: number, reviewStatus: MessageReport['review_status']): Promise<MessageReport>;
    listAuditEvents(options: { offset: number; outcome?: AuditOutcome }): Promise<Page<AuditEvent>>;
    listUsers(): Promise<ManagedUser[]>;
    createUser(input: { email: string; displayName: string; role: Role }): Promise<ManagedUser>;
    resendInvitation(userId: number): Promise<void>;
    recoverEmployee(userId: number, verificationReference: string): Promise<void>;
    updateUser(userId: number, input: { role?: Role; isActive?: boolean; email?: string }): Promise<ManagedUser>;
    updateOrganisation(settings: { name?: string; require_confidential_attachments?: boolean }): Promise<Organisation>;
  };
}
