import json
from typing import Iterable

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from config import GROQ_MODEL


def generate_feedback(language: str, scenario: str, history: Iterable[dict]):
    transcript = "\n".join(
        f"{'Learner' if item['role'] == 'user' else 'Nancy'}: {item['content']}"
        for item in history
    )
    llm = ChatGroq(model=GROQ_MODEL, temperature=0.2)
    prompt = (
        "Analyze this completed language-learning conversation. "
        "Identify mistakes only when a learner response actually contains one. "
        "Return only valid JSON with exactly these keys: language, scenario, "
        "fluency_score, grammar_accuracy, vocabulary_range, grammar_mistakes, "
        "new_words, conversation_tip. Scores are integers from 1 to 10. "
        "vocabulary_range is basic, moderate, or advanced. "
        "Use lists of objects for grammar_mistakes and new_words. "
        "Do not use Markdown code fences."
    )
    messages = [
        SystemMessage(content=prompt),
        HumanMessage(content=(
            f"Language: {language}\nScenario: {scenario}\n\nConversation:\n{transcript}"
        )),
    ]
    response = llm.invoke(messages)
    content = response.content if isinstance(response.content, str) else str(response.content)
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:].strip()
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Groq returned invalid feedback JSON.") from exc

    required = {
        "language", "scenario", "fluency_score", "grammar_accuracy",
        "vocabulary_range", "grammar_mistakes", "new_words", "conversation_tip",
    }
    if set(data) != required:
        raise RuntimeError("Groq feedback did not match the required JSON schema.")
    if not isinstance(data["fluency_score"], int) or not 1 <= data["fluency_score"] <= 10:
        raise RuntimeError("Invalid fluency score.")
    if not isinstance(data["grammar_accuracy"], int) or not 1 <= data["grammar_accuracy"] <= 10:
        raise RuntimeError("Invalid grammar score.")
    if data["vocabulary_range"] not in {"basic", "moderate", "advanced"}:
        raise RuntimeError("Invalid vocabulary range.")
    return data
