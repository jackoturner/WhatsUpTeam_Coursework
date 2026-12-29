import { authStorage } from './auth';
import type { WsClientEvent, WsServerEvent } from '../types/contract';

type EventHandler = (event: WsServerEvent) => void;

export class ChatWebSocketClient {
  private socket: WebSocket | null = null;
  private listeners = new Set<EventHandler>();

  connect(): void {
    const token = authStorage.getToken();
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const baseUrl = import.meta.env.VITE_WS_URL || `${protocol}//${window.location.host}/ws`;
    const url = token ? `${baseUrl}?token=${encodeURIComponent(token)}` : baseUrl;

    this.socket = new WebSocket(url);

    this.socket.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(msg.data) as WsServerEvent;
        this.listeners.forEach((listener) => listener(parsed));
      } catch (err) {
        console.error('Invalid WebSocket payload received:', err);
      }
    };

    this.socket.onclose = () => {
      this.socket = null;
    };
  }

  send(event: WsClientEvent): void {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify(event));
    }
  }

  subscribe(handler: EventHandler): () => void {
    this.listeners.add(handler);
    return () => this.listeners.delete(handler);
  }

  disconnect(): void {
    this.socket?.close();
    this.socket = null;
  }
}

export const wsClient = new ChatWebSocketClient();