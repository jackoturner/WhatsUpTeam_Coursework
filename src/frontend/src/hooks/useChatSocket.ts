import { useCallback, useEffect, useRef, useState } from 'react';
import { parseWsChatEvent } from '../services/parsers';
import type { ChatMessage } from '../types/api';

export type SocketStatus = 'connecting' | 'open' | 'closed';

interface UseChatSocketOptions {
  enabled: boolean;
  onMessage(message: ChatMessage): void;
  onError?(detail: string): void;
}

export function useChatSocket({ enabled, onMessage, onError }: UseChatSocketOptions) {
  const [status, setStatus] = useState<SocketStatus>('closed');
  const socketRef = useRef<WebSocket | null>(null);
  const onMessageRef = useRef(onMessage);
  const onErrorRef = useRef(onError);

  useEffect(() => {
    onMessageRef.current = onMessage;
    onErrorRef.current = onError;
  }, [onMessage, onError]);

  useEffect(() => {
    if (!enabled) {
      setStatus('closed');
      return;
    }

    let disposed = false;
    let reconnectTimer: number | null = null;
    let retryDelayMs = 1000;

    function connect() {
      if (disposed) return;
      setStatus('connecting');
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/chat`);
      socketRef.current = ws;

      ws.onopen = () => {
        if (disposed) {
          ws.close();
          return;
        }
        retryDelayMs = 1000;
        setStatus('open');
      };

      ws.onmessage = (event: MessageEvent) => {
        if (disposed || typeof event.data !== 'string') return;
        try {
          const parsed = parseWsChatEvent(JSON.parse(event.data) as unknown);
          if (parsed.type === 'message.created') {
            onMessageRef.current(parsed.message);
          } else if (parsed.type === 'error') {
            onErrorRef.current?.(parsed.detail);
          }
        } catch {
          // Ignore malformed frames so a bad payload cannot crash the UI.
        }
      };

      ws.onclose = () => {
        if (socketRef.current === ws) {
          socketRef.current = null;
        }
        if (disposed) return;
        setStatus('closed');
        const delay = retryDelayMs;
        retryDelayMs = Math.min(retryDelayMs * 2, 10_000);
        reconnectTimer = window.setTimeout(connect, delay);
      };
    }

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
      }
      if (socketRef.current !== null) {
        socketRef.current.close();
        socketRef.current = null;
      }
    };
  }, [enabled]);

  const sendMessage = useCallback((conversationId: number, body: string): boolean => {
    const ws = socketRef.current;
    if (ws === null || ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    ws.send(
      JSON.stringify({
        type: 'send_message',
        conversation_id: conversationId,
        body,
      }),
    );
    return true;
  }, []);

  return { status, sendMessage };
}
