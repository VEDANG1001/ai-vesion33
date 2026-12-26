import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  ConversationDetail,
  ConversationSummary,
  MemoryItem,
  MemoryState,
} from '../models/conversation.model';
import { EmotionResult } from '../models/emotion.model';
import { ProviderStatus } from '../models/voice-state.model';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = environment.apiBaseUrl;

  getHealth(): Observable<ProviderStatus> {
    return this.http.get<ProviderStatus>(`${this.base}/health`);
  }

  // Conversations
  listConversations(): Observable<ConversationSummary[]> {
    return this.http.get<ConversationSummary[]>(`${this.base}/conversations`);
  }

  createConversation(title = 'New Conversation'): Observable<ConversationDetail> {
    return this.http.post<ConversationDetail>(`${this.base}/conversations`, { title });
  }

  getConversation(id: string): Observable<ConversationDetail> {
    return this.http.get<ConversationDetail>(`${this.base}/conversations/${id}`);
  }

  deleteConversation(id: string): Observable<{ deleted: boolean; id: string }> {
    return this.http.delete<{ deleted: boolean; id: string }>(`${this.base}/conversations/${id}`);
  }

  // Emotion Detection
  detectEmotion(audioBlob: Blob): Observable<EmotionResult> {
    const form = new FormData();
    form.append('file', audioBlob, 'utterance.wav');
    return this.http.post<EmotionResult>(`${this.base}/emotion/detect`, form);
  }

  // Consent-based personal memory
  getMemoryState(): Observable<MemoryState> {
    return this.http.get<MemoryState>(`${this.base}/memory`);
  }

  updateMemoryConsent(enabled: boolean): Observable<MemoryState> {
    return this.http.put<MemoryState>(`${this.base}/memory/consent`, { enabled });
  }

  addMemory(category: string, content: string): Observable<MemoryItem> {
    return this.http.post<MemoryItem>(`${this.base}/memory`, { category, content });
  }

  deleteMemory(id: string): Observable<{ deleted: boolean; id: string }> {
    return this.http.delete<{ deleted: boolean; id: string }>(`${this.base}/memory/${id}`);
  }

  clearMemories(): Observable<{ cleared: boolean }> {
    return this.http.delete<{ cleared: boolean }>(`${this.base}/memory`);
  }
}
