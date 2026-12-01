# AI Language Conversation Coach

A full-stack voice conversation coach with Nancy, powered by Groq, AssemblyAI, Murf AI, LangGraph, Flask, and a responsive Tailwind frontend.

Supported practice languages: English, French, Spanish, Hindi, Japanese, German, Telugu, and Tamil.

## Prerequisites

- Windows 10/11
- Python 3.10+
- A modern browser with microphone access
- API keys for Groq, AssemblyAI, and Murf AI

## Setup

```powershell
cd C:\Users\212g1\Downloads\AI_Language_Conversation_Coach
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```

Add your real `GROQ_API_KEY`, `ASSEMBLYAI_API_KEY`, and `MURF_API_KEY` values to `backend/.env`. Never commit this file.

## Run

Start the backend:

```powershell
cd backend
python app.py
```

The API runs at `http://127.0.0.1:5000`.

Start the frontend from the repository root in another terminal:

```powershell
cd C:\Users\212g1\Downloads\AI_Language_Conversation_Coach
py -m http.server 8080 --directory frontend
```

Open `http://127.0.0.1:8080` and allow microphone access.

## API Examples

Start a session:

```powershell
curl.exe -X POST "http://127.0.0.1:5000/start-session" -H "Content-Type: application/json" -d '{\"language\":\"French\",\"scenario\":\"Ordering Food at a Restaurant\"}'
```

Submit a recording:

```powershell
curl.exe -X POST "http://127.0.0.1:5000/submit-response" -F "session_id=YOUR_SESSION_ID" -F "audio=@response.webm"
```

Get feedback:

```powershell
curl.exe -X POST "http://127.0.0.1:5000/get-feedback" -H "Content-Type: application/json" -d '{\"session_id\":\"YOUR_SESSION_ID\"}'
```

Check service configuration:

```powershell
curl.exe "http://127.0.0.1:5000/health"
```
