import os
import uuid
from datetime import datetime
from urllib.parse import quote

from flask import Flask, Response, jsonify, request, stream_with_context
from flask_cors import CORS
from langchain_core.messages import AIMessage
from langchain_groq import ChatGroq

from agent import ConversationAgent
from config import GROQ_MODEL, LANGUAGES, SCENARIOS, SESSION_EXCHANGE_LIMIT
from feedback import generate_feedback
from speech_to_text import TranscriptionError, transcribe_audio
from text_to_speech import TextToSpeechError, stream_speech

app = Flask(__name__)
CORS(app, expose_headers=[
    "X-Session-ID", "X-Exchange-Number", "X-Session-Complete",
    "X-Nancy-Text", "X-Learner-Text",
])
conversation_agent = ConversationAgent()
sessions = {}


def validate_api_keys():
    names = ("GROQ_API_KEY", "MURF_API_KEY", "ASSEMBLYAI_API_KEY")
    return [name for name in names if not os.getenv(name) or os.getenv(name).startswith("your_")]


def opening_greeting(language: str, scenario: str):
    llm = ChatGroq(model=GROQ_MODEL, temperature=0.8)
    result = llm.invoke(
        f"You are Nancy, a friendly language tutor. In {language}, greet the learner "
        f"naturally, introduce yourself in 1-2 sentences, and begin the '{scenario}' "
        "scenario. Do not add English translations or bracketed tips."
    )
    return result.content if isinstance(result.content, str) else str(result.content)


def audio_response(generator, session_id=None, exchange=None, complete=False,
                  nancy_text=None, learner_text=None):
    iterator = iter(generator)
    try:
        first_chunk = next((chunk for chunk in iterator if chunk), None)
    except Exception:
        app.logger.exception("Murf audio stream failed before the first audio chunk")
        return jsonify({"error": "Murf could not start the audio stream. Please retry."}), 502
    if first_chunk is None:
        app.logger.error("Murf returned an empty audio stream.")
        return jsonify({"error": "Murf returned no audio. Check the selected voice and retry."}), 502

    def chunks():
        yield first_chunk
        try:
            for chunk in iterator:
                if chunk:
                    yield chunk
        except Exception:
            app.logger.exception("Murf audio stream failed after sending the first chunk")
            raise

    headers = {
        "Content-Type": "audio/mpeg",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if session_id:
        headers["X-Session-ID"] = session_id
    if exchange is not None:
        headers["X-Exchange-Number"] = str(exchange)
    if session_id:
        headers["X-Session-Complete"] = "true" if complete else "false"
    if nancy_text:
        headers["X-Nancy-Text"] = quote(nancy_text)
    if learner_text:
        headers["X-Learner-Text"] = quote(learner_text)
    return Response(stream_with_context(chunks()), headers=headers)


@app.get("/health")
def health():
    missing = validate_api_keys()
    return jsonify({"status": "ok" if not missing else "missing_api_keys",
                    "missing": missing})


@app.post("/start-session")
def start_session():
    data = request.get_json(silent=True) or {}
    language = data.get("language")
    scenario = data.get("scenario")
    if language not in LANGUAGES:
        return jsonify({"error": "Invalid language."}), 400
    if scenario not in SCENARIOS:
        return jsonify({"error": "Invalid scenario."}), 400

    missing = validate_api_keys()
    if missing:
        return jsonify({"error": f"Missing API keys: {', '.join(missing)}"}), 503

    try:
        greeting = opening_greeting(language, scenario)
        audio = stream_speech(greeting, language)
        session_id = str(uuid.uuid4())
        sessions[session_id] = {
            "language": language,
            "scenario": scenario,
            "exchange": 0,
            "complete": False,
            "created_at": datetime.utcnow().isoformat(),
            "feedback": None,
        }
        conversation_agent.initialize(session_id, language, scenario, greeting)
        response = audio_response(audio, session_id=session_id, nancy_text=greeting)
        return response
    except (TextToSpeechError, Exception) as exc:
        app.logger.error("Could not start session: %s", exc)
        return jsonify({"error": str(exc)}), 502


@app.post("/submit-response")
def submit_response():
    session_id = request.form.get("session_id")
    audio_file = request.files.get("audio")
    if not session_id or session_id not in sessions:
        return jsonify({"error": "Invalid session ID."}), 400
    if sessions[session_id]["complete"]:
        return jsonify({"error": "This session has already completed."}), 409
    if not audio_file:
        return jsonify({"error": "Audio recording is required."}), 400

    session = sessions[session_id]
    try:
        transcription = transcribe_audio(audio_file, session["language"])
        exchange = session["exchange"] + 1
        reply = conversation_agent.respond(
            session_id,
            session["language"],
            session["scenario"],
            transcription,
            exchange,
        )
        if exchange == SESSION_EXCHANGE_LIMIT:
            closing_prompt = (
                f"{reply}\n\nThis is your final exchange, number {exchange} of "
                f"{SESSION_EXCHANGE_LIMIT}. End the "
                f"{session['scenario']} conversation naturally in {session['language']} "
                "with an encouraging closing of 1-2 sentences."
            )
            llm = ChatGroq(model=GROQ_MODEL, temperature=0.7)
            closing = llm.invoke(closing_prompt)
            reply = closing.content if isinstance(closing.content, str) else str(closing.content)

        session["exchange"] = exchange
        session["complete"] = exchange >= SESSION_EXCHANGE_LIMIT
        audio = stream_speech(reply, session["language"])
        return audio_response(
            audio,
            session_id=session_id,
            exchange=exchange,
            complete=session["complete"],
            nancy_text=reply,
            learner_text=transcription,
        )
    except TranscriptionError as exc:
        return jsonify({"error": str(exc), "exchange": sessions[session_id]["exchange"]}), 422
    except TextToSpeechError as exc:
        return jsonify({"error": str(exc)}), 502
    except Exception as exc:
        app.logger.error("Response submission failed: %s", exc)
        return jsonify({"error": "Groq could not generate a response. Please try again."}), 502


@app.post("/get-feedback")
def get_feedback():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    if not session_id or session_id not in sessions:
        return jsonify({"error": "Invalid session ID."}), 400
    session = sessions[session_id]
    if not session["complete"]:
        return jsonify({
            "error": f"Complete all {SESSION_EXCHANGE_LIMIT} exchanges before requesting feedback."
        }), 409
    if session["feedback"]:
        return jsonify(session["feedback"])
    try:
        history = conversation_agent.history(session_id)
        feedback = generate_feedback(session["language"], session["scenario"], history)
        session["feedback"] = feedback
        return jsonify(feedback)
    except Exception as exc:
        app.logger.error("Feedback generation failed: %s", exc)
        return jsonify({"error": str(exc)}), 502


@app.post("/end-session")
def end_session():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    if session_id in sessions:
        sessions.pop(session_id, None)
    return jsonify({"ended": True})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
