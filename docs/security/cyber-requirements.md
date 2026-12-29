# WhatsUp — Cyber Requirements (single source for coding and testing)

- **Version:** 1.2 · **Date:** 03/12/2026 · **Proposed by:** Ambroise (cyber referent), drafted with Claude Code
- **Status:** **Draft for team review.** It becomes the team's reference once the group agrees in the pull request.
- **Applies to:** the whole WhatsUp stack — React front (`src/frontend`), FastAPI back (`src/backend`), MySQL (`infrastructure/`), Docker Compose, the nginx edge of the cyber profile.
- **Statuses:** whether each requirement is met is tracked in the team's private assessment notes until marking is over (coursework brief: no public disclosure of weaknesses). This file lists the requirements only.

## 1. How to read this document

Every requirement carries **framework tags**, so you always know which framework asks for it:

| Tag | Framework (source document) | What the tag value means |
|---|---|---|
| `[CE:…]` | NCSC **Cyber Essentials** — *Requirements for IT Infrastructure v3.3*, April 2026 (`cyber-essentials-requirements-for-it-infrastructure-v3-3.pdf`) | Technical control: `FW` Firewalls · `SC` Secure Configuration · `SUM` Security Update Management · `UAC` User Access Control · `MP` Malware Protection |
| `[CAF:…]` | NCSC **Cyber Assessment Framework 4.0**, 2025 (`NCSC-Cyber-Assessment-Framework-4.0.pdf`) | Contributing outcome, e.g. `B2.a` Identity verification, authentication and authorisation |
| `[WSTG:…]` | **OWASP Testing Guide v4** (`OWASP_Testing_Guide_v4.pdf`) | The test that verifies the requirement, e.g. `OTG-AUTHN-003` *Testing for weak lock out mechanism* |
| `[ASVS:…]` | OWASP **Application Security Verification Standard 4.0.3** | Chapter / section, e.g. `V2.1` Password security |
| `[T10:…]` | OWASP **Top 10:2021** | Risk category, e.g. `A01` Broken Access Control |
| `[STRIDE:…]` | Microsoft STRIDE (tutor's method, threat model A1) | `S` Spoofing · `T` Tampering · `R` Repudiation · `I` Information disclosure · `D` Denial of service · `E` Elevation of privilege |

**Level:** `MUST` (blocking) or `SHOULD` (expected; a deviation is written down with its reason).

**Verified by** — where the requirement is enforced or checked:

| Code | Meaning | Where |
|---|---|---|
| `HOOK` | Blocked at the moment an agent writes the code | `.claude/hooks/cyber_guard.py` (rules `CR-…`, §4) |
| `REQ` | Checked by the **requirement tests** (code, configuration, build) | not in this repository yet (a later pull request) |
| `ACC` | Checked by an **acceptance test** of a backlog issue or story | `test/acceptance/` |
| `UNIT` | Checked by the **backend unit tests** that came with the as-built application. Run from `src/backend` with `python -m pytest`; not part of `run-tests.sh` yet | `src/backend/tests/` |
| `MNK` | Robustness checked by the **monkey tests** (random use) | `test/monkey_tests/` |
| `ETH` | To verify by a **human-led ethical-hacking check**, from the Kali container (rules of engagement in `test/README.md`) | `test/ethic_cyber_tests/` |
| `MAN` | Manual review (human code review) | pull request |


### Assessed build (proposed, waiting for the group)

The security assessment is run on this build:

- **Compose files:** `compose.yaml` + `compose.cyber.yaml` (TLS edge, nftables firewall, Fail2ban, ClamAV).
- **Demo data:** the `dev-seed` job of the `devtools` profile is run **once**; `phpmyadmin` is not started.
- **Version:** one pinned commit of the group repository, taken after the cyber pull request. The commit ID and the exact start command go in the Scoping Document.
- **Not the assessed build:** `npm run dev` (development only: plain HTTP, no security headers). `compose.yaml` alone stays as the "before" baseline for the firewall scenario of the ethical-hacking plan.

### Severity scale (one scale for every finding)

- **Software weaknesses** (code, configuration, containers): CVSS 3.1 base score [6] — 9.0–10.0 critical · 7.0–8.9 high · 4.0–6.9 medium · 0.1–3.9 low.
- **Non-software issues** (process, documents, tests, repository hygiene, disclosure): critical / high / medium / low, without a score.
- **DREAD** is used only to rank threats inside the threat model (`docs/security/threat-model.md`). It never rates a finding.

### Scope note — Cyber Essentials and a web application

Cyber Essentials v3.3 certifies an organisation's **IT infrastructure** (devices, servers, cloud
services). It states that *"bespoke and custom components of web applications are out of scope"*
and points to the Software Security Code of Practice for them (§D vii). We use CE in two ways:

1. **Our own deployment** (containers, ports, updates, admin accounts) applies the five CE controls.
2. **Product requirements**: WhatsUp is a cloud service for its customers, and CE v3.3 says that
   *"authentication to cloud services must always use MFA"* (§E4). A customer can only stay CE
   certified if WhatsUp offers MFA, account approval/removal, brute-force protection and the CE
   password rules. Those become requirements here (`SR-AUTH-01/04/06`, `SR-AC-06`).

## 2. Requirements

### SR-AUTH — Authentication

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-AUTH-01 | MUST | Password policy: **minimum 12 characters**; at least 64 accepted and up to 128 (longer → refused, to bound hashing cost — accepted deviation from CE's "no maximum"); paste allowed; **no** composition rules; **no** forced expiry | [CE:UAC] [ASVS:V2.1] [WSTG:OTG-AUTHN-007] [T10:A07] [STRIDE:S] | REQ (`test_sr_auth_01_minimum_password_length_is_12`) · UNIT (`tests/test_auth.py`) · ETH |
| SR-AUTH-02 | MUST | Passwords stored only as salted adaptive hashes (Argon2id, scrypt or bcrypt); never plaintext, reversible or fast hashes (MD5/SHA-1/SHA-256) | [ASVS:V2.4] [CAF:B3.c] [T10:A02] [STRIDE:I] | HOOK (CR-12) · REQ · UNIT (`tests/test_auth.py`) · MAN |
| SR-AUTH-03 | MUST | One generic message for wrong user **and** wrong password; no enumeration by message, status code or timing | [ASVS:V2.2] [WSTG:OTG-IDENT-004] [T10:A07] [STRIDE:I] | UNIT (`tests/test_auth.py`) · ETH |
| SR-AUTH-04 | MUST | Brute-force protection: **at most 10 attempts in 5 minutes** per account (CE), then throttling or temporary lock; WhatsUp: 5 failures → 30 s lock | [CE:UAC] [CE:SC] [ASVS:V2.2] [WSTG:OTG-AUTHN-003] [T10:A07] [STRIDE:S] | UNIT (`tests/test_auth.py`) · ETH |
| SR-AUTH-05 | MUST | Logout invalidates the session **server-side**, not only the cookie | [ASVS:V3.3] [WSTG:OTG-SESS-006] [T10:A07] [STRIDE:S] | UNIT (`tests/test_auth.py`) · ETH |
| SR-AUTH-06 | MUST | **MFA** (TOTP or passkey/FIDO2) available to every user and **mandatory for `org_admin`** accounts | [CE:UAC] [CAF:B2.a] [CAF:B2.c] [ASVS:V2.8] [T10:A07] [STRIDE:S] | ETH |
| SR-AUTH-07 | MUST | No default or guessable credentials outside local development: `.env.example` values are for local use only; demo accounts exist only in the mock build | [CE:SC] [CE:FW] [WSTG:OTG-AUTHN-002] [T10:A07] | HOOK (CR-07) · REQ |
| SR-AUTH-08 | MUST | Repeated failed logins from one source address (**10 in 5 minutes**) **ban that address at the edge firewall for 10 minutes** (Fail2ban), on top of the application's per-address throttle (5 per minute → 429); other addresses keep working; every ban is logged | [CE:UAC] [CE:FW] [ASVS:V2.2] [WSTG:OTG-AUTHN-003] [T10:A07] [STRIDE:S] | REQ · ACC (`test_cy03_ac3_banned_address_cannot_connect`) · ETH |

### SR-SESS — Session management

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-SESS-01 | MUST | Session token: ≥128 bits from a CSPRNG, server-generated, never in a URL | [ASVS:V3.2] [WSTG:OTG-SESS-001] [T10:A07] [STRIDE:S] | UNIT (`tests/test_auth.py`) · ETH |
| SR-SESS-02 | MUST | Cookie flags: `HttpOnly`, `Secure` (on TLS), `SameSite=Strict`, `Path=/` | [ASVS:V3.4] [WSTG:OTG-SESS-002] [T10:A07] [STRIDE:S] | UNIT (`tests/test_auth.py`) · ETH |
| SR-SESS-03 | MUST | New token at login (no fixation); destroyed at logout; registration never signs in by itself | [ASVS:V3.2] [WSTG:OTG-SESS-003] [T10:A07] [STRIDE:S] | UNIT (`tests/test_auth.py`) · ETH |
| SR-SESS-04 | MUST | Expiry: idle ≤ 1 h, absolute ≤ 24 h; expired session handled without broken screens | [ASVS:V3.3] [WSTG:OTG-SESS-007] [CAF:B2.a] [T10:A07] | UNIT (`tests/test_auth.py`) · ETH |
| SR-SESS-05 | MUST | State-changing requests carry the CSRF token (`X-CSRF-Token` double submit) **and** the cookie is `SameSite=Strict` | [ASVS:V4.2] [WSTG:OTG-SESS-005] [T10:A01] [STRIDE:T] | HOOK (CR-19) · UNIT (`tests/test_auth.py`, `tests/test_messaging.py`) · ETH |

### SR-AC — Access control and accounts

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-AC-01 | MUST | `/api/*` deny-by-default: only `/api/health`, `/api/auth/login`, `/api/auth/register` are public | [ASVS:V4.1] [CE:SC] [WSTG:OTG-AUTHZ-002] [T10:A01] [STRIDE:E] | ACC (`test_live_auth_endpoints_are_available_and_require_authentication`) · UNIT (`tests/test_auth.py`, `tests/test_messaging.py`) · ETH |
| SR-AC-02 | MUST | Object checks: messages only for **participants**; members changed only by a **manager of that group**; profiles expose public fields only | [ASVS:V4.2] [CAF:B2.a] [WSTG:OTG-AUTHZ-002] [T10:A01] [STRIDE:E/I] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-AC-03 | MUST | No IDOR: guessing an ID grants nothing; another organisation's objects answer exactly like missing ones (404) | [ASVS:V4.2] [WSTG:OTG-AUTHZ-004] [T10:A01] [STRIDE:I] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-AC-04 | MUST | Every authorisation decision is server-side; hidden buttons and route guards are UX only | [ASVS:V4.1] [CAF:B2.c] [WSTG:OTG-AUTHZ-003] [T10:A01] [STRIDE:E] | UNIT (`tests/test_messaging.py`) · ETH · MAN |
| SR-AC-05 | MUST | No admin, debug or documentation interface reachable in the deployment under test (FastAPI `/api/docs`, `/api/openapi.json` off in `runtime`) | [CE:FW] [CE:SC] [ASVS:V14.3] [WSTG:OTG-CONFIG-005] [T10:A05] [STRIDE:I] | REQ (`test_sr_ac_05_framework_docs_are_disabled`, xfail until fixed) · ACC (`test_cy01_ac5_framework_docs_are_not_reachable_through_the_edge`) · ETH |
| SR-AC-06 | MUST | Account lifecycle: new accounts need **approval** (org admin or invitation); admins can **disable** an account, which revokes its sessions; privileges removed when no longer needed | [CE:UAC] [CAF:B2.a] [CAF:B2.c] [ASVS:V4.1] [WSTG:OTG-IDENT-003] [T10:A01] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-AC-07 | SHOULD | Administration done with a dedicated `org_admin` account, not a daily chat account | [CE:UAC] [CAF:B2.c] [WSTG:OTG-IDENT-001] | MAN |

### SR-VAL — Input validation and output encoding

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-VAL-01 | MUST | Server-side validation of every input (type, length, format): body 1–1000, group name `^[a-z0-9-]{2,32}$`, username `^[a-z0-9_.-]{3,32}$`, display name 1–64, reason 1–500 | [ASVS:V5.1] [WSTG:OTG-INPVAL-001] [WSTG:OTG-BUSLOGIC-001] [T10:A03] [STRIDE:T] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-VAL-02 | MUST | Output contextually encoded: user content rendered as text only, never as HTML | [ASVS:V5.3] [WSTG:OTG-INPVAL-002] [WSTG:OTG-CLIENT-003] [T10:A03] [STRIDE:T] | HOOK (CR-01) · REQ · ETH |
| SR-VAL-03 | MUST | Database access only through the ORM / bound parameters; never string-built SQL | [ASVS:V5.3] [WSTG:OTG-INPVAL-005] [T10:A03] [STRIDE:T] | HOOK (CR-06) · REQ · ETH |
| SR-VAL-04 | MUST | Payloads bound to allowlisted fields (no mass assignment of `role`, `organisation_id`, `is_manager`) | [ASVS:V5.1] [WSTG:OTG-BUSLOGIC-002] [T10:A04] [STRIDE:E] | ETH · MAN |
| SR-VAL-05 | MUST | No dynamic code or command execution from data: no `eval`, `exec`, `pickle`, unsafe YAML, `shell=True` | [ASVS:V5.2] [WSTG:OTG-INPVAL-012] [WSTG:OTG-INPVAL-013] [T10:A03] [T10:A08] [STRIDE:E] | HOOK (CR-02, CR-13, CR-14) · REQ |

### SR-FILE — Attachments and avatars

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-FILE-01 | MUST | Allowlist by extension **and** sniffed content: attachments PDF/PNG/JPEG/text ≤ 5 MB; avatars PNG/JPEG ≤ 1 MB | [ASVS:V12.1] [WSTG:OTG-BUSLOGIC-008] [T10:A04] [STRIDE:T] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-FILE-02 | MUST | Stored under a server-generated name outside the web root; served only through an authorised route with `Content-Disposition: attachment` | [ASVS:V12.4] [ASVS:V12.5] [WSTG:OTG-AUTHZ-001] [T10:A01] [STRIDE:I] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-FILE-03 | MUST | Active content (HTML, SVG, scripts) refused | [ASVS:V12.1] [WSTG:OTG-BUSLOGIC-009] [T10:A03] [STRIDE:T] | UNIT (`tests/test_messaging.py`) · ETH |
| SR-FILE-04 | MUST | The user's file name never builds a filesystem path (no `../`) | [ASVS:V12.3] [WSTG:OTG-AUTHZ-001] [T10:A01] [STRIDE:T] | ETH · MAN |
| SR-FILE-05 | SHOULD | Uploaded files (attachments **and** avatars) scanned by **ClamAV** before they are stored: infected → refused (422) and audited; scanner unreachable → upload refused (503, fail closed) | [CE:MP] [CAF:B4.a] [WSTG:OTG-BUSLOGIC-009] [T10:A08] | REQ · ACC (`test_cy02_ac1_eicar_attachment_is_refused`) · UNIT (`tests/test_malware_scan.py`) · MNK · ETH · MAN |

### SR-COMM — Communications

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-COMM-01 | MUST | All client traffic over TLS at nginx (self-signed accepted for the coursework, fingerprint documented) | [CAF:B3.b] [ASVS:V9.1] [WSTG:OTG-CRYPST-003] [WSTG:OTG-AUTHN-001] [T10:A02] [STRIDE:I] | REQ · ACC (`test_cy01_ac4_http_redirects_and_https_uses_modern_tls_with_hsts`) · ETH |
| SR-COMM-02 | MUST | TLS ≥ 1.2, intermediate cipher profile, weak protocols off | [CAF:B3.b] [ASVS:V9.1] [WSTG:OTG-CRYPST-001] [T10:A02] | REQ · ETH (`check-edge.sh`) |
| SR-COMM-03 | MUST | HTTP → HTTPS redirect, HSTS, no mixed content; never disable certificate checks in code | [CAF:B3.b] [ASVS:V9.1] [WSTG:OTG-CONFIG-007] [T10:A02] | HOOK (CR-10) · REQ · ACC (`test_cy01_ac4_http_redirects_and_https_uses_modern_tls_with_hsts`) · ETH |

### SR-ERR — Errors

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-ERR-01 | MUST | Users see generic, safe messages; no stack trace, SQL error or path in responses or screens | [ASVS:V7.4] [WSTG:OTG-ERR-001] [WSTG:OTG-ERR-002] [T10:A05] [STRIDE:I] | REQ (`test_sr_err_01_unknown_api_route_gives_a_short_safe_error`) · MNK · ETH |
| SR-ERR-02 | MUST | Debug off in the `runtime` target; no `--reload`, no debug flags | [CE:SC] [ASVS:V14.3] [WSTG:OTG-CONFIG-002] [T10:A05] | HOOK (CR-08) · REQ |

### SR-LOG — Logging and audit

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-LOG-01 | MUST | Security events logged with time, actor, source IP, action and organisation: register, login success/failure/lock, logout, role change, member add/remove, upload, report | [CAF:C1.a] [ASVS:V7.1] [T10:A09] [STRIDE:R] | UNIT (`tests/test_messaging.py`) · ACC (`test_cy02_ac3_detection_is_audited_for_the_org_admin`) · ETH |
| SR-LOG-02 | MUST | Logs never contain passwords, tokens, cookies or message bodies | [CAF:C1.b] [ASVS:V7.1] [T10:A09] [STRIDE:I] | HOOK (CR-11) · REQ · UNIT (`tests/test_messaging.py`) · ETH |
| SR-LOG-03 | MUST | Logs retrievable for the assessment window (`docker compose logs`, audit table) | [CAF:C1.a] [ASVS:V7.2] [T10:A09] | ETH · MAN |
| SR-LOG-04 | MUST | Audit view restricted to `org_admin` of the same organisation; audit records append-only | [CAF:C1.b] [ASVS:V7.3] [T10:A09] [STRIDE:R/T] | UNIT (`tests/test_messaging.py`) · ETH |

### SR-CONF — Configuration, edge and containers

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-CONF-01 | MUST | Security headers on every response: CSP `default-src 'self'` without `unsafe-inline`/`unsafe-eval`, `frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` | [CE:SC] [CAF:B4.b] [ASVS:V14.4] [WSTG:OTG-CLIENT-009] [T10:A05] | HOOK (CR-18) · REQ · ETH |
| SR-CONF-02 | MUST | No version banners (`server_tokens off`, no framework version headers) | [CE:SC] [ASVS:V14.3] [WSTG:OTG-INFO-002] [WSTG:OTG-INFO-008] [T10:A05] | HOOK (CR-18) · REQ |
| SR-CONF-03 | MUST | No secret in the repository: `.env` ignored, credentials only through environment, compose refuses to start without them | [CE:SC] [CAF:B4.b] [ASVS:V14.1] [WSTG:OTG-CONFIG-004] [T10:A05] | HOOK (CR-07) · REQ |
| SR-CONF-04 | MUST | Containers run as non-root; base images pinned by version tag (never `latest`); no `privileged`, no host network | [CE:SC] [CAF:B4.b] [ASVS:V14.1] [T10:A05] | HOOK (CR-16) · REQ |
| SR-CONF-05 | MUST | Only the nginx edge is published, and only on `127.0.0.1`; database on an `internal` network; nothing listens that is not needed | [CE:FW] [CAF:B4.a] [ASVS:V14.1] [WSTG:OTG-CONFIG-001] [T10:A05] [STRIDE:I] | HOOK (CR-16) · REQ |
| SR-CONF-06 | MUST | No unnecessary software or services in runtime images (no dev server, no test tools, no shell scripts that are not used) | [CE:SC] [CAF:B4.b] [WSTG:OTG-CONFIG-002] | REQ · MAN |
| SR-CONF-07 | MUST | **Linux firewall (nftables) on the edge**: inbound default-deny; only TCP **80** (redirect) and **443** (TLS) accepted; every other port dropped, including listeners that exist inside the edge | [CE:FW] [CAF:B4.a] [ASVS:V14.1] [WSTG:OTG-CONFIG-001] [T10:A05] [STRIDE:I] | REQ · ACC (`test_cy01_ac2_firewall_drops_everything_but_80_and_443`) · ETH |

### SR-DEP — Dependencies and updates

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-DEP-01 | MUST | Dependencies pinned to exact versions (`==`, no `^`/`~`/`*`); lock files committed; a new dependency needs a written reason | [CE:SUM] [CAF:A4.a] [ASVS:V14.2] [T10:A06] [T10:A08] | HOOK (CR-20) · REQ |
| SR-DEP-02 | MUST | Vulnerability scan (`npm audit`, `pip-audit`) run and kept as evidence | [CE:SUM] [CAF:B4.d] [ASVS:V14.2] [T10:A06] | ETH |
| SR-DEP-03 | MUST | Fixes for vulnerabilities with CVSS v3 ≥ 7 (or rated critical/high) applied **within 14 days** of release; only supported, non-EOL runtimes (Python 3.13, Node 22 LTS, MySQL 8.4 LTS, nginx stable) | [CE:SUM] [CAF:B4.d] [CAF:A4.b] [T10:A06] | REQ (runtime list) · MAN |

### SR-FE — Front-end

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-FE-01 | MUST | No token or credential in web storage or JavaScript-readable cookies (only the CSRF token cookie) | [ASVS:V3.5] [WSTG:OTG-CLIENT-012] [T10:A07] [STRIDE:I] | HOOK (CR-03) · REQ |
| SR-FE-02 | MUST | Runs under the strict CSP: no inline script/style, no `eval`, no third-party script or CDN | [ASVS:V14.4] [WSTG:OTG-CLIENT-002] [CAF:B4.a] [T10:A05] | HOOK (CR-02, CR-04, CR-05) · REQ (`test_sr_fe_02_index_has_no_inline_script_or_style`) |
| SR-FE-03 | MUST | User content as text only; links and images from the API kept only if same-origin relative paths | [ASVS:V5.3] [WSTG:OTG-CLIENT-001] [WSTG:OTG-CLIENT-004] [T10:A03] | HOOK (CR-01) · REQ · ETH |
| SR-FE-04 | MUST | Client checks (guards, hidden links, upload pre-checks) are usability only and documented as such | [ASVS:V4.1] [WSTG:OTG-AUTHZ-002] [T10:A01] | MAN |
| SR-FE-05 | MUST | Same-origin requests only, CSRF header on state changes, timeouts, safe error messages | [ASVS:V13.1] [WSTG:OTG-SESS-005] [WSTG:OTG-CLIENT-007] [T10:A01] | HOOK (CR-19) · REQ |
| SR-FE-06 | MUST | The mock build (fictional demo accounts) is never the system under test; a live bundle contains no mock code | [CE:SC] [CAF:A4.b] [T10:A05] | REQ (`test_sr_fe_06_live_bundle_contains_no_mock_code`) |
| SR-FE-07 | MUST | The UI survives random use: no uncaught error, no blank screen, whatever the input | [ASVS:V7.4] [WSTG:OTG-ERR-001] [CAF:A4.b] | MNK (`test_monkey_live_ui_never_breaks`) |

### SR-WS — WebSockets

| ID | Level | Requirement | Framework tags | Verified by |
|---|---|---|---|---|
| SR-WS-01 | MUST | Handshake requires a valid session cookie; otherwise close 4401 | [ASVS:V3.5] [WSTG:OTG-CLIENT-010] [T10:A07] [STRIDE:S] | MAN (once built) |
| SR-WS-02 | MUST | Handshake checks `Origin` against the app's own origin (no cross-site WebSocket hijacking) | [ASVS:V13.1] [WSTG:OTG-CLIENT-010] [T10:A01] [STRIDE:S] | MAN (once built) |
| SR-WS-03 | MUST | Events only to participants, re-checked at send time; frames parsed like API responses | [ASVS:V4.2] [WSTG:OTG-CLIENT-010] [T10:A01] [STRIDE:I] | MAN (once built) |
| SR-WS-04 | MUST | Expiry/logout closes the socket; live messages follow REST validation | [ASVS:V3.3] [WSTG:OTG-SESS-007] [T10:A07] | MAN (once built) |

### Decisions waiting for the group (D7)

In these rows the as-built code deliberately differs from the requirement. Nothing changes in the code or in the SR
text until the group agrees. These are **proposals**, not decisions. Two further points were shared privately with the back-end owner.

| # | Requirement | The SR says | As built | Proposed decision |
|---|---|---|---|---|
| 1 | SR-AUTH-02 | Argon2id, scrypt or bcrypt | PBKDF2-SHA256, 600 000 iterations | **Accept:** rewrite the SR to allow PBKDF2 at 600 000 iterations or more (ASVS V2.4 accepts PBKDF2) |
| 2 | SR-SESS-02, SR-SESS-05 | `SameSite=Strict` | `SameSite=Lax` + double-submit CSRF token on every state-changing route | **Accept as a deviation** (the group threat model already accepts Lax) |
| 3 | SR-SESS-04 | Idle ≤ 1 h, absolute ≤ 24 h | Fixed 8-hour expiry, no idle timeout | **Group choice:** add a 30–60 minute idle timeout, or accept as a deviation |
| 4 | SR-AUTH-04 | Per-account limit | 5 attempts per minute per source address | **Group choice:** add a per-account limit, or accept (the cyber profile adds an address ban, SR-AUTH-08) |
| 5 | SR-FILE-01, SR-FILE-02 | 5 MB / 1 MB, PDF/PNG/JPEG/text, download only | 10 MiB / 2 MiB, WebP too, inline preview | **Accept:** update the numbers in the SR. Decide on inline preview together with the framing headers of SR-CONF-01 |
| 6 | SR-AUTH-07 | Demo accounts only in the mock build | Seeded demo accounts in the local database, an `org_admin` included | **Accept as a deviation, local only:** there is no registration and no first-admin procedure, so the assessed build needs the seed. Record it as a threat |
| 7 | SR-VAL-01 | Body 1–1000, names as listed in the SR | Body 1–500, names 1–100 | **Accept:** update the numbers in the SR |

## 3. Organisational outcomes

Organisational outcomes (threat model, secure development lifecycle, asset list, backups, handling of
findings) are tracked in the team's method documents, not in this repository.

## 4. Coding rules (enforced by the hooks)

These are the concrete do-nots for anyone writing code here. The `PreToolUse` hook
(`.claude/hooks/cyber_guard.py`) **blocks** an agent's write when the new code breaks one of
them, and the `Stop` hook re-checks every changed file before the agent finishes (one rule set:
`.claude/hooks/cyber_rules.py`). Rule IDs below **must match** that file. The hooks are optional:
they only run for people who use Claude Code here, and they never replace the human review of a
pull request.

Scope: `src/`, `infrastructure/`, `scripts/`, `compose*.yaml`, `test/compose.test.yaml`,
Dockerfiles, `nginx.conf`, `package.json`, `requirements*.txt`. Not scanned: `test/` Python
code, documentation, `.claude/`.

| Rule | Do not | Why (requirement) | Framework tags |
|---|---|---|---|
| CR-01 | Write HTML from data: `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | SR-VAL-02, SR-FE-03 | [ASVS:V5.3] [WSTG:OTG-CLIENT-001] [T10:A03] |
| CR-02 | Execute strings as code: `eval(`, `new Function(`, `setTimeout("…")` (JS); `eval(`/`exec(` (Python) | SR-FE-02, SR-VAL-05 | [ASVS:V5.2] [WSTG:OTG-CLIENT-002] [T10:A03] |
| CR-03 | Use `localStorage`, `sessionStorage` or `indexedDB` in the live front (tokens never in web storage) | SR-FE-01 | [WSTG:OTG-CLIENT-012] [T10:A07] |
| CR-04 | Inline styles or scripts: `style={…}` in TSX, `style="…"`, `<style>` or `<script>` without `src` in HTML | SR-FE-02 | [ASVS:V14.4] [T10:A05] |
| CR-05 | Load code from another origin: `<script src="http…">`, `import … from "http…"` | SR-FE-02 | [CAF:A4.a] [T10:A08] |
| CR-06 | Build SQL with strings: `execute(f"…")`, `text(f"…")`, `"SELECT …" + x`, `% ` or `.format(` in a SQL string | SR-VAL-03 | [ASVS:V5.3] [WSTG:OTG-INPVAL-005] [T10:A03] |
| CR-07 | Hard-code secrets: `password/secret/token/api_key = "…"` literals, private keys | SR-CONF-03, SR-AUTH-07 | [CE:SC] [WSTG:OTG-CONFIG-004] [T10:A05] |
| CR-08 | Turn debug on: `debug=True`, `reload=True` in app code | SR-ERR-02 | [CE:SC] [WSTG:OTG-CONFIG-002] [T10:A05] |
| CR-09 | Open CORS: `allow_origins=["*"]`, `Access-Control-Allow-Origin: *` | SR-AC-01, SR-FE-05 | [WSTG:OTG-CLIENT-007] [T10:A05] |
| CR-10 | Disable TLS checks: `verify=False`, `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED` | SR-COMM-03 | [CAF:B3.b] [T10:A02] |
| CR-11 | Log secrets or content: `console.log`/`print`/`logger.*` with password, token, secret, cookie or message body | SR-LOG-02 | [CAF:C1.b] [ASVS:V7.1] [T10:A09] |
| CR-12 | Use fast or broken hashes: `hashlib.md5`, `hashlib.sha1`, `createHash('md5'/'sha1')` | SR-AUTH-02 | [ASVS:V2.4] [T10:A02] |
| CR-13 | Run shell commands from code: `shell=True`, `os.system(`, `os.popen(`, `child_process.exec(` | SR-VAL-05 | [WSTG:OTG-INPVAL-013] [T10:A03] |
| CR-14 | Deserialise untrusted data unsafely: `pickle.load(s)`, `yaml.load(` without `SafeLoader`, `marshal.loads` | SR-VAL-05 | [T10:A08] |
| CR-15 | Fetch arbitrary URLs from the server with user input (`requests.get(url)` where `url` comes from a request) without an allowlist | SR-AC-01 | [T10:A10] |
| CR-16 | Weaken containers: `privileged: true`, `network_mode: host`, ports published without `127.0.0.1`, `USER root`, image `:latest` | SR-CONF-04, SR-CONF-05 | [CE:FW] [CE:SC] [CAF:B4.a] [T10:A05] |
| CR-17 | Expose framework docs in production code paths: `docs_url="/…"` added outside a guarded setting | SR-AC-05 | [CE:FW] [WSTG:OTG-CONFIG-005] [T10:A05] |
| CR-18 | Weaken the edge: `unsafe-inline`, `unsafe-eval`, `server_tokens on` in nginx or CSP | SR-CONF-01, SR-CONF-02 | [CE:SC] [ASVS:V14.4] [T10:A05] |
| CR-19 | Call absolute URLs from the front: `fetch("http…")`, `new WebSocket("ws…")` with a host, `credentials: 'include'` | SR-FE-05, SR-SESS-05 | [WSTG:OTG-CLIENT-007] [T10:A01] |
| CR-20 | Use loose dependency versions: `^`, `~`, `*`, `latest` in `package.json`; `>=`, `~=` or no `==` in `requirements*.txt` | SR-DEP-01 | [CE:SUM] [CAF:A4.a] [T10:A06] |

**Exceptions:** a justified exception is written on the same line as
`cyber-allow: CR-nn <reason>`. The hook accepts it, and the reviewer checks every exception in
the pull request. An exception without a reason is refused.

## 5. Test layers and what they prove

| Layer | Folder | Question it answers | Runs against |
|---|---|---|---|
| Smoke | `test/smoke/` | Is the stack up and wired? | live stack (cyber smoke: cyber profile) |
| Acceptance | `test/acceptance/` | Does each backlog issue or story behave as agreed (one test per checkbox)? | live stack |
| **Backend unit** (`UNIT`) | `src/backend/tests/` | Does each API rule hold (sign-in, sessions, access, files, audit, malware scan)? | the backend code, from `src/backend` with `python -m pytest` (not in `run-tests.sh` yet) |
| **Monkey** | `test/monkey_tests/` | Does the app survive random use without errors? (SR-FE-07) | cyber profile (random uploads and requests) |
| **Cyber** (marker `cyber`) | the folders above | Do the firewall, Fail2ban and ClamAV work as specified? | cyber profile (`bash test/run-tests.sh cyber`) |
| **Ethic cyber** | `test/ethic_cyber_tests/` (Kali container) | Do the `SR-…` requirements hold against a human-led, authorised attack plan? `check-edge.sh` automates the read-only outside view (port scan and TLS check) | cyber profile, from the `outside` network (`bash test/run-tests.sh ethic`) |


## 6. References (IEEE)

[1] National Cyber Security Centre, *Cyber Essentials: Requirements for IT Infrastructure v3.3*, NCSC, Apr. 2026.
[2] National Cyber Security Centre, *Cyber Assessment Framework 4.0*, NCSC, 2025. [Online]. Available: https://www.ncsc.gov.uk/collection/cyber-assessment-framework
[3] OWASP Foundation, *OWASP Testing Guide v4*, 2014.
[4] OWASP Foundation, *OWASP Application Security Verification Standard 4.0.3*, 2021. [Online]. Available: https://owasp.org/www-project-application-security-verification-standard/
[5] OWASP Foundation, *OWASP Top 10:2021*, 2021. [Online]. Available: https://owasp.org/Top10/
[6] FIRST, *Common Vulnerability Scoring System v3.1*, 2019. [Online]. Available: https://www.first.org/cvss/v3.1/specification-document

## 7. Change log

| Version | Date | Change |
|---|---|---|
| 1.2 | 03/12/2026 | Proposed to the group repository with the cyber profile (requirements only; statuses kept private until marking) |
