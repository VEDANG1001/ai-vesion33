import { Component, computed, input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { getEmotionTheme } from '../../../core/config/emotion-theme.config';
import { VoiceUIState } from '../../../core/models/voice-state.model';

@Component({
  selector: 'app-ai-orb',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div
      class="orb-stage"
      [attr.data-state]="state()"
      [style.--orb-primary]="theme().primary"
      [style.--orb-secondary]="theme().secondary"
      [style.--orb-glow]="theme().glow"
      [style.--orb-scale]="scaleFactor()"
    >
      <div class="orb-halo halo-outer"></div>
      <div class="orb-halo halo-inner"></div>
      <div class="orb-ring"></div>

      <div class="orb-core">
        <div class="orb-liquid liquid-a"></div>
        <div class="orb-liquid liquid-b"></div>
        <div class="orb-shine"></div>
        <div class="orb-center-icon" aria-hidden="true">
          @switch (state()) {
            @case ('thinking') {
              <div class="spinner-dots"><span></span><span></span><span></span></div>
            }
            @case ('processing') {
              <div class="spinner-dots"><span></span><span></span><span></span></div>
            }
            @case ('detecting_emotion') {
              <div class="spinner-dots"><span></span><span></span><span></span></div>
            }
            @default {
              <div class="pulse-dot"></div>
            }
          }
        </div>
      </div>
    </div>
  `,
  styles: [`
    :host {
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .orb-stage {
      position: relative;
      width: 240px;
      height: 240px;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: transform 0.25s ease;
    }

    .orb-halo {
      position: absolute;
      border-radius: 50%;
      pointer-events: none;
      transition: all 0.55s ease;
    }

    .halo-outer {
      width: 236px;
      height: 236px;
      background: radial-gradient(circle, var(--orb-glow) 0%, transparent 70%);
      opacity: 0.45;
      transform: scale(calc(0.95 + (var(--orb-scale, 1) - 1) * 0.8));
      animation: breathe 4.8s ease-in-out infinite;
    }

    .halo-inner {
      width: 196px;
      height: 196px;
      background: radial-gradient(circle, var(--orb-glow) 0%, transparent 66%);
      opacity: 0.65;
      transform: scale(var(--orb-scale, 1));
      transition: transform 0.08s linear;
    }

    .orb-ring {
      position: absolute;
      width: 186px;
      height: 186px;
      border-radius: 50%;
      border: 1.5px solid rgba(255, 255, 255, 0.14);
      box-shadow: 0 0 28px var(--orb-glow);
      transition: border-color 0.4s ease, box-shadow 0.4s ease;
    }

    .orb-core {
      position: relative;
      width: 158px;
      height: 158px;
      border-radius: 50%;
      overflow: hidden;
      background: radial-gradient(circle at 30% 25%, #1c2440, #0a0f1f 75%);
      box-shadow:
        inset 0 0 34px rgba(255, 255, 255, 0.2),
        0 0 56px var(--orb-glow);
      transform: scale(var(--orb-scale, 1));
      transition: transform 0.09s linear, box-shadow 0.45s ease;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .orb-liquid {
      position: absolute;
      inset: -25%;
      border-radius: 44%;
      filter: blur(18px);
      opacity: 0.82;
      transition: background 0.6s ease;
    }

    .liquid-a {
      background: radial-gradient(circle at 35% 35%, var(--orb-primary), transparent 65%);
      animation: swirlA 8s linear infinite;
    }

    .liquid-b {
      background: radial-gradient(circle at 65% 70%, var(--orb-secondary), transparent 62%);
      animation: swirlB 11s linear infinite reverse;
    }

    .orb-shine {
      position: absolute;
      top: 12px;
      left: 24px;
      width: 68px;
      height: 36px;
      border-radius: 50%;
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.34), transparent);
      transform: rotate(-22deg);
      pointer-events: none;
    }

    .orb-center-icon {
      position: relative;
      z-index: 2;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .pulse-dot {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.88);
      box-shadow: 0 0 18px rgba(255, 255, 255, 0.9);
      transition: transform 0.2s ease, opacity 0.2s ease;
    }

    .spinner-dots {
      display: flex;
      gap: 7px;
    }

    .spinner-dots span {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #fff;
      opacity: 0.9;
      animation: bounceDot 1.1s infinite ease-in-out;
    }

    .spinner-dots span:nth-child(2) { animation-delay: 0.16s; }
    .spinner-dots span:nth-child(3) { animation-delay: 0.32s; }

    /* State-specific motion */
    .orb-stage[data-state='listening'] .orb-ring {
      border-color: var(--orb-primary);
      animation: rippleRing 1.9s ease-out infinite;
    }

    .orb-stage[data-state='thinking'] .liquid-a,
    .orb-stage[data-state='processing'] .liquid-a,
    .orb-stage[data-state='detecting_emotion'] .liquid-a {
      animation-duration: 2.6s;
    }

    .orb-stage[data-state='speaking'] .orb-core {
      box-shadow:
        inset 0 0 42px rgba(255, 255, 255, 0.3),
        0 0 78px var(--orb-glow);
    }

    .orb-stage[data-state='interrupted'] .orb-ring {
      border-color: #fbbf24;
    }

    .orb-stage[data-state='error'] .orb-ring {
      border-color: #f87171;
    }

    @keyframes breathe {
      0%, 100% { transform: scale(0.95); opacity: 0.42; }
      50% { transform: scale(1.06); opacity: 0.62; }
    }

    @keyframes swirlA {
      from { transform: rotate(0deg) translate(6%, 4%); }
      to { transform: rotate(360deg) translate(6%, 4%); }
    }

    @keyframes swirlB {
      from { transform: rotate(0deg) translate(-6%, -4%); }
      to { transform: rotate(360deg) translate(-6%, -4%); }
    }

    @keyframes rippleRing {
      0% { transform: scale(0.98); opacity: 0.9; }
      100% { transform: scale(1.22); opacity: 0; }
    }

    @keyframes bounceDot {
      0%, 80%, 100% { transform: scale(0.6); opacity: 0.45; }
      40% { transform: scale(1.15); opacity: 1; }
    }

    @media (max-width: 640px) {
      .orb-stage { width: 190px; height: 190px; }
      .halo-outer { width: 186px; height: 186px; }
      .halo-inner { width: 158px; height: 158px; }
      .orb-ring { width: 148px; height: 148px; }
      .orb-core { width: 128px; height: 128px; }
    }
  `],
})
export class AiOrbComponent {
  readonly state = input<VoiceUIState>('idle');
  readonly emotion = input<string>('neutral');
  readonly level = input<number>(0);

  readonly theme = computed(() => getEmotionTheme(this.emotion()));
  readonly scaleFactor = computed(() => {
    const active = this.state() === 'listening' || this.state() === 'speaking';
    return active ? (1 + Math.min(0.22, this.level() * 0.24)).toFixed(3) : '1';
  });
}
