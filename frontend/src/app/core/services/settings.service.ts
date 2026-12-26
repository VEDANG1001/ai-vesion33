import { Injectable, signal } from '@angular/core';
import { DEFAULT_SETTINGS, MoodAISettings } from '../models/settings.model';

const STORAGE_KEY = 'moodai_settings_v2';

@Injectable({ providedIn: 'root' })
export class SettingsService {
  readonly settings = signal<MoodAISettings>(this.load());

  private load(): MoodAISettings {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
      }
    } catch {
      // Ignore storage errors
    }
    return { ...DEFAULT_SETTINGS };
  }

  update(patch: Partial<MoodAISettings>): void {
    const next = { ...this.settings(), ...patch };
    this.settings.set(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage errors
    }
  }

  reset(): void {
    this.settings.set({ ...DEFAULT_SETTINGS });
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore
    }
  }
}
