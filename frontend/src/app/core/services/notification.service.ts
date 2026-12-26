import { Injectable, signal } from '@angular/core';

export interface ToastNotification {
  id: number;
  message: string;
  type: 'info' | 'warning' | 'error' | 'success';
}

@Injectable({ providedIn: 'root' })
export class NotificationService {
  private counter = 0;
  readonly toasts = signal<ToastNotification[]>([]);

  show(message: string, type: ToastNotification['type'] = 'info', durationMs = 4500): void {
    const id = ++this.counter;
    this.toasts.update((list) => [...list.slice(-3), { id, message, type }]);
    if (durationMs > 0) {
      setTimeout(() => this.dismiss(id), durationMs);
    }
  }

  dismiss(id: number): void {
    this.toasts.update((list) => list.filter((t) => t.id !== id));
  }
}
