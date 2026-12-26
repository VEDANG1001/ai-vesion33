# MoodAI — Emotion-Aware Real-Time AI Voice Assistant

MoodAI is a full-stack, real-time AI voice assistant built with **Angular 19**, **FastAPI**, **WebSockets**, **PostgreSQL**, **SQLAlchemy Async**, **Alembic**, and real AI integrations for **VAD**, **Speech-to-Text (Whisper)**, **Speech Emotion Recognition (Hugging Face Wav2Vec2 + acoustic prosody)**, **LLM response streaming**, and **emotion-adaptive Text-to-Speech (OpenAI TTS, ElevenLabs, Cartesia)**.

> No fake AI responses or hardcoded demo replies — every AI stage calls real configured models/APIs and returns structured errors if an API key is missing.

---

## Architecture

```text
User Microphone (Web Audio API)
      │
      ▼
Client/Server Voice Activity Detection (Client RMS VAD + WebRTC/Silero VAD)
      │
      ▼
WebSocket: WS /ws/voice/{conversation_id}
      │
      ├──► Speech-to-Text (OpenAI Whisper / faster-whisper)      ─┐
      │                                                           ├── Parallel (asyncio.gather)
      └──► Emotion Recognition (Hugging Face SER + Prosody)      ─┘
                                │
                                ▼
             Confidence Gating (low confidence → neutral/uncertain)
                                │
                                ▼
         MoodAI System Prompt + Context History + Optional Consented Memory
                                │
                                ▼
              Streaming LLM (OpenAI / OpenAI-compatible endpoint)
                                │  (sentence-level splitting)
                                ▼
         Emotion-Adaptive TTS (OpenAI TTS / ElevenLabs / Cartesia)
                                │
                                ▼
            Queued Real-Time Audio Playback + Instant Barge-In Stop
```

### Supported Emotional Categories (9)

`happy`, `sad`, `angry`, `frustrated`, `excited`, `calm`, `anxious`, `confused`, `neutral`

Each analysis returns:
- `emotion`: top predicted vocal emotion
- `effective_emotion`: gated emotion sent to LLM/TTS (`neutral` if confidence < threshold)
- `confidence`: score `0.0–1.0`
- `intensity`: estimated vocal intensity `0.0–1.0`
- `is_uncertain`: `true` when below `SER_CONFIDENCE_THRESHOLD`
- `acoustic_features`: duration, RMS energy, peak intensity, pitch mean/std/slope, speech-rate proxy, ZCR, spectral centroid

---

## Project Structure

```text
├── backend/
│   ├── alembic/                 # Database migrations (0001_initial_schema.py)
│   ├── app/
│   │   ├── ai/                  # prompts.py, llm.py, tts.py
│   │   ├── api/                 # health, conversations, emotion, chat, audio, memory
│   │   ├── audio/               # utils.py, vad.py, stt.py
│   │   ├── core/                # config.py, logging.py, exceptions.py
│   │   ├── database/            # session.py (async SQLAlchemy)
│   │   ├── emotion/             # taxonomy.py, features.py, detector.py
│   │   ├── models/              # conversation.py, message.py, memory.py
│   │   ├── schemas/             # Pydantic request/response & WS schemas
│   │   ├── services/            # conversation_service, memory_service, voice_pipeline
│   │   ├── websocket/           # manager.py, voice_ws.py
│   │   └── main.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-ml.txt      # Optional torch/transformers/librosa/faster-whisper
├── frontend/
│   ├── src/app/
│   │   ├── core/                # models, emotion theme config, api/ws/settings services
│   │   ├── features/
│   │   │   ├── voice-assistant/ # Main live voice stage, orb, controls, transcript drawer
│   │   │   ├── conversations/   # Conversation sidebar (create/view/delete)
│   │   │   └── settings/        # Voice provider, VAD tuning, consent-based memory modal
│   │   └── shared/
│   │       ├── components/      # ai-orb, audio-waveform, mood-badge, status-pill
│   │       └── services/        # audio-capture.service, audio-player.service
│   ├── Dockerfile
│   ├── nginx.conf
│   └── proxy.conf.json
├── docker-compose.yml
└── .env.example
```

---

## Quick Start (Docker Compose)

1. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Set at minimum `OPENAI_API_KEY` (used for Whisper STT, LLM, and OpenAI TTS).
   Optionally add `HF_TOKEN`, `ELEVENLABS_API_KEY`, or `CARTESIA_API_KEY`.
   To install local PyTorch + Hugging Face Wav2Vec2 + `faster-whisper` in the container, set `INSTALL_ML=true`.

2. **Start PostgreSQL, FastAPI backend, and Angular frontend:**
   ```bash
   docker compose up --build
   ```

3. **Open the app:**
   - Frontend UI: http://localhost:4200
   - Backend API Docs (Swagger): http://localhost:8000/docs
   - Health & provider status: http://localhost:8000/api/v1/health

---

## Local Development (Without Docker)

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Optional: full on-device Wav2Vec2 SER + Silero VAD + librosa + faster-whisper
pip install -r requirements-ml.txt

cp .env.example .env
# Edit .env with your API keys and DATABASE_URL
# (Tip: for quick local dev without Postgres, install aiosqlite and use sqlite+aiosqlite:///./moodai.db)

alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm start
```

The Angular dev server runs at http://localhost:4200 and proxies `/api` and `/ws` directly to `http://localhost:8000`.

---

## REST API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/health` | Service health & configured AI provider status |
| `POST` | `/api/v1/conversations` | Create a new conversation |
| `GET` | `/api/v1/conversations` | List all conversations with message counts |
| `GET` | `/api/v1/conversations/{id}` | Retrieve a conversation with full message history |
| `DELETE` | `/api/v1/conversations/{id}` | Delete a conversation and its messages |
| `POST` | `/api/v1/emotion/detect` | Multipart audio upload → emotion, confidence, intensity, prosody |
| `POST` | `/api/v1/chat/respond` | Emotion-aware LLM response (supports `stream: true` SSE) |
| `POST` | `/api/v1/audio/transcribe` | Multipart audio upload → Whisper STT transcription |
| `POST` | `/api/v1/audio/synthesize` | Text + emotion → adaptive speech audio bytes |
| `GET` | `/api/v1/memory` | Get consent status & stored personal memories |
| `PUT` | `/api/v1/memory/consent` | Toggle opt-in persistent personal memory |
| `POST` | `/api/v1/memory` | Add a user-consented memory fact |
| `DELETE` | `/api/v1/memory/{id}` | Delete a personal memory fact |
| `DELETE` | `/api/v1/memory` | Clear all personal memories |

---

## Real-Time WebSocket Protocol

**Endpoint:** `WS /ws/voice/{conversation_id}`

### Client → Server
- **Binary frame**: Raw 16kHz mono 16-bit PCM audio chunks (triggers server-side VAD + barge-in).
- `{"type": "audio_utterance", "data": "<base64 WAV>", "mime_type": "audio/wav"}`
- `{"type": "commit_audio"}` — Force-flush buffered PCM audio.
- `{"type": "text_message", "text": "..."}` — Send typed text over the same pipeline.
- `{"type": "config", "tts_provider": "openai|elevenlabs|cartesia", "tts_voice": "alloy"}`
- `{"type": "interrupt"}` — Immediately cancel active LLM streaming and TTS synthesis.
- `{"type": "ping"}`

### Server → Client
- `ready`, `state` (`idle|listening|processing|detecting_emotion|thinking|speaking|interrupted|error`)
- `vad` (`speech_start|utterance_end`)
- `emotion` (`EmotionResult`)
- `transcription` (`{ text, is_final, language, provider }`)
- `response_delta` (`{ delta }`)
- `audio_chunk` (`{ index, mime_type, data, text, voice_profile }`)
- `response_done` (`{ user_message_id, assistant_message_id, text, effective_emotion, was_interrupted, latency_ms }`)
- `interrupted`, `error`

---

## Privacy & Safety Design

- Vocal emotion estimation is **probabilistic**; low-confidence predictions are marked uncertain and treated as neutral.
- Personal memory is **disabled by default** and strictly **opt-in / consent-based** (`PUT /api/v1/memory/consent`).
- Users can view and delete conversations and individual memory entries at any time.
- API keys are loaded strictly from environment variables and never exposed to the frontend.
