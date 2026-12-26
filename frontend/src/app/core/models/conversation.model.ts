export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  detected_emotion?: string | null;
  effective_emotion?: string | null;
  emotion_confidence?: number | null;
  emotion_intensity?: number | null;
  emotion_is_uncertain?: boolean;
  was_interrupted?: boolean;
  latency_ms?: number | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  last_emotion?: string | null;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  last_emotion?: string | null;
  summary?: string | null;
  created_at: string;
  updated_at: string;
  messages: Message[];
}

export interface MemoryItem {
  id: string;
  category: string;
  content: string;
  created_at: string;
}

export interface MemoryState {
  enabled: boolean;
  consent_updated_at?: string | null;
  memories: MemoryItem[];
}
