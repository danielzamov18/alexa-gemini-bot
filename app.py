import os
import requests

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

def obtener_respuesta_gemini(pregunta):
    if not OPENAI_API_KEY:
        return "Falta configurar la clave de OpenAI en Render."

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "Responde en español, de forma clara, natural y breve (máximo 2 o 3 oraciones), ideal para leerse en voz alta por Alexa."},
            {"role": "user", "content": pregunta}
        ],
        "max_tokens": 180
    }

    try:
        res = requests.post(url, headers=headers, json=payload, timeout=7.5)
        res.raise_for_status()
        data = res.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        app.logger.error(f"Error al comunicarse con OpenAI: {e}")
        return "Lo siento, no puedo obtener una respuesta en este momento."
