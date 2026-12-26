import { Routes } from '@angular/router';
import { VoiceAssistantComponent } from './features/voice-assistant/voice-assistant.component';

export const routes: Routes = [
  { path: '', component: VoiceAssistantComponent },
  { path: '**', redirectTo: '' },
];
