type ViewerMessage =
  | { type: 'workspace-ready' }
  | { type: 'open-confidential-preview'; path: string };

export function protectedViewerHost() {
  const { chrome } = window as Window & { chrome?: { webview?: { postMessage(message: ViewerMessage): void } } };
  return chrome?.webview;
}

export function protectedPreviewLink(path: string): string | null {
  if (!/^\/api\/conversations\/[1-9]\d{0,9}\/attachments\/[1-9]\d{0,9}\/preview$/.test(path)) return null;
  return `whatsupteam-preview://open${path}?origin=${encodeURIComponent(window.location.origin)}`;
}
