# Development and testing

## Start the development stack

Start Docker Desktop, then run this command from the repository root:

```sh
npm run dev
```

The command creates `.env` from `.env.example` when needed, builds the development
images, and starts the frontend, API, MySQL, phpMyAdmin and sample-data seeder.
Open the app at [http://localhost:3000](http://localhost:3000) and phpMyAdmin at
[http://localhost:8081](http://localhost:8081). Sign in to phpMyAdmin with
`MYSQL_USER` and `MYSQL_PASSWORD` from `.env`.

The terminal shows service logs. Press **Ctrl+C** to stop the attached stack, or
run `npm run stop` from another terminal.

## Hot reload and rebuilds

The development Compose override enables:

- React Fast Refresh for frontend source changes.
- Automatic Uvicorn restart for backend application changes.
- Development-schema upgrades before the backend accepts requests.
- Automatic seeding of missing sample records.

Source is mounted read-only in the containers. After changing package
dependencies, Python requirements, Docker configuration or `.env`, restart
`npm run dev` so affected images and services are rebuilt.

To run the stack detached and wait for it to be ready:

```sh
docker compose --profile devtools up --build --detach --wait
```

Use `npm run logs` to follow logs. Stopping services preserves database and
attachment data in Docker volumes.

To build the static runtime images without development source mounts:

```sh
docker compose -f compose.yaml up --build --detach --wait
```

Outside development, session cookies are `Secure` by default and the API
documentation is off. If your browser does not keep `Secure` cookies on
`http://localhost`, use the HTTPS stack below.

To run the static images over HTTPS at
[https://localhost:3443](https://localhost:3443):

```sh
docker compose -f compose.yaml -f compose.tls.yaml up --build --detach --wait
```

The first run creates a self-signed certificate, so the browser shows a warning.
Set `FRONTEND_TLS_PORT` to use another port. The interactive API documentation at
[http://localhost:3000/api/docs](http://localhost:3000/api/docs) is available
with `npm run dev` only.

## Chat WebSocket

After signing in, open DevTools, filter the Network panel to **WS**, and reload.
The internal chat connection at `/api/ws/chat` should show a
`101 Switching Protocols` response. Vite forwards it through the `/api`
proxy. Vite's own hot-reload connection uses `/?token=…`.

Internal sends use HTTP, and connected clients receive a `message.created`
WebSocket event that refreshes the chat. If the socket disconnects, the
frontend retries the connection and checks for messages over HTTP while the
tab is visible. External chats check for messages over HTTP. Unread badges
track new messages from the first inbox load of each signed-in page session.

## Confidential preview companion on Windows

With the .NET 8 SDK and Microsoft Edge WebView2 Runtime installed, register the
viewer once for your Windows account. Run this from the repository root.

```powershell
dotnet run --project tools/confidential-preview -- --register
```

Open the web app and choose **Protected preview** on a confidential attachment.
Allow the browser to open the Windows viewer when prompted. Sign in separately
in the companion if prompted. The requested attachment opens in a dedicated
window after sign-in. You can also start the companion directly with
`dotnet run --project tools/confidential-preview`.

For a different app address, register that address. Local HTTP and configured
HTTPS origins are supported.

```powershell
dotnet run --project tools/confidential-preview -- --register http://localhost:3001
```

Check the dedicated window with Windows Snipping Tool and an attempt to copy
preview text. Windows applies capture exclusion to the window and the viewer
restricts ordinary copy, print, save and download controls. The handoff URL
contains only the app origin and attachment identifiers. The companion uses
its own private sign-in session.

FastAPI still authorises preview requests by conversation membership.
Mandatory capture controls for all clients require restricting backend
preview access to managed devices or sessions at the deployment boundary.
Use `--check-protection` to query the Windows flag or `--unregister` to remove
the current user's viewer registration.

## Upload limits

The production Nginx proxy caps request bodies at 10 MiB, matching the
FastAPI attachment limit. FastAPI also applies a 2 MiB limit to profile photos.
The frontend checks both file sizes before sending and shows the same message
for HTTP 413 responses from the proxy or API.

## Checks and tests

Build the frontend and run its TypeScript checks:

```sh
npm --prefix src/frontend run build
```

Run backend tests from `src/backend`:

```sh
python -m pytest
```

Browser smoke and acceptance tests, including their PowerShell commands, are
documented in [test/README.md](../../test/README.md). Security-specific expected
results and manual verification steps are in the
[security verification plan](../security-verification.md).
