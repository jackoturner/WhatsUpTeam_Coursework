# Deployment guidance

The Docker Compose setup is for local development and coursework testing; it is
not production-ready without additional controls.

Before deployment:

- Use unique, strong database credentials and keep `.env` and all secrets out of
  source control.
- Do not enable the development `devtools` profile, sample-data seeder or
  phpMyAdmin.
- Serve the app through a trusted TLS-terminating reverse proxy, redirect HTTP
  to HTTPS, and configure HSTS at the TLS edge. `compose.tls.yaml` provides
  HTTPS and HSTS in the frontend container. Set `TLS_CERT_DIR` to a directory
  with a trusted `tls.crt` and `tls.key`, readable by user ID 101.
- Keep `SESSION_COOKIE_SECURE=true` and `API_DOCS_ENABLED=false`, the defaults
  in the base Compose file.
- Back up and restore MySQL and the attachment-storage volume together.
- Add malware scanning before accepting untrusted files in production.
- Use a shared rate-limit store when deploying multiple backend processes or
  instances; the current login limit is process-local.
- Apply database migrations using a reviewed deployment procedure after taking
  a backup. Development schema upgrades are not run by the static runtime image.

## Account security

Use the base Compose file for a shared deployment. Apply migration
`010_account_security.sql` and `011_organisation_applications.sql` to existing
databases that have yet to receive them. Migration 010 assigns existing group
managers to their joined groups. An organisation administrator can then assign
the User Administrator and Security Reviewer roles and review group assignments.

Set `MFA_ENCRYPTION_KEY` to a persistent Fernet key from the deployment secret
store. Generate it with `Fernet.generate_key()` from the installed
`cryptography.fernet` module. Protect and back up this key with the database.
Changing it invalidates existing authenticator secrets. Every account must
enrol an authenticator to use the workspace. Existing users who have yet to
enrol are prompted at sign-in. During enrolment the user provides their
password and verifies a code from their authenticator app.
`npm run dev` generates a local key when needed.

For registration, invitations and assisted recovery links, configure `APP_PUBLIC_URL` to the trusted
HTTPS app URL, `SMTP_HOST`, `SMTP_PORT` and `SMTP_FROM`. The relay must support
STARTTLS. Supply `SMTP_USERNAME` and `SMTP_PASSWORD` if it requires credentials.
Confirm mail delivery in the deployment environment before inviting real users.

Report evidence expires after 90 days and audit records after 365 days by
default. Configure `REPORT_RETENTION_DAYS` and `AUDIT_RETENTION_DAYS` to select
approved periods. The base Compose deployment purges expired reports, audit
events and account links on startup and once a day. To run retention from a
separate scheduler, set `SECURITY_RECORD_PURGE_ENABLED=false` and schedule
`python -m app.prune_security_records` daily with the same database settings.
The job covers report records, audit events, account links and expired
organisation applications.

External requests and messaging require explicit opt-in by both organisations.
An organisation administrator sets their policy in the external access panel.

## Security logging

Apply `012_security_audit.sql` to existing shared databases before upgrading the
backend. The development schema upgrader applies the additional columns at startup.
Organisation reviewers see their tenant's audit records in the app. Denied
requests are recorded in a separate transaction after the action rolls back.

Collect the backend's structured `security_audit` log records in a restricted
log store. They include requests without a verified organisation, audit-log
reads, retention runs and failures to persist audit records. Monitor
`audit_write_failed` and failed retention runs. The file-access events record
server authorisation. The proxy's access log provides HTTP transfer status.

## Business applications and privileged recovery

Only trusted platform operators with access to the backend container can
review applications and authorize privileged account recovery. Keep identity
and business records in your approved case system. Use opaque case references
in the app's audit records.

List applications with verified mailboxes:

```sh
docker compose exec backend python -m app.account_operations list-applications
```

Match the submitted name, address and registration number against the official
registry for the stated jurisdiction, such as [Companies House](https://company-information.service.gov.uk/).
Verify that the business is active and independently establish that the applicant
represents it. For example, contact an authorised representative using contact
details you already trust or obtained independently from the applicant. Record
the registry record and affiliation review references before approving:

```sh
docker compose exec backend python -m app.account_operations approve-application 42 \
  --registry-reference REGISTRY-RECORD-42 --authority-reference REVIEW-42
```

Approval sends a 24-hour setup link to the verified work email. Repeat the
approval command for an approved, unexpired application if its link expired
or the relay failed. Use `reject-application 42` for an application you cannot
approve. The app only creates the workspace after the approved applicant
sets their password, and requires MFA before opening it.

For a privileged user who has lost access to their account,
verify their identity and authority using established records and a trusted
out-of-band contact. Obtain an independent approval recorded in a second case
reference. Then send the recovery link to the existing work address:

```sh
docker compose exec backend python -m app.account_operations recover-privileged owner@example.org \
  --identity-reference CASE-101 --reviewer-reference APPROVAL-102
```

This path never changes the destination address. Completing the link revokes
sessions and requires fresh authenticator enrolment.

Do not connect Microsoft Entra ID or Microsoft Graph until a separately approved
test tenant, identity mapping and permission scope have been defined. The
[project plan](../project-development-plan.md) records this integration as
deferred.
