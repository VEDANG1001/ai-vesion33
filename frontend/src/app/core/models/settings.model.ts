export interface MoodAISettings {
  continuousMode: boolean;
  autoPlayVoice: boolean;
  bargeInEnabled: boolean;
  vadThreshold: number;       // Client-side RMS speech threshold
  silenceTimeoutMs: number;   // Silence duration to auto-finish utterance
  ttsProvider: 'edge' | 'openai' | 'elevenlabs' | 'cartesia';
  ttsVoice: string;
  showEmotionIndicator: boolean;
  showAcousticDetails: boolean;
}

export const DEFAULT_SETTINGS: MoodAISettings = {
  continuousMode: true,
  autoPlayVoice: true,
  bargeInEnabled: true,
  vadThreshold: 0.022,
  silenceTimeoutMs: 750,
  ttsProvider: 'edge',
  ttsVoice: 'en-US-AriaNeural',
  showEmotionIndicator: true,
  showAcousticDetails: false,
};
