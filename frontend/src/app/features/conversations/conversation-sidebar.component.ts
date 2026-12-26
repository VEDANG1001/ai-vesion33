import { Component, input, output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { getEmotionTheme } from '../../core/config/emotion-theme.config';
import { ConversationSummary } from '../../core/models/conversation.model';

@Component({
  selector: 'app-conversation-sidebar',
  standalone: true,
  imports: [CommonModule],
  template: `
    <aside class="sidebar glass-panel" [class.open]="open()">
      <div class="sidebar-header">
        <div class="brand">
          <span class="brand-orb"></span>
          <span class="brand-name">MoodAI</span>
        </div>
        <button class="icon-btn mobile-close" type="button" (click)="close.emit()" title="Close sidebar">
          ✕
        </button>
      </div>

      <button class="new-chat-btn" type="button" (click)="newConversation.emit()">
        <span class="plus">+</span>
        <span>New conversation</span>
      </button>

      <div class="section-label">Conversations</div>

      <div class="conversation-list">
        @if (conversations().length === 0) {
          <div class="empty-list">No conversations yet. Start speaking or click New conversation.</div>
        } @else {
          @for (conv of conversations(); track conv.id) {
            <div
              class="conv-item"
              [class.active]="conv.id === activeId()"
              (click)="selectConversation.emit(conv.id)"
              role="button"
              tabindex="0"
              (keydown.enter)="selectConversation.emit(conv.id)"
            >
              <span
                class="conv-mood-dot"
                [style.background]="emotionColor(conv.last_emotion)"
                [title]="'Last mood: ' + (conv.last_emotion || 'neutral')"
              ></span>
              <div class="conv-meta">
                <span class="conv-title">{{ conv.title }}</span>
                <span class="conv-sub">{{ conv.message_count }} msgs</span>
              </div>
              <button
                class="delete-btn"
                type="button"
                title="Delete conversation"
                (click)="onDelete($event, conv.id)"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/>
                </svg>
              </button>
            </div>
          }
        }
      </div>

      <div class="sidebar-footer">
        <button class="footer-btn" type="button" (click)="openSettings.emit()">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
          </svg>
          <span>Settings & Memory</span>
        </button>
      </div>
    </aside>
  `,
  styles: [`
    .sidebar {
      width: 276px;
      height: 100%;
      display: flex;
      flex-direction: column;
      padding: 18px 14px;
      border-top: none;
      border-bottom: none;
      border-left: none;
      z-index: 30;
    }

    .sidebar-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 4px 16px;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .brand-orb {
      width: 14px;
      height: 14px;
      border-radius: 50%;
      background: linear-gradient(135deg, var(--emotion-primary), var(--emotion-secondary));
      box-shadow: 0 0 14px var(--emotion-glow);
    }

    .brand-name {
      font-family: var(--font-display);
      font-size: 1.15rem;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .mobile-close {
      display: none;
      background: transparent;
      border: none;
      color: var(--text-secondary);
      font-size: 1rem;
      padding: 4px 8px;
    }

    .new-chat-btn {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      width: 100%;
      padding: 11px 14px;
      border-radius: var(--radius-sm);
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid var(--border-strong);
      color: var(--text-primary);
      font-size: 0.88rem;
      font-weight: 500;
      transition: background 0.2s ease, transform 0.15s ease;
    }

    .new-chat-btn:hover {
      background: rgba(255, 255, 255, 0.13);
    }

    .plus {
      font-size: 1.1rem;
      line-height: 1;
    }

    .section-label {
      margin: 20px 6px 8px;
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--text-muted);
      font-weight: 600;
    }

    .conversation-list {
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding-right: 2px;
    }

    .empty-list {
      padding: 16px 8px;
      font-size: 0.8rem;
      color: var(--text-muted);
      line-height: 1.45;
    }

    .conv-item {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 10px;
      border-radius: 10px;
      border: 1px solid transparent;
      transition: background 0.18s ease, border-color 0.18s ease;
      cursor: pointer;
    }

    .conv-item:hover {
      background: var(--bg-surface-hover);
    }

    .conv-item.active {
      background: rgba(255, 255, 255, 0.08);
      border-color: var(--border-strong);
    }

    .conv-mood-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex-shrink: 0;
    }

    .conv-meta {
      display: flex;
      flex-direction: column;
      min-width: 0;
      flex: 1;
    }

    .conv-title {
      font-size: 0.84rem;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .conv-sub {
      font-size: 0.72rem;
      color: var(--text-muted);
    }

    .delete-btn {
      background: transparent;
      border: none;
      color: var(--text-muted);
      padding: 4px;
      border-radius: 6px;
      opacity: 0;
      transition: opacity 0.15s ease, color 0.15s ease, background 0.15s ease;
    }

    .conv-item:hover .delete-btn,
    .conv-item.active .delete-btn {
      opacity: 1;
    }

    .delete-btn:hover {
      color: var(--danger);
      background: rgba(248, 113, 113, 0.12);
    }

    .sidebar-footer {
      padding-top: 12px;
      border-top: 1px solid var(--border-subtle);
    }

    .footer-btn {
      width: 100%;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      border-radius: var(--radius-sm);
      background: transparent;
      border: 1px solid transparent;
      color: var(--text-secondary);
      font-size: 0.85rem;
      transition: background 0.2s ease, color 0.2s ease;
    }

    .footer-btn:hover {
      background: var(--bg-surface-hover);
      color: var(--text-primary);
    }

    @media (max-width: 900px) {
      .sidebar {
        position: fixed;
        top: 0;
        left: 0;
        transform: translateX(-100%);
        transition: transform 0.25s ease;
        background: rgba(9, 13, 24, 0.96);
      }

      .sidebar.open {
        transform: translateX(0);
      }

      .mobile-close {
        display: block;
      }
    }
  `],
})
export class ConversationSidebarComponent {
  readonly conversations = input<ConversationSummary[]>([]);
  readonly activeId = input<string | null>(null);
  readonly open = input<boolean>(false);

  readonly newConversation = output<void>();
  readonly selectConversation = output<string>();
  readonly deleteConversation = output<string>();
  readonly openSettings = output<void>();
  readonly close = output<void>();

  emotionColor(emotion: string | null | undefined): string {
    return getEmotionTheme(emotion).primary;
  }

  onDelete(event: Event, id: string): void {
    event.stopPropagation();
    this.deleteConversation.emit(id);
  }
}
