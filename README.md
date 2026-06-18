# Patel Hospital Urdu Voice Agent

An Urdu-language AI voice agent for booking doctor appointments at Patel Hospital.

## Features

- Voice calls via WebSocket with Urdu STT/TTS
- Text-based chat API for testing
- Doctor recommendation based on symptoms
- Appointment booking with MongoDB persistence
- Excel export of appointments

## Project Structure

```
patelhospital-voice-agent/
├── data/
│   ├── doctors.json          # Doctor profiles and schedules
│   └── appointments.xlsx     # Excel export (auto-generated)
├── src/
│   ├── main.py               # FastAPI app entry point
│   ├── agent/
│   │   ├── conversation.py   # Session state machine
│   │   ├── urdu_prompts.py   # Urdu response templates
│   │   └── intent.py         # Intent & entity extraction
│   ├── services/
│   │   ├── stt_service.py    # Google STT (Urdu)
│   │   ├── tts_service.py    # Google TTS (Urdu)
│   │   ├── llm_service.py    # Gemini 1.5 Flash
│   │   └── rag_service.py    # Symptom-to-doctor matching
│   ├── database/
│   │   ├── mongodb.py        # Async MongoDB via Motor
│   │   └── excel_export.py   # openpyxl export
│   └── utils/
│       ├── json_loader.py    # Doctor JSON with caching
│       └── slot_manager.py   # Appointment slot logic
├── requirements.txt
└── .env
```

## Setup

```bash
pip install -r requirements.txt
cp .env .env.local  # fill in your credentials
```

## Run

```bash
cd src
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API

| Endpoint | Method | Description |
|---|---|---|
| `/ws/call/{session_id}` | WebSocket | Live voice call |
| `/api/text-chat` | POST | Text-based testing |
| `/api/appointments` | GET | List all appointments |
