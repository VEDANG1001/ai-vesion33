import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  ViewChild,
  inject,
  input,
} from '@angular/core';
import { getEmotionTheme } from '../../../core/config/emotion-theme.config';
import { VoiceUIState } from '../../../core/models/voice-state.model';
import { AudioCaptureService } from '../../services/audio-capture.service';
import { AudioPlayerService } from '../../services/audio-player.service';

@Component({
  selector: 'app-audio-waveform',
  standalone: true,
  template: `<canvas #canvas class="waveform-canvas" width="520" height="56"></canvas>`,
  styles: [`
    :host {
      display: flex;
      justify-content: center;
      width: 100%;
    }
    .waveform-canvas {
      width: 100%;
      max-width: 460px;
      height: 52px;
      display: block;
    }
  `],
})
export class AudioWaveformComponent implements AfterViewInit, OnDestroy {
  @ViewChild('canvas', { static: true }) canvasRef!: ElementRef<HTMLCanvasElement>;

  readonly state = input<VoiceUIState>('idle');
  readonly emotion = input<string>('neutral');

  private readonly capture = inject(AudioCaptureService);
  private readonly player = inject(AudioPlayerService);
  private rafId: number | null = null;
  private readonly dataArray = new Uint8Array(128);
  private phase = 0;

  ngAfterViewInit(): void {
    this.draw();
  }

  ngOnDestroy(): void {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
    }
  }

  private draw(): void {
    const canvas = this.canvasRef.nativeElement;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const midY = height / 2;
    const theme = getEmotionTheme(this.emotion());
    const currentState = this.state();

    ctx.clearRect(0, 0, width, height);

    if (currentState === 'speaking') {
      this.player.getWaveformData(this.dataArray);
    } else if (currentState === 'listening') {
      this.capture.getWaveformData(this.dataArray);
    } else {
      this.dataArray.fill(128);
    }

    const grad = ctx.createLinearGradient(0, 0, width, 0);
    grad.addColorStop(0, 'rgba(255,255,255,0)');
    grad.addColorStop(0.25, theme.primary);
    grad.addColorStop(0.75, theme.secondary);
    grad.addColorStop(1, 'rgba(255,255,255,0)');

    const bars = 44;
    const gap = width / bars;
    this.phase += 0.06;

    for (let i = 0; i < bars; i++) {
      const sampleIndex = Math.floor((i / bars) * this.dataArray.length);
      const raw = Math.abs(this.dataArray[sampleIndex] - 128) / 128;

      let amp = 0;
      if (currentState === 'listening' || currentState === 'speaking') {
        amp = Math.max(0.08, raw * 2.2);
      } else if (currentState === 'thinking' || currentState === 'processing' || currentState === 'detecting_emotion') {
        amp = 0.14 + 0.18 * Math.abs(Math.sin(this.phase + i * 0.35));
      } else {
        amp = 0.05 + 0.04 * Math.abs(Math.sin(this.phase * 0.5 + i * 0.28));
      }

      const envelope = Math.sin((i / (bars - 1)) * Math.PI);
      const barH = Math.max(4, amp * envelope * (height - 8));
      const x = i * gap + gap * 0.25;
      const y = midY - barH / 2;

      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.roundRect(x, y, Math.max(3, gap * 0.48), barH, 4);
      ctx.fill();
    }

    this.rafId = requestAnimationFrame(() => this.draw());
  }
}
