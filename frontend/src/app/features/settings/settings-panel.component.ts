import { Component, OnInit, inject, input, output, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/services/api.service';
import { NotificationService } from '../../core/services/notification.service';
import { SettingsService } from '../../core/services/settings.service';
import { MemoryState } from '../../core/models/conversation.model';
import { MoodAISettings } from '../../core/models/settings.model';
import { ProviderStatus } from '../../core/models/voice-state.model';

@Component({
  selector: 'app-settings-panel',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    @if (open()) {
      <div class="overlay" (click)="close.emit()">
        <div class="panel glass-panel" (click)="$event.stopPropagation()">
          <div class="panel-header">
            <h2>Settings & Privacy</h2>
            <button class="close-btn" type="button" (click)="close.emit()">✕</button>
          </div>

          <div class="panel-body">
            <!-- Backend AI Provider Readiness -->
            @if (status(); as s) {
              <section class="section">
                <h3>Connected AI Providers</h3>
                <div class="provider-grid">
                  <div class="provider-chip" [class.ok]="s.providers.llm.configured">
                    <span class="dot"></span>
                    <span>LLM: {{ s.providers.llm.model }}</span>
                  </div>
                  <div class="provider-chip" [class.ok]="s.providers.stt.configured">
                    <span class="dot"></span>
                    <span>STT: {{ s.providers.stt.provider }}</span>
                  </div>
                  <div class="provider-chip" [class.ok]="s.providers.ser.enabled">
                    <span class="dot"></span>
                    <span>SER: {{ s.providers.ser.enabled ? 'Active' : 'Off' }}</span>
                  </div>
                  <div class="provider-chip" [class.ok]="s.providers.tts.edge_configured || s.providers.tts.openai_configured || s.providers.tts.elevenlabs_configured || s.providers.tts.cartesia_configured">
                    <span class="dot"></span>
                    <span>TTS: {{ s.providers.tts.provider }}</span>
                  </div>
                </div>
              </section>
            }

            <!-- Voice & Conversation -->
            <section class="section">
              <h3>Voice & Conversation</h3>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Continuous voice mode</span>
                  <span class="label-desc">Automatically send speech after a brief pause (VAD).</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="settings().continuousMode"
                  (ngModelChange)="updateSetting('continuousMode', $event)"
                />
              </label>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Allow interruption (Barge-in)</span>
                  <span class="label-desc">Start speaking anytime to interrupt MoodAI immediately.</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="settings().bargeInEnabled"
                  (ngModelChange)="updateSetting('bargeInEnabled', $event)"
                />
              </label>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Auto-play voice responses</span>
                  <span class="label-desc">Speak AI answers as soon as each sentence streams in.</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="settings().autoPlayVoice"
                  (ngModelChange)="updateSetting('autoPlayVoice', $event)"
                />
              </label>

              <div class="field-row">
                <label class="label-title">TTS Provider</label>
                <select
                  class="select-input"
                  [ngModel]="settings().ttsProvider"
                  (ngModelChange)="updateSetting('ttsProvider', $event)"
                >
                  <option value="edge">Edge Neural TTS (Free)</option>
                  <option value="openai">OpenAI TTS</option>
                  <option value="elevenlabs">ElevenLabs</option>
                  <option value="cartesia">Cartesia</option>
                </select>
              </div>

              <div class="field-row">
                <label class="label-title">Voice ID / Preset</label>
                <input
                  class="text-input"
                  type="text"
                  [ngModel]="settings().ttsVoice"
                  (ngModelChange)="updateSetting('ttsVoice', $event)"
                  placeholder="en-US-AriaNeural, en-US-GuyNeural, alloy, or voice ID"
                />
              </div>

              <div class="field-row">
                <label class="label-title">
                  Mic VAD Sensitivity ({{ (settings().vadThreshold * 100) | number:'1.1-1' }}%)
                </label>
                <input
                  type="range"
                  min="0.008"
                  max="0.08"
                  step="0.002"
                  [ngModel]="settings().vadThreshold"
                  (ngModelChange)="updateSetting('vadThreshold', +$event)"
                />
              </div>

              <div class="field-row">
                <label class="label-title">
                  End-of-speech pause ({{ settings().silenceTimeoutMs }} ms)
                </label>
                <input
                  type="range"
                  min="400"
                  max="1800"
                  step="50"
                  [ngModel]="settings().silenceTimeoutMs"
                  (ngModelChange)="updateSetting('silenceTimeoutMs', +$event)"
                />
              </div>
            </section>

            <!-- Emotion Display -->
            <section class="section">
              <h3>Emotion Intelligence</h3>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Show mood indicator</span>
                  <span class="label-desc">Display detected vocal mood & confidence on screen.</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="settings().showEmotionIndicator"
                  (ngModelChange)="updateSetting('showEmotionIndicator', $event)"
                />
              </label>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Show acoustic prosody metrics</span>
                  <span class="label-desc">Pitch, energy, speaking rate proxy, and intensity.</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="settings().showAcousticDetails"
                  (ngModelChange)="updateSetting('showAcousticDetails', $event)"
                />
              </label>
            </section>

            <!-- Consent-Based Personal Memory -->
            <section class="section">
              <h3>Personal Memory (Optional & Consent-Based)</h3>

              <label class="toggle-row">
                <div>
                  <span class="label-title">Enable persistent personal memory</span>
                  <span class="label-desc">Only facts you explicitly add below are shared with MoodAI.</span>
                </div>
                <input
                  type="checkbox"
                  [ngModel]="memoryState()?.enabled || false"
                  (ngModelChange)="toggleMemoryConsent($event)"
                />
              </label>

              <div class="memory-add-row">
                <input
                  class="text-input"
                  type="text"
                  [(ngModel)]="newMemoryText"
                  placeholder="e.g. Prefer concise answers and Python examples"
                  (keydown.enter)="addMemory()"
                />
                <button class="secondary-btn" type="button" (click)="addMemory()">Add</button>
              </div>

              @if (memoryState()?.memories?.length) {
                <div class="memory-list">
                  @for (mem of memoryState()!.memories; track mem.id) {
                    <div class="memory-item">
                      <span>{{ mem.content }}</span>
                      <button class="tiny-del" type="button" (click)="deleteMemory(mem.id)">✕</button>
                    </div>
                  }
                </div>
              }
            </section>
          </div>
        </div>
      </div>
    }
  `,
  styles: [`
    .overlay {
      position: fixed;
      inset: 0;
      background: rgba(3, 5, 10, 0.72);
      backdrop-filter: blur(6px);
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 60;
      padding: 16px;
    }

    .panel {
      width: 100%;
      max-width: 520px;
      max-height: 88vh;
      border-radius: 20px;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      background: rgba(12, 17, 30, 0.96);
    }

    .panel-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 18px 22px;
      border-bottom: 1px solid var(--border-subtle);
    }

    .panel-header h2 {
      margin: 0;
      font-family: var(--font-display);
      font-size: 1.12rem;
      font-weight: 600;
    }

    .close-btn {
      background: transparent;
      border: none;
      color: var(--text-secondary);
      font-size: 1.1rem;
      padding: 4px 8px;
      border-radius: 8px;
    }

    .close-btn:hover {
      background: var(--bg-surface-hover);
      color: var(--text-primary);
    }

    .panel-body {
      padding: 16px 22px 24px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 22px;
    }

    .section h3 {
      margin: 0 0 12px;
      font-size: 0.76rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--text-muted);
      font-weight: 600;
    }

    .provider-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }

    .provider-chip {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border-subtle);
      font-size: 0.78rem;
      color: var(--text-secondary);
    }

    .provider-chip .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #f87171;
      flex-shrink: 0;
    }

    .provider-chip.ok .dot {
      background: #34d399;
    }

    .toggle-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      padding: 8px 0;
      cursor: pointer;
    }

    .toggle-row input[type='checkbox'] {
      width: 18px;
      height: 18px;
      accent-color: var(--emotion-primary);
      cursor: pointer;
    }

    .label-title {
      display: block;
      font-size: 0.86rem;
      font-weight: 500;
      color: var(--text-primary);
    }

    .label-desc {
      display: block;
      font-size: 0.75rem;
      color: var(--text-muted);
      margin-top: 2px;
    }

    .field-row {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-top: 10px;
    }

    .text-input,
    .select-input {
      width: 100%;
      padding: 9px 12px;
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-subtle);
      color: var(--text-primary);
      font-size: 0.85rem;
      outline: none;
    }

    .text-input:focus,
    .select-input:focus {
      border-color: var(--emotion-primary);
    }

    .select-input option {
      background: #0d1220;
    }

    .memory-add-row {
      display: flex;
      gap: 8px;
      margin-top: 10px;
    }

    .secondary-btn {
      padding: 0 16px;
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.1);
      border: 1px solid var(--border-strong);
      color: var(--text-primary);
      font-size: 0.84rem;
      font-weight: 500;
    }

    .secondary-btn:hover {
      background: rgba(255, 255, 255, 0.16);
    }

    .memory-list {
      margin-top: 10px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .memory-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 8px 10px;
      border-radius: 10px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border-subtle);
      font-size: 0.8rem;
      color: var(--text-secondary);
    }

    .tiny-del {
      background: transparent;
      border: none;
      color: var(--text-muted);
      font-size: 0.82rem;
    }

    .tiny-del:hover {
      color: var(--danger);
    }
  `],
})
export class SettingsPanelComponent implements OnInit {
  readonly open = input<boolean>(false);
  readonly status = input<ProviderStatus | null>(null);
  readonly close = output<void>();
  readonly configChanged = output<void>();

  private readonly settingsService = inject(SettingsService);
  private readonly api = inject(ApiService);
  private readonly notify = inject(NotificationService);

  readonly settings = this.settingsService.settings;
  readonly memoryState = signal<MemoryState | null>(null);
  newMemoryText = '';

  ngOnInit(): void {
    this.loadMemoryState();
  }

  updateSetting<K extends keyof MoodAISettings>(key: K, value: MoodAISettings[K]): void {
    this.settingsService.update({ [key]: value } as Partial<MoodAISettings>);
    this.configChanged.emit();
  }

  loadMemoryState(): void {
    this.api.getMemoryState().subscribe({
      next: (state) => this.memoryState.set(state),
      error: () => {},
    });
  }

  toggleMemoryConsent(enabled: boolean): void {
    this.api.updateMemoryConsent(enabled).subscribe({
      next: (state) => {
        this.memoryState.set(state);
        this.notify.show(enabled ? 'Personal memory enabled.' : 'Personal memory disabled.', 'info');
      },
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }

  addMemory(): void {
    const content = this.newMemoryText.trim();
    if (!content) return;
    this.api.addMemory('preference', content).subscribe({
      next: () => {
        this.newMemoryText = '';
        this.loadMemoryState();
        this.notify.show('Memory saved.', 'success');
      },
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }

  deleteMemory(id: string): void {
    this.api.deleteMemory(id).subscribe({
      next: () => this.loadMemoryState(),
      error: (err) => this.notify.show(err.message, 'error'),
    });
  }
}
