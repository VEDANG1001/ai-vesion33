import { Injectable, signal } from '@angular/core';

interface QueuedChunk {
  base64: string;
  mimeType: string;
  turnId?: number;
}

@Injectable({ providedIn: 'root' })
export class AudioPlayerService {
  private audioContext: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private activeSource: AudioBufferSourceNode | null = null;
  private queue: QueuedChunk[] = [];
  private isPlayingInternal = false;
  private levelTimer: number | null = null;
  private currentTurnId: number | null = null;

  readonly speaking = signal(false);
  readonly muted = signal(false);
  readonly outputLevel = signal(0);

  private ensureContext(): AudioContext {
    if (!this.audioContext) {
      this.audioContext = new AudioContext();
      this.analyser = this.audioContext.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.connect(this.audioContext.destination);
    }
    if (this.audioContext.state === 'suspended') {
      this.audioContext.resume().catch(() => {});
    }
    return this.audioContext;
  }

  enqueue(base64: string, mimeType: string, turnId?: number): void {
    if (this.muted() || !base64) {
      return;
    }
    if (turnId !== undefined) {
      this.currentTurnId = turnId;
    }
    this.queue.push({ base64, mimeType, turnId });
    if (!this.isPlayingInternal) {
      this.playNext();
    }
  }

  stopAll(): void {
    this.queue = [];
    this.isPlayingInternal = false;
    this.speaking.set(false);
    this.outputLevel.set(0);
    if (this.levelTimer !== null) {
      cancelAnimationFrame(this.levelTimer);
      this.levelTimer = null;
    }
    if (this.activeSource) {
      try {
        this.activeSource.onended = null;
        this.activeSource.stop();
        this.activeSource.disconnect();
      } catch {
        // Already stopped
      }
      this.activeSource = null;
    }
  }

  toggleMute(): boolean {
    const next = !this.muted();
    this.muted.set(next);
    if (next) {
      this.stopAll();
    }
    return next;
  }

  getWaveformData(target: Uint8Array): void {
    if (!this.analyser || !this.speaking()) {
      target.fill(128);
      return;
    }
    this.analyser.getByteTimeDomainData(target);
  }

  private async playNext(): Promise<void> {
    const next = this.queue.shift();
    if (!next) {
      this.isPlayingInternal = false;
      this.speaking.set(false);
      this.outputLevel.set(0);
      if (this.levelTimer !== null) {
        cancelAnimationFrame(this.levelTimer);
        this.levelTimer = null;
      }
      return;
    }

    if (next.turnId !== undefined && this.currentTurnId !== null && next.turnId < this.currentTurnId) {
      this.playNext();
      return;
    }

    this.isPlayingInternal = true;
    this.speaking.set(true);

    try {
      const ctx = this.ensureContext();
      const arrayBuffer = this.base64ToArrayBuffer(next.base64);
      const audioBuffer = await ctx.decodeAudioData(arrayBuffer);

      if (!this.isPlayingInternal) {
        return; // Interrupted during decode
      }

      const source = ctx.createBufferSource();
      source.buffer = audioBuffer;
      if (this.analyser) {
        source.connect(this.analyser);
      } else {
        source.connect(ctx.destination);
      }

      this.activeSource = source;
      this.startLevelMonitor();

      source.onended = () => {
        this.activeSource = null;
        this.playNext();
      };
      source.start(0);
    } catch (err) {
      console.warn('[MoodAI Player] Failed to decode/play audio chunk:', err);
      this.playNext();
    }
  }

  private startLevelMonitor(): void {
    if (this.levelTimer !== null) {
      cancelAnimationFrame(this.levelTimer);
    }
    const buf = new Uint8Array(64);
    const tick = () => {
      if (!this.speaking() || !this.analyser) {
        this.outputLevel.set(0);
        return;
      }
      this.analyser.getByteTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) {
        const v = (buf[i] - 128) / 128;
        sum += v * v;
      }
      this.outputLevel.set(Math.min(1, Math.sqrt(sum / buf.length) * 4.5));
      this.levelTimer = requestAnimationFrame(tick);
    };
    this.levelTimer = requestAnimationFrame(tick);
  }

  private base64ToArrayBuffer(base64: string): ArrayBuffer {
    const binary = atob(base64);
    const len = binary.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    return bytes.buffer;
  }
}
