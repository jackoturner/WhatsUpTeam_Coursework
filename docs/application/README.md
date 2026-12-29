# Application features and permissions

## Sign-in and sessions

Sign-in starts with your work email and password. If you have enrolled an
authenticator, a second screen prompts for your code. The password step creates
a five-minute challenge. Every account, including employee accounts, must
enrol and verify an authenticator before opening the workspace.

Passwords are stored as PBKDF2-HMAC-SHA256 hashes. Session tokens are random,
expire after eight hours and are stored hashed in MySQL. State-changing
authentication requests use a double-submit CSRF token. Login attempts are
limited per client IP in the backend process.

Select **Register an organisation** from the sign-in screen and submit the
business name, work email, registered address, and business registry details.
Confirm the email address using the link sent to your work inbox. The platform
operator reviews the application against the official registry and verifies
that you can represent the organisation. After approval, a second link lets
the first administrator set a password and enrol an authenticator. Domains
assigned by the deployment operator are reserved for their workspaces.

## Account recovery

- **Employees who forgot their password or lost their authenticator.** Contact
  your system administrator.
  Authorised staff verify your identity and can send a recovery link to the
  work email already on your employee account. If you have lost access to
  that inbox, tell IT when you ask for help. Completing an IT reset
  revokes all active sessions and requires a fresh authenticator before
  workspace access.
- **Owners or IT administrators who lose access.** Use your platform
  operator's established support channel. The operator independently verifies
  your identity and authority before authorising a recovery link. Opening the
  link and setting a new password requires fresh authenticator enrolment.

Assisted recovery links expire after 30 minutes.

## Roles and access

- **Employees** can message colleagues in their organisation, access groups they
  belong to, report messages and manage their own account settings.
- **Group managers** can manage groups they are assigned to. All signed-in
  roles can create groups with colleagues in their organisation.
- **User administrators** can invite, disable and reactivate employee accounts.
- **Security reviewers** can review reported evidence and read organisation
  audit records.
- **Organisation administrators** can manage users, privileged roles and
  organisation policy. The Groups screen lists all groups in their organisation
  and lets them assign group managers.

Group settings and membership requests are separate from chat access. Admins
need group membership to open a chat, read its history, access attachments or
receive live messages. A manager or admin can request an addition to an existing
group. A different current member reviews the request in Groups, or the
requester can withdraw it. Approval gives
the new member access to the existing history and attachments, subject to the
attachment's controls. The audit log records requests, decisions and removals.
Report review gives security reviewers access to individually reported messages.
Evidence reads and role or account status changes appear in the audit log.

The API enforces roles, organisation boundaries and conversation membership.

In **Account settings → Organisation administration**, authorised staff can
invite users. Invitations use single-use work email links that expire after
24 hours. Employees set their own password when they accept.

Users can change their display name and password in Settings. A password change
requires the current password and a new password of at least 12 characters, and
revokes active sessions. An organisation must retain at least one active
administrator.

## Attachments

Use **Send** in a chat to post text, an attachment, or both as one message.
The classification picker appears after you select a file. Supported types are PDF, PNG,
JPEG, WebP and UTF-8 text, up to 10 MiB. Confidential files can be previewed by
conversation members but cannot be downloaded through the app. Non-confidential
files can be downloaded. Internal resharing is limited to conversations the
sender belongs to in the same organisation. It retains confidential classification.
Organisation administrators can require confidential classification for new uploads
and reshares in **Organisation settings**. FastAPI applies that policy before
storing the new copy and records the requested and effective classifications.
The setting applies from the time it is enabled.
The person who uploaded or reshared a file can select **Unshare** in the file
library. This removes access to that copy for everyone in its conversation and
preserves any accompanying message text. Copies already shared to other
conversations can be unshared by their respective sharers.

Confidential attachment actions open the Windows protected viewer. The
viewer uses Windows capture exclusion and restricts ordinary copy, save, and
print controls in its preview window. [Windows viewer setup](../development/README.md#confidential-preview-companion-on-windows)
The application validates file content and stores files outside the web root, but
does not scan uploads for malware.

Avatars support PNG, JPEG and WebP up to 2 MiB.

## Security audit

Security reviewers can open **Security audit → Audit logs** to see their
organisation's security events and filter by outcome. Entries include available
actor, target, reason and request identifiers. File preview and download entries
record the server's access decision. Audit details use metadata without recording
message text, attachment contents, passwords or authenticator codes.

Events without a verified organisation, such as rejected credentials, go to
the restricted backend log along with audit-log reads, retention activity and
audit write failures. [Deployment logging guidance](../deployment/README.md#security-logging)

## External messaging

The deployment operator associates one domain with each participating
organisation. Set `EXTERNAL_ORGANISATION_DOMAINS` to a JSON object mapping
domains to existing organisation IDs, for example
`{"northbridge.test": 1, "vanguard.test": 2, "harbour.test": 3}`. Replace the example IDs
with the IDs in the local database. These addresses identify registered
accounts in this deployment. External chat messages stay in the app.

In **Messages → New message**, look up an internal colleague or enter their full
registered email address. External lookups use the saved email address, and both
participants' email domains must match their operator-assigned workspace domains.
A request can include an optional plain-text introduction of up to 200
characters. Open **Message requests** in the Messages sidebar to accept, decline
or report an incoming request, or cancel an outgoing request. Reporting declines
the request and makes the introduction and reason available to security reviewers
in the recipient's workspace. Accepted external conversations appear in the same chat list
with an **External** label and support text only. Either participant can
revoke the connection, which closes conversation access for both.

In **Security audit → External access**, organisation administrators can disable external
messaging, limit it to a trusted set of registered domains, or allow all
registered domains. Both organisations' policies apply to new requests,
acceptances and sends. Both organisations must explicitly enable access before
their users can send a request. Requests, decisions, revocations and policy
changes are audited. Internal conversations, contacts and files remain scoped
to their own workspaces.

From **Security audit → External reports**, a security reviewer can
review request and message reports. **Block user** prevents that user from
sending, accepting or receiving new requests and messages with the reviewer's
organisation. Organisation administrators manage domain-wide access through
the external access policy. Historical messages stay available to their participants.

Development startup creates missing tables and applies schema updates. For a
deployed database, apply `005_external_messaging.sql`,
`006_external_access.sql`, `007_account_emails.sql`, and
`008_external_request_reports.sql`. Before switching an
existing deployment to email sign-in, assign the correct email to each existing
account. An administrator can assign missing addresses in **User management**.
If the first administrator cannot sign in, the deployment operator must assign
their address in the database. Keep the original user IDs so existing chats,
roles and reports stay linked.
