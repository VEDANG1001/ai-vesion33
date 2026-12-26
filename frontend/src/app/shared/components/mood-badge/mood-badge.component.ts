import { Component, computed, input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { getEmotionTheme } from '../../../core/config/emotion-theme.config';
import { EmotionResult } from '../../../core/models/emotion.model';

@Component({
  selector: 'app-mood-badge',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div
      class="mood-badge"
      [style.--m-primary]="theme().primary"
      [style.--m-bg]="theme().badgeBg"
    >
      <div class="mood-top">
        <span class="mood-dot"></span>
        <span class="mood-label">
          {{ displayLabel() }}
        </span>
        @if (emotionResult()) {
          <span class="mood-confidence">{{ confidencePct() }}%</span>
        }
      </div>

      @if (emotionResult()) {
        <div class="confidence-track" [attr.title]="tooltip()">
          <div class="confidence-fill" [style.width.%]="confidencePct()"></div>
        </div>
      }

      @if (showDetails() && emotionResult()?.acoustic_features; as af) {
        <div class="acoustic-grid">
          <span>Pitch {{ af.pitch_mean_hz | number:'1.0-0' }} Hz</span>
          <span>Energy {{ (af.rms_energy * 100) | number:'1.1-1' }}</span>
          <span>Rate {{ af.speech_rate_proxy | number:'1.1-1' }}/s</span>
          <span>Intensity {{ (emotionResult()!.intensity * 100) | number:'1.0-0' }}%</span>
        </div>
      }
    </div>
  `,
  styles: [`
    .mood-badge {
      display: inline-flex;
      flex-direction: column;
      gap: 6px;
      padding: 8px 14px;
      border-radius: 14px;
      background: var(--m-bg);
      border: 1px solid rgba(255, 255, 255, 0.1);
      min-width: 164px;
      backdrop-filter: blur(12px);
      transition: all 0.35s ease;
    }

    .mood-top {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--text-primary);
    }

    .mood-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--m-primary);
      box-shadow: 0 0 10px var(--m-primary);
    }

    .mood-confidence {
      margin-left: auto;
      font-size: 0.75rem;
      color: var(--text-secondary);
      font-variant-numeric: tabular-nums;
    }

    .confidence-track {
      width: 100%;
      height: 4px;
      background: rgba(255, 255, 255, 0.1);
      border-radius: 999px;
      overflow: hidden;
    }

    .confidence-fill {
      height: 100%;
      background: var(--m-primary);
      border-radius: 999px;
      transition: width 0.35s ease;
    }

    .acoustic-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 2px 10px;
      font-size: 0.68rem;
      color: var(--text-secondary);
      margin-top: 2px;
      font-variant-numeric: tabular-nums;
    }
  `],
})
export class MoodBadgeComponent {
  readonly emotionResult = input<EmotionResult | null>(null);
  readonly showDetails = input<boolean>(false);

  readonly theme = computed(() => {
    const res = this.emotionResult();
    return getEmotionTheme(res ? res.effective_emotion : 'neutral');
  });

  readonly displayLabel = computed(() => {
    const res = this.emotionResult();
    if (!res) return 'Mood: Neutral';
    if (res.is_uncertain) return `Uncertain (${this.theme().label})`;
    return `Mood: ${this.theme().label}`;
  });

  readonly confidencePct = computed(() => {
    const res = this.emotionResult();
    return res ? Math.round(res.confidence * 100) : 0;
  });

  readonly tooltip = computed(() => {
    const res = this.emotionResult();
    if (!res) return '';
    return `${res.model_name} • ${res.source}${res.note ? ' — ' + res.note : ''}`;
  });
}
