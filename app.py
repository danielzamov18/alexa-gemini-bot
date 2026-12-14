import os
import logging
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "Clave_gemini")
GEMINI_MODEL = "gemini-2.5-flash"

SESSION_HISTORIES = {}


def _convertir_historial_a_gemini(messages: list) -> list:
    contents = []
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content", "")
        if not content:
            continue
        gemini_role = "model" if role == "assistant" else "user"
        contents.append({
            "role": gemini_role,
            "parts": [{"text": content}]
        })
    return contents


def obtener_respuesta_gemini(messages: list) -> str:
    try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        )
        payload = {
            "system_instruction": {
                "parts": [
                    {
                        "text": (
                            "Eres un asistente de voz integrado en Amazon Alexa. "
                            "Responde en español de forma clara, natural y concisa. "
                            "Evita markdown, asteriscos, emojis o listas largas."
                        )
                    }
                ]
            },
            "contents": _convertir_historial_a_gemini(messages),
            "generationConfig": {
                "maxOutputTokens": 350,
                "temperature": 0.7
            }
        }
        res = requests.post(url, json=payload, timeout=6.0)
        res.raise_for_status()
        data = res.json()
        texto = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        texto = " ".join(texto.split())
        return texto or "Lo siento, no tengo una respuesta para eso."
    except Exception as e:
        logger.error(f"Error al comunicarse con Gemini: {e}", exc_info=True)
        return "Lo siento, no puedo obtener una respuesta en este momento."


def _alexa_response(speech_text: str, reprompt_text: str = None, end_session: bool = False):
    speech = {"type": "PlainText", "text": speech_text}
    response_body = {"outputSpeech": speech, "shouldEndSession": end_session}
    if reprompt_text and not end_session:
        response_body["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt_text}}
    return jsonify({"version": "1.0", "response": response_body})


@app.route("/alexa", methods=["POST"])
def alexa_webhook():
    body = request.get_json(silent=True) or {}
    req = body.get("request", {})
    req_type = req.get("type")
    session = body.get("session", {})
    session_id = session.get("sessionId", "default")

    if session_id not in SESSION_HISTORIES:
        SESSION_HISTORIES[session_id] = []

    if req_type == "LaunchRequest":
        SESSION_HISTORIES[session_id] = []
        return _alexa_response("Cuéntame.", "¿Qué te gustaría saber?", end_session=False)

    if req_type == "IntentRequest":
        intent = req.get("intent", {})
        intent_name = intent.get("name")

        if intent_name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
            SESSION_HISTORIES.pop(session_id, None)
            return _alexa_response("Adiós", end_session=True)

        if intent_name == "AMAZON.HelpIntent":
            return _alexa_response(
                "Puedo ayudarte respondiendo preguntas. Di por ejemplo: dime qué es un agujero negro.",
                "¿En qué más puedo ayudarte?",
                end_session=False
            )

        if intent_name == "OpenAIIntent":
            slots = intent.get("slots", {})
            pregunta = (slots.get("pregunta") or {}).get("value")
            if not pregunta:
                return _alexa_response(
                    "No he entendido tu pregunta. ¿Podrías repetirla?",
                    "¿Puedes repetir tu pregunta?",
                    end_session=False
                )

            history = SESSION_HISTORIES[session_id]
            history.append({"role": "user", "content": pregunta})
            respuesta = obtener_respuesta_gemini(history)
            history.append({"role": "assistant", "content": respuesta})
            SESSION_HISTORIES[session_id] = history[-10:]

            return _alexa_response(respuesta, "¿Tienes alguna otra pregunta?", end_session=False)

        return _alexa_response(
            "Lo siento, no estoy segura de lo que quieres decir. Intenta preguntarme algo diferente.",
            "¿En qué más puedo ayudarte?",
            end_session=False
        )

    if req_type == "SessionEndedRequest":
        SESSION_HISTORIES.pop(session_id, None)
        return jsonify({"version": "1.0", "response": {}})

    return _alexa_response("Lo siento, ha ocurrido un error.", "¿Puedes intentar nuevamente?", end_session=False)


@app.route("/", methods=["GET"])
def health():
    return "OK", 200
