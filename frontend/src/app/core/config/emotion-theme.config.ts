import { EmotionLabel, EmotionTheme } from '../models/emotion.model';

export const EMOTION_THEMES: Record<EmotionLabel, EmotionTheme> = {
  neutral: {
    label: 'Neutral',
    primary: '#6c8cff',
    secondary: '#38bdf8',
    glow: 'rgba(108, 140, 255, 0.38)',
    badgeBg: 'rgba(108, 140, 255, 0.14)',
    description: 'Balanced conversational tone',
  },
  happy: {
    label: 'Happy',
    primary: '#fbbf24',
    secondary: '#fb923c',
    glow: 'rgba(251, 191, 36, 0.42)',
    badgeBg: 'rgba(251, 191, 36, 0.15)',
    description: 'Warm, upbeat delivery',
  },
  excited: {
    label: 'Excited',
    primary: '#f472b6',
    secondary: '#fbbf24',
    glow: 'rgba(244, 114, 182, 0.45)',
    badgeBg: 'rgba(244, 114, 182, 0.16)',
    description: 'Energetic, enthusiastic tone',
  },
  sad: {
    label: 'Sad',
    primary: '#60a5fa',
    secondary: '#818cf8',
    glow: 'rgba(96, 165, 250, 0.38)',
    badgeBg: 'rgba(96, 165, 250, 0.15)',
    description: 'Gentle, empathetic pacing',
  },
  angry: {
    label: 'Angry',
    primary: '#f87171',
    secondary: '#fb7185',
    glow: 'rgba(248, 113, 113, 0.38)',
    badgeBg: 'rgba(248, 113, 113, 0.15)',
    description: 'Calm, de-escalating response',
  },
  frustrated: {
    label: 'Frustrated',
    primary: '#fb923c',
    secondary: '#f97316',
    glow: 'rgba(251, 146, 60, 0.38)',
    badgeBg: 'rgba(251, 146, 60, 0.15)',
    description: 'Patient, solution-focused tone',
  },
  calm: {
    label: 'Calm',
    primary: '#2dd4bf',
    secondary: '#34d399',
    glow: 'rgba(45, 212, 191, 0.38)',
    badgeBg: 'rgba(45, 212, 191, 0.14)',
    description: 'Relaxed, steady cadence',
  },
  anxious: {
    label: 'Anxious',
    primary: '#a78bfa',
    secondary: '#c084fc',
    glow: 'rgba(167, 139, 250, 0.40)',
    badgeBg: 'rgba(167, 139, 250, 0.15)',
    description: 'Steady, reassuring tone',
  },
  confused: {
    label: 'Confused',
    primary: '#38bdf8',
    secondary: '#22d3ee',
    glow: 'rgba(56, 189, 248, 0.40)',
    badgeBg: 'rgba(56, 189, 248, 0.15)',
    description: 'Clear, simplified explanation',
  },
};

export function getEmotionTheme(emotion: string | null | undefined): EmotionTheme {
  const key = (emotion || 'neutral').toLowerCase() as EmotionLabel;
  return EMOTION_THEMES[key] ?? EMOTION_THEMES.neutral;
}
