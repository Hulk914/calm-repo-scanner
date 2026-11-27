import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';
import { Scan } from '../../shared/models/scan';

@Injectable({ providedIn: 'root' })
export class ScanSocketService {
  readonly status = signal('CONNECTING');
  readonly updates = new Subject<Scan>();
  readonly connected = new Subject<void>();
  private socket: WebSocket | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private attempts = 0;
  private generation = 0;
  private stopped = false;
  constructor() { inject(DestroyRef).onDestroy(() => { this.stopped = true; clearTimeout(this.timer); this.socket?.close(); }); }
  connect(): void {
    const generation = ++this.generation;
    clearTimeout(this.timer); this.socket?.close(); this.status.set('CONNECTING');
    const socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/v1/scans/events`);
    this.socket = socket;
    socket.onmessage = event => {
      if (generation !== this.generation) return;
      try {
        const message = JSON.parse(event.data) as {type: string; scan?: Scan};
        if (message.type === 'connected') { this.attempts = 0; this.status.set('CONNECTED'); this.connected.next(); }
        if (message.type === 'scan' && message.scan && typeof message.scan.id === 'string' && Number.isInteger(message.scan.revision)) this.updates.next(message.scan);
      } catch { /* REST reconciliation repairs malformed or missed notifications. */ }
    };
    socket.onerror = () => socket.close();
    socket.onclose = () => {
      if (this.stopped || generation !== this.generation) return;
      this.status.set('POLLING');
      if (this.attempts < 8) this.timer = setTimeout(() => this.connect(), Math.min(30000, 1000 * 2 ** this.attempts++));
    };
  }
  reconnect(): void { this.attempts = 0; this.connect(); }
}
