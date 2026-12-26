export type VoiceUIState =
  | 'idle'
  | 'listening'
  | 'processing'
  | 'detecting_emotion'
  | 'thinking'
  | 'speaking'
  | 'interrupted'
  | 'error';

export interface WSEnvelope<T = any> {
  type: string;
  turn_id?: number;
  payload?: T;
}

export interface ProviderStatus {
  status: string;
  app: string;
  version: string;
  providers: {
    llm: { provider: string; model: string; configured: boolean };
    stt: { provider: string; model: string; configured: boolean };
    ser: { enabled: boolean; model: string; confidence_threshold: number; hf_api_configured: boolean };
    tts: {
      provider: string;
      default_voice: string;
      edge_configured?: boolean;
      openai_configured: boolean;
      elevenlabs_configured: boolean;
      cartesia_configured: boolean;
    };
    vad: { provider: string; silence_ms: number; min_speech_ms: number };
  };
}
