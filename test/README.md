# WhatsUpTeam — smoke and acceptance tests

Browser smoke and acceptance tests run **inside Docker**. Backend API tests use pytest and
an isolated SQLite database; they do not need MySQL or demo users.

- **smoke/**: stack wiring (nginx, SPA, `/api` proxy, FastAPI, MySQL, headers, browser boot)
- **acceptance/**: the login UI and live authentication API contract
- **src/backend/tests/**: password verification, login/logout, session expiry, CSRF, rate limits,
  unauthenticated access, and the malware scanner client
- **cyber** (pytest marker): the cyber profile — TLS edge, firewall, Fail2ban, ClamAV. These tests
  only run with `bash test/run-tests.sh cyber`; the normal run skips them.
- **ethic_cyber_tests/**: a Kali container that looks at the edge from outside (optional helper)

The browser suite uses the live front end at http://127.0.0.1:3000 and the live backend
through its `/api` proxy. There is no mock build or bundled demo account.

These are **functional** tests. Security assessment stays a human-executed activity.

Test names follow the backlog: `test_fe02_…` = issue FE-02; `test_cy02_ac1_…` = cyber profile
criterion CY-02, 1st checkbox (CY-01 firewall, CY-02 antivirus, CY-03 Fail2ban).

## Run the tests

From Git Bash or WSL, at the repository root:

```bash
bash test/run-tests.sh
```

Or only one suite: `bash test/run-tests.sh smoke` or `bash test/run-tests.sh acceptance`.

From PowerShell, at the repository root (copy `.env.example` to `.env` first if needed):

```powershell
docker compose -f compose.yaml -f test/compose.test.yaml --profile test up --build --detach --wait frontend
docker compose -f compose.yaml -f test/compose.test.yaml --profile test run --rm --build tests python -m pytest -m "not cyber"
```

The first run takes several minutes, because it downloads the Playwright image (about 2 GB).
The JUnit report is written to `test/reports/junit.xml`.

If port 3000 is already taken, set `FRONTEND_PORT` before running. The tests themselves
use the internal Docker network, so they do not depend on the published port.

Run backend API tests from `src/backend`:

```powershell
python -m pytest
```

Without Python on the PC: `docker build --target test -t whatsup-backend-test src/backend`, then
`docker run --rm whatsup-backend-test`.

The browser suite deliberately does not include test credentials. Backend tests create
isolated test users in SQLite; no demo users or test-user SQL are added to MySQL.

## The cyber profile: firewall, Fail2ban, ClamAV

`compose.cyber.yaml` is an overlay on `compose.yaml`. It adds:

- **edge**: nginx (unprivileged) serving the front end over TLS 1.2/1.3. It is the only service
  published on the host, on ports 80 (redirect) and 443.
- **guard**: an nftables firewall (default deny, only 80/443 in) and Fail2ban, inside the edge's
  network namespace. Ten refused logins from one address in 5 minutes give a 10-minute ban.
- **edge-init**: a one-shot container that creates a local coursework CA and the edge certificate.
- **clamav**: the scanner. When the cyber profile runs, every attachment and avatar is scanned
  before it is stored. An infected file is refused (422) and audited; if the scanner is down,
  uploads are refused (503, fail closed). Without the cyber profile, scanning is off.

Run its tests:

```bash
bash test/run-tests.sh cyber
```

What it does, in order:

1. Starts the cyber profile (the first start downloads the ClamAV database: allow several minutes).
2. Loads the development seed accounts (`bob`, `bobadmin`, `sample_*`, from
   `infrastructure/database/dev/seed.sql` — local data only, never in a deployment).
3. Runs `test/cyber-probe.sh`, which writes host-side evidence to `test/reports/cyber/`
   (live firewall rules, Fail2ban jail, a ban and unban of a test address).
4. Runs the tests marked `cyber`.

Open the app at **https://127.0.0.1** (not `localhost`, so the HSTS header does not affect other
local projects). The browser warns about the certificate: it comes from the local coursework CA.
Its fingerprint is printed by `docker compose -f compose.yaml -f compose.cyber.yaml logs edge-init`.

> **If you type 10 wrong passwords in your browser, Fail2ban bans you for 10 minutes.** That is the
> feature working. To lift the ban at once:
> `docker compose -f compose.yaml -f compose.cyber.yaml exec guard fail2ban-client unban --all`

Windows notes: in Git Bash the script sets `MSYS_NO_PATHCONV=1` itself; with the Windows `curl`,
add `--ssl-no-revoke` when you call the edge with the local CA.

## The Kali container: the edge seen from outside

```bash
bash test/run-tests.sh ethic
```

It starts the cyber profile, then runs `test/ethic_cyber_tests/check-edge.sh` in Kali. Kali is only on
the `outside` network, so the edge is the one service it can reach. You should see ports 80 and 443
open and every other port filtered, TLS 1.2 and 1.3 only, the HTTP→HTTPS redirect and the security
headers. The output goes to `test/reports/ethic/<date-time>/`.

For human-led checks, open a Kali shell on the same network:

```bash
docker compose -f compose.yaml -f compose.cyber.yaml -f test/compose.test.yaml -f test/compose.cyber.test.yaml --profile kali run --rm kali
```

### Rules of engagement

- The only authorised target is your own local stack (`edge`), started from this repository.
  Never point the tools at another host, a university system or the internet.
- Humans run the security checks and capture the assessment evidence. An AI assistant may help
  write the helpers, but its runs are development checks, not evidence.
- Keep findings out of public places (issues, PRs, commit messages) until marking is over: share
  them in the team's private space.

## Stop everything

```bash
npm run stop
```

Without Node on the PC, use: `docker compose -f compose.yaml -f test/compose.test.yaml --profile test down`.
For the cyber profile:
`docker compose -f compose.yaml -f compose.cyber.yaml -f test/compose.test.yaml -f test/compose.cyber.test.yaml down`.
Database data is kept in the `mysql_data` volume.

## Which test checks what

| Test file | Checks | Backlog / SR |
|---|---|---|
| `smoke/test_smoke_stack.py` | healthz, index, SPA deep link, JS bundle, `/api/health`, unauthenticated auth response, baseline headers, browser boot | BE-01 · FE |
| `acceptance/test_fe02_login.py` | live login form, generic invalid-credential feedback, expired-session notice | FE-02 |
| `acceptance/test_acceptance_live.py` | live auth endpoint availability and unauthenticated rejection | BE auth |
| `smoke/test_smoke_cyber.py` | HTTP→HTTPS, app over TLS, `/api/health` through the edge, clamd answers, services healthy | CY · SR-COMM-01, SR-FILE-05 |
| `acceptance/test_cy01_firewall.py` | only 80/443 published, nftables default deny, internal port dropped, TLS + HSTS, API docs blocked at the edge | CY-01 · SR-CONF-07, SR-COMM-01…03, SR-AC-05 |
| `acceptance/test_cy02_antivirus.py` | EICAR test file refused, clean file accepted, detection audited | CY-02 · SR-FILE-05, SR-LOG-01 |
| `acceptance/test_cy03_fail2ban.py` | jail limits, filter, banned address blocked, other address fine, unban | CY-03 · SR-AUTH-08 |
| `monkey_tests/test_monkey_cyber.py` | seeded random uploads never break the scanner; random requests never break the edge or open the firewall | CY · SR-FILE-05, SR-CONF-07 |
| `../src/backend/tests/test_malware_scan.py` | scanner client: clean, infected (audited), avatar, unreachable → 503, required but unset → 503, off when not configured | CY-02 · SR-FILE-05 |
| `ethic_cyber_tests/check-edge.sh` (Kali) | outside view: open ports, TLS protocols, redirect, headers, certificate | CY · SR-CONF-07, SR-COMM-01 |

SR ids refer to [docs/security/cyber-requirements.md](../docs/security/cyber-requirements.md).

Run outside Docker (advanced): `pip install -r test/requirements.txt`, then
`playwright install chromium`, then `cd test && pytest`. The default target is 127.0.0.1:3000.
