# Application features and permissions

## Sign-in and sessions

The app uses email and password sign-in. Email addresses are matched without
regard to case. The API exposes:

- `POST /api/auth/login` with `email` and `password` to authenticate and set an HttpOnly session cookie.
- `POST /api/auth/register` to create a new organisation and its first administrator, then start an authenticated session.
- `POST /api/auth/logout` to revoke the current database session.
- `GET /api/auth/me` to return the current user or `401`.

Passwords are stored as PBKDF2-HMAC-SHA256 hashes. Session tokens are random,
expire after eight hours and are stored hashed in MySQL. State-changing
authentication requests use a double-submit CSRF token. Login attempts are
limited per client IP in the backend process.

Select **Register an organisation** from the sign-in screen. The first
administrator can use **User management** to add organisation administrators or
assign the administrator role to existing users in their organisation. Registration
always creates a separate workspace, even when a display name is already in use.
Domains assigned by the deployment operator are reserved for their workspaces.
Registration uses the email address as a sign-in identifier. The app does not
send mailbox verification email.

## Roles and access

- **Employees** can message colleagues in their organisation, access groups they
  belong to, report messages and manage their own account settings.
- **Group managers** and organisation administrators can create and manage
  groups within their organisation.
- **Organisation administrators** can manage users and organisation settings,
  review reports and access security audit records.

The API enforces roles, organisation boundaries and conversation membership;
frontend navigation and route guards are not authorization controls.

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
sender belongs to in the same organisation, and retains the file classification.
The person who uploaded or reshared a file can select **Unshare** in the file
library. This removes access to that copy for everyone in its conversation and
preserves any accompanying message text. Copies already shared to other
conversations can be unshared by their respective sharers.

Previews are not DRM and cannot prevent screenshots or all browser-level copying.
The application validates file content and stores files outside the web root, but
does not scan uploads for malware.

Avatars support PNG, JPEG and WebP up to 2 MiB.

## External messaging

The deployment operator associates one domain with each participating
organisation. Set `EXTERNAL_ORGANISATION_DOMAINS` to a JSON object mapping
domains to existing organisation IDs, for example
`{"northbridge.test": 1, "vanguard.test": 2, "harbour.test": 3}`. Replace the example IDs
with the IDs in the local database. These addresses identify registered
accounts in this deployment. The app sends no external email.

In **Messages → New message**, look up an internal colleague or enter their full
registered email address. External lookups use the saved email address, and both
participants' email domains must match their operator-assigned workspace domains.
A request can include an optional plain-text introduction of up to 200
characters. Open **Message requests** in the Messages sidebar to accept, decline
or report an incoming request, or cancel an outgoing request. Reporting declines
the request and sends the introduction and reason to the recipient's workspace
administrators. The inbox updates automatically. Accepted external conversations appear in the same chat list
with an **External** label and support text only. Either participant can
revoke the connection, which closes conversation access for both.

In **Security audit → External access**, administrators can disable external
messaging, limit it to a trusted set of registered domains, or allow all
registered domains. Both organisations' policies apply to new requests,
acceptances and sends. Existing deployments default to allowing registered
domains with recipient consent. Requests, decisions, revocations and policy
changes are audited. Internal conversations, contacts and files remain scoped
to their own workspaces.

From **Security audit → External reports**, an organisation administrator can
review request and message reports. **Block user** prevents that user from
sending or receiving new requests and messages with the administrator's
organisation. **Block domain** applies the same restriction to the sender's
entire workspace. Both blocks also prevent request acceptance. Existing
messages stay available for review.

Development startup creates missing tables and applies schema updates. For a
deployed database, apply `005_external_messaging.sql`,
`006_external_access.sql`, `007_account_emails.sql`, and
`008_external_request_reports.sql`. Before switching an
existing deployment to email sign-in, assign the correct email to each existing
account. An administrator can assign missing addresses in **User management**.
If the first administrator cannot sign in, the deployment operator must assign
their address in the database. Keep the original user IDs so existing chats,
roles and reports stay linked.
