import {
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { getEmotionTheme } from '../../core/config/emotion-theme.config';
import { ConversationSummary, Message } from '../../core/models/conversation.model';
import { EmotionResult } from '../../core/models/emotion.model';
import { ProviderStatus, VoiceUIState } from '../../core/models/voice-state.model';
import { ApiService } from '../../core/services/api.service';
import { NotificationService } from '../../core/services/notification.service';
import { SettingsService } from '../../core/services/settings.service';
import { WebSocketService } from '../../core/services/websocket.service';
import { AiOrbComponent } from '../../shared/components/ai-orb/ai-orb.component';
import { AudioWaveformComponent } from '../../shared/components/audio-waveform/audio-waveform.component';
import { MoodBadgeComponent } from '../../shared/components/mood-badge/mood-badge.component';
import { StatusPillComponent } from '../../shared/components/status-pill/status-pill.component';
import { AudioCaptureService } from '../../shared/services/audio-capture.service';
import { AudioPlayerService } from '../../shared/services/audio-player.service';
import { ConversationSidebarComponent } from '../conversations/conversation-sidebar.component';
import { SettingsPanelComponent } from '../settings/settings-panel.component';

@Component({
  selector: 'app-voice-assistant',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    AiOrbComponent,
    AudioWaveformComponent,
    MoodBadgeComponent,
    StatusPillComponent,
    ConversationSidebarComponent,
    SettingsPanelComponent,
  ],
  templateUrl: './voice-assistant.component.html',
  styleUrl: './voice-assistant.component.scss',
})
export class VoiceAssistantComponent implements OnInit, OnDestroy {
  @ViewChild('transcriptScroll') transcriptScroll?: ElementRef<HTMLDivElement>;

  private readonly api = inject(ApiService);
  private readonly ws = inject(WebSocketService);
  private readonly capture = inject(AudioCaptureService);
  private readonly player = inject(AudioPlayerService);
  private readonly settingsService = inject(SettingsService);
  readonly notify = inject(NotificationService);

  private readonly subs = new Subscription();

  readonly settings = this.settingsService.settings;
  readonly conversations = signal<ConversationSummary[]>([]);
  readonly activeConversationId = signal<string | null>(null);
  readonly messages = signal<Message[]>([]);
  readonly uiState = signal<VoiceUIState>('idle');
  readonly latestEmotion = signal<EmotionResult | null>(null);
  readonly liveTranscript = signal<string>('');
  readonly streamingResponse = signal<string>('');
  readonly providerStatus = signal<ProviderStatus | null>(null);
  readonly errorBanner = signal<string | null>(null);

  readonly sidebarOpen = signal(false);
  readonly settingsOpen = signal(false);
  readonly showTranscriptDrawer = signal(true);
  readonly typedInput = signal('');

  readonly micActive = this.capture.micActive;
  readonly micMuted = this.capture.muted;
  readonly speakerMuted = this.player.muted;
  readonly wsConnected = this.ws.connected;

  readonly activeLevel = computed(() =>
    this.uiState() === 'speaking' ? this.player.outputLevel() : this.capture.level()
  );

  readonly activeEmotion = computed(() => this.latestEmotion()?.effective_emotion ?? 'neutral');

  readonly isBusy = computed(() =>
    ['processing', 'detecting_emotion', 'thinking', 'speaking'].includes(this.uiState())
  );

  constructor() {
    // Dynamically update global CSS emotion tokens as user mood shifts
    effect(() => {
      const theme = getEmotionTheme(this.activeEmotion());
      const root = document.documentElement;
      root.style.setProperty('--emotion-primary', theme.primary);
      root.style.setProperty('--emotion-secondary', theme.secondary);
      root.style.setProperty('--emotion-glow', theme.glow);
    });

    // Reflect active TTS playback state smoothly
    effect(() => {
      const speaking = this.player.speaking();
      if (speaking && this.uiState() !== 'listening') {
        this.uiState.set('speaking');
      } else if (!speaking && this.uiState() === 'speaking') {
        this.uiState.set(this.micActive() && !this.micMuted() ? 'listening' : 'idle');
      }
    });
  }

  ngOnInit(): void {
    this.applyAudioSettings();
    this.loadHealth();
    this.loadConversations(true);

    // WebSocket event stream
    this.subs.add(
      this.ws.events$.subscribe((evt) => this.handleWsEvent(evt))
    );

    // Client VAD speech start -> instant barge-in interruption if AI is speaking/thinking
    this.subs.add(
      this.capture.speechStart$.subscribe(() => {
        if (this.settings().bargeInEnabled && (this.player.speaking() || this.isBusy())) {
          this.stopAIResponse(false);
        }
        this.uiState.set('listening');
        this.errorBanner.set(null);
      })
    );

    // Client VAD completed an utterance -> send WAV over WebSocket
    this.subs.add(
      this.capture.utteranceReady$.subscribe((utt) => {
        if (!this.activeConversationId()) {
          return;
        }
        if (this.settings().continuousMode || !this.micActive()) {
          const sent = this.ws.sendAudioUtterance(utt.wavBase64, 'audio/wav');
          if (!sent) {
            this.errorBanner.set('Voice WebSocket is reconnecting. Please try again.');
            this.uiState.set('error');
          }
        }
      })
    );

    this.subs.add(
      this.capture.error$.subscribe((msg) => {
        this.notify.show(msg, 'error');
        this.errorBanner.set(msg);
        this.uiState.set('error');
      })
    );
  }

  ngOnDestroy(): void {
    this.subs.unsubscribe();
    this.capture.stop();
    this.player.stopAll();
    this.ws.disconnect();
  }

  applyAudioSettings(): void {
    const s = this.settings();
    this.capture.configure(s.vadThreshold, s.silenceTimeoutMs);
    this.ws.sendConfig(s.ttsProvider, s.ttsVoice);
  }

  loadHealth(): void {
    this.api.getHealth().subscribe({
      next: (status) => this.providerStatus.set(status),
      error: () => {},
    });
  }

  loadConversations(selectFirst = false): void {
    this.api.listConversations().subscribe({
      next: (list) => {
        this.conversations.set(list);
        if (selectFirst) {
          if (list.length > 0) {
            this.selectConversation(list[0].id);
          } else {
            this.createNewConversation();
          }
        }
      },
      error: () => {
        if (selectFirst && !this.activeConversationId()) {
          this.createNewConversation();
        }
      },
    });
  }

  createNewConversation(): void {
    this.stopAIResponse(false);
    this.api.createConversation('New Conversation').subscribe({
      next: (conv) => {
        this.activeConversationId.set(conv.id);
        this.messages.set([]);
        this.liveTranscript.set('');
        this.streamingResponse.set('');
        this.latestEmotion.set(null);
        this.errorBanner.set(null);
        this.uiState.set(this.micActive() && !this.micMuted() ? 'listening' : 'idle');
        this.ws.connect(conv.id);
        this.loadConversations(false);
        this.sidebarOpen.set(false);
      },
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }

  selectConversation(id: string): void {
    this.stopAIResponse(false);
    this.activeConversationId.set(id);
    this.liveTranscript.set('');
    this.streamingResponse.set('');
    this.errorBanner.set(null);
    this.sidebarOpen.set(false);
    this.ws.connect(id);
    setTimeout(() => this.applyAudioSettings(), 300);

    this.api.getConversation(id).subscribe({
      next: (detail) => {
        this.messages.set(detail.messages);
        this.scrollToBottom();
      },
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }

  deleteConversation(id: string): void {
    this.api.deleteConversation(id).subscribe({
      next: () => {
        const wasActive = this.activeConversationId() === id;
        this.conversations.update((list) => list.filter((c) => c.id !== id));
        if (wasActive) {
          const remaining = this.conversations();
          if (remaining.length > 0) {
            this.selectConversation(remaining[0].id);
          } else {
            this.createNewConversation();
          }
        }
      },
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }

  async toggleMicrophone(): Promise<void> {
    if (this.micActive()) {
      this.capture.stop();
      if (!this.isBusy()) {
        this.uiState.set('idle');
      }
      return;
    }

    if (!this.activeConversationId()) {
      this.createNewConversation();
    }

    const ok = await this.capture.start();
    if (ok) {
      this.uiState.set('listening');
      this.errorBanner.set(null);
      this.applyAudioSettings();
    }
  }

  toggleMicMute(): void {
    const muted = this.capture.toggleMute();
    if (muted && this.uiState() === 'listening') {
      this.uiState.set('idle');
    } else if (!muted && this.micActive()) {
      this.uiState.set('listening');
    }
  }

  toggleSpeakerMute(): void {
    this.player.toggleMute();
  }

  stopAIResponse(notifyState = true): void {
    this.player.stopAll();
    this.ws.sendInterrupt();
    if (notifyState) {
      this.uiState.set('interrupted');
      setTimeout(() => {
        if (this.uiState() === 'interrupted') {
          this.uiState.set(this.micActive() && !this.micMuted() ? 'listening' : 'idle');
        }
      }, 900);
    }
  }

  sendTypedMessage(): void {
    const text = this.typedInput().trim();
    if (!text) return;
    if (!this.activeConversationId()) {
      this.createNewConversation();
      return;
    }
    this.errorBanner.set(null);
    this.typedInput.set('');
    this.liveTranscript.set(text);
    this.streamingResponse.set('');
    const sent = this.ws.sendTextMessage(text);
    if (!sent) {
      this.errorBanner.set('Not connected to MoodAI backend WebSocket.');
      this.uiState.set('error');
    }
  }

  private handleWsEvent(evt: any): void {
    const type = evt?.type;
    const payload = evt?.payload || {};

    switch (type) {
      case 'ready':
        this.applyAudioSettings();
        break;

      case 'state':
        if (payload.state) {
          this.uiState.set(payload.state as VoiceUIState);
        }
        break;

      case 'emotion':
        this.latestEmotion.set(payload as EmotionResult);
        break;

      case 'transcription':
        if (payload.empty) {
          this.liveTranscript.set('');
        } else if (payload.text) {
          this.liveTranscript.set(payload.text);
          this.streamingResponse.set('');
          // Append optimistic user message to history immediately
          const tempUser: Message = {
            id: `temp-u-${Date.now()}`,
            conversation_id: this.activeConversationId() || '',
            role: 'user',
            content: payload.text,
            detected_emotion: this.latestEmotion()?.emotion,
            effective_emotion: this.latestEmotion()?.effective_emotion,
            emotion_confidence: this.latestEmotion()?.confidence,
            emotion_is_uncertain: this.latestEmotion()?.is_uncertain,
            created_at: new Date().toISOString(),
          };
          this.messages.update((list) => [...list, tempUser]);
          this.scrollToBottom();
        }
        break;

      case 'response_delta':
        if (payload.delta) {
          this.streamingResponse.update((prev) => prev + payload.delta);
          this.scrollToBottom();
        }
        break;

      case 'audio_chunk':
        if (this.settings().autoPlayVoice && payload.data) {
          this.player.enqueue(payload.data, payload.mime_type || 'audio/mpeg', evt.turn_id);
        }
        break;

      case 'response_done':
        if (payload.text) {
          const finalMsg: Message = {
            id: payload.assistant_message_id || `temp-a-${Date.now()}`,
            conversation_id: this.activeConversationId() || '',
            role: 'assistant',
            content: payload.text,
            effective_emotion: payload.effective_emotion,
            was_interrupted: payload.was_interrupted,
            latency_ms: payload.latency_ms,
            created_at: new Date().toISOString(),
          };
          this.messages.update((list) => [...list, finalMsg]);
          this.streamingResponse.set('');
          this.scrollToBottom();
          this.loadConversations(false);
        }
        break;

      case 'interrupted':
        this.player.stopAll();
        this.uiState.set('interrupted');
        break;

      case 'error':
        this.errorBanner.set(payload.message || 'An error occurred during processing.');
        this.notify.show(payload.message || 'Voice pipeline error', 'error');
        break;
    }
  }

  private scrollToBottom(): void {
    setTimeout(() => {
      const el = this.transcriptScroll?.nativeElement;
      if (el) {
        el.scrollTop = el.scrollHeight;
      }
    }, 30);
  }
}
