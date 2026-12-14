import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")


def obtener_respuesta_gemini(pregunta):
    if not OPENAI_API_KEY:
        return "Falta configurar la clave de OpenAI en Render."

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Responde en español, de forma clara, natural y breve "
                    "(máximo 2 o 3 oraciones), ideal para leerse en voz alta por Alexa."
                ),
            },
            {"role": "user", "content": pregunta},
        ],
        "max_tokens": 180,
    }

    try:
        res = requests.post(url, headers=headers, json=payload, timeout=7.5)
        res.raise_for_status()
        data = res.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        app.logger.error(f"Error al comunicarse con OpenAI: {e}")
        return "Lo siento, no puedo obtener una respuesta en este momento."


def construir_respuesta_alexa(texto, finalizar_sesion=False):
    return jsonify(
        {
            "version": "1.0",
            "response": {
                "outputSpeech": {
                    "type": "PlainText",
                    "text": texto,
                },
                "shouldEndSession": finalizar_sesion,
            },
        }
    )


@app.route("/", methods=["GET"])
def healthcheck():
    return "OK", 200


@app.route("/alexa", methods=["POST"])
def alexa_endpoint():
    data = request.get_json(silent=True) or {}
    req = data.get("request", {})
    req_type = req.get("type")

    if req_type == "LaunchRequest":
        return construir_respuesta_alexa("Cuéntame.", finalizar_sesion=False)

    if req_type == "IntentRequest":
        intent = req.get("intent", {})
        intent_name = intent.get("name", "")

        if intent_name in ("AMAZON.StopIntent", "AMAZON.CancelIntent"):
            return construir_respuesta_alexa("Hasta luego.", finalizar_sesion=True)

        slots = intent.get("slots", {})
        pregunta = ""
        for slot in slots.values():
            val = slot.get("value")
            if val:
                pregunta = val
                break

        if not pregunta:
            pregunta = req.get("query", "")

        if not pregunta:
            return construir_respuesta_alexa(
                "No te escuché bien, ¿qué me querías preguntar?",
                finalizar_sesion=False,
            )

        respuesta = obtener_respuesta_gemini(pregunta)
        return construir_respuesta_alexa(respuesta, finalizar_sesion=False)

    if req_type == "SessionEndedRequest":
        return jsonify({"version": "1.0", "response": {}})

    return construir_respuesta_alexa("Listo.", finalizar_sesion=False)
