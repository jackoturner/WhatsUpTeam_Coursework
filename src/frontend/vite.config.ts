import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'API_');

  return {
    plugins: [react()],
    server: {
      headers: {
        'X-Content-Type-Options': 'nosniff',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'X-Frame-Options': 'DENY',
        'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
        // Vite and React Refresh inject inline scripts and styles in development only.
        // The production policy in nginx.conf does not allow them.
        'Content-Security-Policy':
          "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
      },
      watch: {
        usePolling: true,
        interval: 500,
      },
      proxy: {
        '/api': {
          target: env.API_PROXY_TARGET ?? 'http://127.0.0.1:3000',
          ws: true,
          configure(proxy) {
            proxy.on('proxyReq', (outgoing, incoming) => {
              outgoing.setHeader('X-Real-IP', incoming.socket.remoteAddress ?? 'unknown');
            });
            proxy.on('proxyReqWs', (outgoing, incoming) => {
              outgoing.setHeader('X-Real-IP', incoming.socket.remoteAddress ?? 'unknown');
            });
          },
        },
      },
    },
  };
});
