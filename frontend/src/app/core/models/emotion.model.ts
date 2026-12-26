export type EmotionLabel =
  | 'happy'
  | 'sad'
  | 'angry'
  | 'frustrated'
  | 'excited'
  | 'calm'
  | 'anxious'
  | 'confused'
  | 'neutral';

export interface AcousticFeatures {
  duration_seconds: number;
  rms_energy: number;
  peak_intensity: number;
  pitch_mean_hz: number;
  pitch_std_hz: number;
  pitch_slope: number;
  speech_rate_proxy: number;
  zero_crossing_rate: number;
  spectral_centroid_hz: number;
}

export interface EmotionResult {
  emotion: EmotionLabel;
  effective_emotion: EmotionLabel;
  confidence: number;
  intensity: number;
  is_uncertain: boolean;
  model_name: string;
  source: 'huggingface_local' | 'huggingface_api' | 'acoustic_only';
  probabilities: Record<EmotionLabel, number>;
  acoustic_features?: AcousticFeatures | null;
  note?: string | null;
}

export interface EmotionTheme {
  label: string;
  primary: string;
  secondary: string;
  glow: string;
  badgeBg: string;
  description: string;
}
