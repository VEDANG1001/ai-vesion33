import { Component, computed, input } from '@angular/core';
import { VoiceUIState } from '../../../core/models/voice-state.model';

const STATE_LABELS: Record<VoiceUIState, string> = {
  idle: 'Ready',
  listening: 'Listening…',
  processing: 'Processing audio…',
  detecting_emotion: 'Detecting vocal mood…',
  thinking: 'Thinking…',
  speaking: 'Speaking',
  interrupted: 'Interrupted',
  error: 'Attention needed',
};

@Component({
  selector: 'app-status-pill',
  standalone: true,
  template: `
    <span class="status-pill" [attr.data-state]="state()">
      <span class="dot"></span>
      <span>{{ label() }}</span>
    </span>
  `,
  styles: [`
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 500;
      color: var(--text-secondary);
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-subtle);
      letter-spacing: 0.01em;
    }

    .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--text-muted);
    }

    .status-pill[data-state='listening'] .dot {
      background: #34d399;
      box-shadow: 0 0 8px #34d399;
    }

    .status-pill[data-state='speaking'] .dot {
      background: var(--emotion-primary);
      box-shadow: 0 0 8px var(--emotion-primary);
    }

    .status-pill[data-state='thinking'] .dot,
    .status-pill[data-state='processing'] .dot,
    .status-pill[data-state='detecting_emotion'] .dot {
      background: #38bdf8;
      box-shadow: 0 0 8px #38bdf8;
    }

    .status-pill[data-state='interrupted'] .dot {
      background: #fbbf24;
    }

    .status-pill[data-state='error'] {
      color: #fca5a5;
      border-color: rgba(248, 113, 113, 0.35);
    }

    .status-pill[data-state='error'] .dot {
      background: #f87171;
    }
  `],
})
export class StatusPillComponent {
  readonly state = input<VoiceUIState>('idle');
  readonly label = computed(() => STATE_LABELS[this.state()] ?? 'Ready');
}
