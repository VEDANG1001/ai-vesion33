import { Injectable, signal } from '@angular/core';
import { Subject } from 'rxjs';

export interface CapturedUtterance {
  wavBase64: string;
  wavBlob: Blob;
  durationMs: number;
}

@Injectable({ providedIn: 'root' })
export class AudioCaptureService {
  private readonly targetSampleRate = 16000;
  private mediaStream: MediaStream | null = null;
  private audioContext: AudioContext | null = null;
  private sourceNode: MediaStreamAudioSourceNode | null = null;
  private processorNode: ScriptProcessorNode | null = null;
  private analyserNode: AnalyserNode | null = null;

  private speechChunks: Float32Array[] = [];
  private isSpeaking = false;
  private lastSpeechAt = 0;
  private speechStartAt = 0;
  private vadThreshold = 0.022;
  private silenceTimeoutMs = 750;
  private readonly minSpeechMs = 280;

  readonly micActive = signal(false);
  readonly muted = signal(false);
  readonly level = signal(0);
  readonly userSpeaking = signal(false);

  readonly speechStart$ = new Subject<void>();
  readonly utteranceReady$ = new Subject<CapturedUtterance>();
  readonly error$ = new Subject<string>();

  configure(vadThreshold: number, silenceTimeoutMs: number): void {
    this.vadThreshold = vadThreshold;
    this.silenceTimeoutMs = silenceTimeoutMs;
  }

  async start(): Promise<boolean> {
    if (this.micActive()) {
      return true;
    }
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        this.error$.next('Microphone access requires a modern browser on localhost or HTTPS.');
        return false;
      }

      this.mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      this.audioContext = new AudioContext();
      if (this.audioContext.state === 'suspended') {
        await this.audioContext.resume();
      }

      this.sourceNode = this.audioContext.createMediaStreamSource(this.mediaStream);
      this.analyserNode = this.audioContext.createAnalyser();
      this.analyserNode.fftSize = 256;
      this.analyserNode.smoothingTimeConstant = 0.75;

      // ScriptProcessorNode provides broad compatibility with raw Float32 PCM frames
      this.processorNode = this.audioContext.createScriptProcessor(4096, 1, 1);
      this.processorNode.onaudioprocess = (event: AudioProcessingEvent) => {
        this.handleAudioFrame(event.inputBuffer.getChannelData(0), event.inputBuffer.sampleRate);
      };

      this.sourceNode.connect(this.analyserNode);
      this.analyserNode.connect(this.processorNode);
      this.processorNode.connect(this.audioContext.destination);

      this.micActive.set(true);
      this.muted.set(false);
      return true;
    } catch (err: any) {
      this.error$.next(err?.message || 'Unable to access microphone. Please check browser permissions.');
      return false;
    }
  }

  stop(): void {
    this.flushCurrentUtterance();
    if (this.processorNode) {
      this.processorNode.disconnect();
      this.processorNode.onaudioprocess = null;
      this.processorNode = null;
    }
    if (this.analyserNode) {
      this.analyserNode.disconnect();
      this.analyserNode = null;
    }
    if (this.sourceNode) {
      this.sourceNode.disconnect();
      this.sourceNode = null;
    }
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((track) => track.stop());
      this.mediaStream = null;
    }
    if (this.audioContext) {
      this.audioContext.close().catch(() => {});
      this.audioContext = null;
    }
    this.micActive.set(false);
    this.userSpeaking.set(false);
    this.level.set(0);
    this.resetSpeechBuffer();
  }

  toggleMute(): boolean {
    const next = !this.muted();
    this.muted.set(next);
    if (next) {
      this.flushCurrentUtterance();
      this.level.set(0);
      this.userSpeaking.set(false);
    }
    return next;
  }

  getWaveformData(target: Uint8Array): void {
    if (!this.analyserNode || this.muted() || !this.micActive()) {
      target.fill(128);
      return;
    }
    this.analyserNode.getByteTimeDomainData(target);
  }

  flushCurrentUtterance(): void {
    if (!this.isSpeaking || this.speechChunks.length === 0) {
      this.resetSpeechBuffer();
      return;
    }
    const durationMs = performance.now() - this.speechStartAt;
    if (durationMs >= this.minSpeechMs) {
      const merged = this.mergeAndDownsample(
        this.speechChunks,
        this.audioContext?.sampleRate || 48000,
        this.targetSampleRate
      );
      const wavBuffer = this.encodeWav(merged, this.targetSampleRate);
      const wavBlob = new Blob([wavBuffer], { type: 'audio/wav' });
      const wavBase64 = this.arrayBufferToBase64(wavBuffer);
      this.utteranceReady$.next({ wavBase64, wavBlob, durationMs });
    }
    this.resetSpeechBuffer();
  }

  private handleAudioFrame(input: Float32Array, _sampleRate: number): void {
    if (this.muted()) {
      this.level.set(0);
      return;
    }

    // Compute RMS volume for live waveform + client VAD
    let sumSq = 0;
    for (let i = 0; i < input.length; i++) {
      sumSq += input[i] * input[i];
    }
    const rms = Math.sqrt(sumSq / input.length);
    const normalizedLevel = Math.min(1, rms * 6.5);
    this.level.set(normalizedLevel);

    const now = performance.now();
    const speechDetected = rms >= this.vadThreshold;

    if (speechDetected) {
      if (!this.isSpeaking) {
        this.isSpeaking = true;
        this.speechStartAt = now;
        this.userSpeaking.set(true);
        this.speechStart$.next();
      }
      this.lastSpeechAt = now;
      this.speechChunks.push(new Float32Array(input));
    } else if (this.isSpeaking) {
      this.speechChunks.push(new Float32Array(input));
      if (now - this.lastSpeechAt >= this.silenceTimeoutMs) {
        this.flushCurrentUtterance();
      }
    }
  }

  private resetSpeechBuffer(): void {
    this.speechChunks = [];
    this.isSpeaking = false;
    this.userSpeaking.set(false);
    this.lastSpeechAt = 0;
    this.speechStartAt = 0;
  }

  private mergeAndDownsample(chunks: Float32Array[], origSr: number, targetSr: number): Float32Array {
    let totalLen = 0;
    for (const c of chunks) {
      totalLen += c.length;
    }
    const merged = new Float32Array(totalLen);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    if (origSr === targetSr) {
      return merged;
    }
    const ratio = origSr / targetSr;
    const outLen = Math.max(1, Math.round(merged.length / ratio));
    const output = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.min(merged.length, Math.floor((i + 1) * ratio));
      let sum = 0;
      let count = 0;
      for (let j = start; j < end; j++) {
        sum += merged[j];
        count++;
      }
      output[i] = count > 0 ? sum / count : merged[Math.min(start, merged.length - 1)];
    }
    return output;
  }

  private encodeWav(samples: Float32Array, sampleRate: number): ArrayBuffer {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);

    const writeString = (pos: number, str: string) => {
      for (let i = 0; i < str.length; i++) {
        view.setUint8(pos + i, str.charCodeAt(i));
      }
    };

    writeString(0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(8, 'WAVE');
    writeString(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // Mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeString(36, 'data');
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
    return buffer;
  }

  private arrayBufferToBase64(buffer: ArrayBuffer): string {
    const bytes = new Uint8Array(buffer);
    let binary = '';
    const chunkSize = 0x8000;
    for (let i = 0; i < bytes.length; i += chunkSize) {
      binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
    }
    return btoa(binary);
  }
}
