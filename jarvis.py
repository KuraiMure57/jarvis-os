import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

from dotenv import load_dotenv
import google.genai as genai
from openai import OpenAI


# ============================================================
# CONFIGURACIÓN
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
AIRTABLE_PERSONAL_ACCESS_TOKEN = os.getenv("AIRTABLE_PERSONAL_ACCESS_TOKEN")
AIRTABLE_BASE_ID = os.getenv("AIRTABLE_BASE_ID")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


GEMINI_MODEL = "gemini-3.8-flash"
OPENROUTER_MODEL = "qwen/qwen-2.5-72b-instruct:free"

MAX_TOKENS = 1024
MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256

AIRTABLE_TABLE = "Table 1"

TELEGRAM_POLL_TIMEOUT = 30
TELEGRAM_REQUEST_TIMEOUT = 60
TELEGRAM_API_URL = "https://api.telegram.org/bot"


# ============================================================
# VALIDACIÓN DEL ENTORNO
# ============================================================

def validate_environment(require_telegram=False):
    missing = []

    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")

    if not OPENROUTER_API_KEY:
        missing.append("OPENROUTER_API_KEY")

    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        missing.append("AIRTABLE_PERSONAL_ACCESS_TOKEN")

    if not AIRTABLE_BASE_ID:
        missing.append("AIRTABLE_BASE_ID")

    if require_telegram and not TELEGRAM_BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")

    if missing:
        raise RuntimeError(
            "Faltan variables de entorno obligatorias: "
            + ", ".join(missing)
        )


# ============================================================
# COMPRESOR DE PROMPTS
# ============================================================

def compress_prompt(prompt):
    if not prompt:
        return prompt

    original_length = len(prompt)

    prompt = prompt.replace("\r\n", "\n").replace("\r", "\n")

    parts = re.split(r"(```.*?```)", prompt, flags=re.DOTALL)

    processed_parts = []

    for part in parts:
        if part.startswith("```") and part.endswith("```"):
            lines = part.splitlines()

            cleaned_lines = []

            for line in lines:
                stripped = line.strip()

                if stripped.startswith("#") and not stripped.startswith("###"):
                    continue

                if stripped.startswith("//"):
                    continue

                cleaned_lines.append(line.rstrip())

            part = "\n".join(cleaned_lines)
            processed_parts.append(part)

        else:
            lines = part.splitlines()

            cleaned_lines = []

            for line in lines:
                line = re.sub(r"[ \t]+", " ", line).strip()

                if line:
                    cleaned_lines.append(line)

            part = "\n".join(cleaned_lines)
            processed_parts.append(part)

    prompt = "\n".join(processed_parts)

    prompt = re.sub(r"\n{3,}", "\n\n", prompt)
    prompt = prompt.strip()

    compressed_length = len(prompt)

    if original_length > compressed_length:
        saved = original_length - compressed_length
        percentage = (saved / original_length) * 100

        print(
            f"🗜️ Prompt comprimido: "
            f"{original_length} → {compressed_length} caracteres "
            f"(-{saved}, {percentage:.1f}%)"
        )

    return prompt


# ============================================================
# AIRTABLE — URL DE LA TABLA
# ============================================================

def get_airtable_url():
    return f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/Table%201"


# ============================================================
# AIRTABLE — HEADERS
# ============================================================

def get_airtable_headers():
    return {
        "Authorization": f"Bearer {AIRTABLE_PERSONAL_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


# ============================================================
# AIRTABLE — OBTENER HISTORIAL
# ============================================================

def get_airtable_history():
    url = get_airtable_url()
    headers = get_airtable_headers()

    request = urllib.request.Request(
        url,
        headers=headers,
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw_data = response.read().decode("utf-8")
            data = json.loads(raw_data)

            if isinstance(data, dict):
                records = data.get("records", [])

                if isinstance(records, list):
                    return records

                return []

            if isinstance(data, list):
                return data

            return []

    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")

        print(
            f"⚠️ Error HTTP Airtable {error.code}: "
            f"{body}"
        )

        return []

    except Exception as error:
        print(
            f"⚠️ Error obteniendo historial de Airtable: "
            f"{error}"
        )

        return []


# ============================================================
# AIRTABLE — OBTENER CAMPO
# ============================================================

def get_airtable_field(fields, field_name):
    if not isinstance(fields, dict):
        return ""

    if field_name in fields:
        return fields[field_name]

    capitalized = field_name.capitalize()

    if capitalized in fields:
        return fields[capitalized]

    titled = field_name.title()

    if titled in fields:
        return fields[titled]

    return ""


# ============================================================
# MEMORIA — CONDENSAR HISTORIAL
# ============================================================

def condense_history(history):
    if not history:
        return ""

    history_text_parts = []

    for record in history:
        if not isinstance(record, dict):
            continue

        fields = record.get("fields", record)

        if not isinstance(fields, dict):
            continue

        consulta = get_airtable_field(fields, "consulta")
        respuesta = get_airtable_field(fields, "respuesta")
        proveedor = get_airtable_field(fields, "proveedor")

        if consulta or respuesta:
            history_text_parts.append(
                f"Consulta: {consulta}\n"
                f"Respuesta: {respuesta}\n"
                f"Proveedor: {proveedor}"
            )

    history_text = "\n\n".join(history_text_parts)

    if not history_text:
        return ""

    if len(history_text) <= MEMORY_MAX_CHARS:
        return history_text

    condensation_prompt = f"""
Condensa el siguiente historial de conversaciones de un asistente personal.

Conserva únicamente la información útil para responder futuras consultas:
- preferencias permanentes
- decisiones tomadas
- proyectos activos
- datos importantes
- contexto técnico
- instrucciones relevantes

Elimina:
- redundancias
- conversaciones triviales
- explicaciones repetidas
- información temporal sin utilidad

Historial:

{history_text}

Devuelve únicamente una memoria condensada y útil.
"""

    condensation_prompt = compress_prompt(condensation_prompt)

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=condensation_prompt,
            config={
                "max_output_tokens": MEMORY_MAX_OUTPUT_TOKENS
            },
        )

        condensed = getattr(response, "text", None)

        if condensed:
            return condensed.strip()

    except Exception as error:
        print(
            f"⚠️ No se pudo condensar la memoria con Gemini: "
            f"{error}"
        )

    return history_text[-MEMORY_MAX_CHARS:]


# ============================================================
# PROMPT — MEMORIA + CONSULTA
# ============================================================

def build_prompt_with_memory(consulta, memory):
    if memory:
        return f"""
Eres Jarvis, un asistente personal.

Utiliza la siguiente memoria previa cuando sea relevante:

--- MEMORIA ---
{memory}
--- FIN MEMORIA ---

Consulta actual del usuario:

{consulta}

Responde de forma útil, clara y directa.
No inventes información.
"""

    return f"""
Eres Jarvis, un asistente personal.

Consulta actual del usuario:

{consulta}

Responde de forma útil, clara y directa.
No inventes información.
"""


# ============================================================
# GEMINI
# ============================================================

def ask_gemini(prompt):
    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config={
            "max_output_tokens": MAX_TOKENS
        },
    )

    content = getattr(response, "text", None)

    if not content:
        raise RuntimeError(
            "Gemini no devolvió contenido."
        )

    return content.strip()


# ============================================================
# OPENROUTER
# ============================================================

def ask_openrouter(prompt):
    client = OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1",
    )

    response = client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        max_tokens=MAX_TOKENS,
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenRouter no devolvió contenido."
        )

    return content.strip()


# ============================================================
# ROUTER DE JARVIS
# ============================================================

def ask_jarvis(prompt):
    gemini_error = None

    print("🤖 Intentando responder con Gemini...")

    try:
        response = ask_gemini(prompt)

        print("✅ Respuesta obtenida con Gemini.")

        return response, "Gemini"

    except Exception as error:
        gemini_error = error

        print(
            f"⚠️ Gemini falló: {error}"
        )

    print(
        "🔄 Intentando fallback mediante OpenRouter..."
    )

    try:
        response = ask_openrouter(prompt)

        print(
            "✅ Respuesta obtenida con OpenRouter."
        )

        return response, "OpenRouter"

    except Exception as openrouter_error:
        raise RuntimeError(
            "Fallaron ambos proveedores.\n\n"
            f"Gemini: {gemini_error}\n"
            f"OpenRouter: {openrouter_error}"
        )


# ============================================================
# AIRTABLE — GUARDAR CONSULTA
# ============================================================

def save_to_airtable(consulta, respuesta, proveedor):
    url = get_airtable_url()
    headers = get_airtable_headers()

    payload = {
        "fields": {
            "consulta": str(consulta),
            "respuesta": str(respuesta),
            "proveedor": str(proveedor),
        }
    }

    data = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            response.read()

        print(
            "💾 Consulta guardada en Airtable."
        )

        return True

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        print(
            f"⚠️ Error HTTP guardando en Airtable "
            f"{error.code}: {body}"
        )

        return False

    except Exception as error:
        print(
            f"⚠️ Error guardando en Airtable: "
            f"{error}"
        )

        return False


# ============================================================
# PROCESAR CONSULTA
# ============================================================

def process_jarvis_query(consulta):
    if not consulta or not consulta.strip():
        raise ValueError(
            "La consulta está vacía."
        )

    consulta = consulta.strip()

    print("📚 Recuperando memoria de Airtable...")

    history = get_airtable_history()

    print(
        f"📚 Registros recuperados: {len(history)}"
    )

    memory = condense_history(history)

    if memory:
        print(
            f"🧠 Memoria disponible: "
            f"{len(memory)} caracteres."
        )
    else:
        print("🧠 No hay memoria previa disponible.")

    prompt = build_prompt_with_memory(
        consulta,
        memory,
    )

    prompt = compress_prompt(prompt)

    print("🧠 Consultando proveedores LLM...")

    respuesta, proveedor = ask_jarvis(prompt)

    save_to_airtable(
        consulta,
        respuesta,
        proveedor,
    )

    return respuesta, proveedor


# ============================================================
# TELEGRAM — API
# ============================================================

def telegram_api_call(method, payload=None):
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN no está configurado."
        )

    url = (
        f"{TELEGRAM_API_URL}"
        f"{TELEGRAM_BOT_TOKEN}/"
        f"{method}"
    )

    data = None

    if payload is not None:
        data = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
    }

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=TELEGRAM_REQUEST_TIMEOUT,
        ) as response:
            raw_data = response.read().decode(
                "utf-8"
            )

            result = json.loads(raw_data)

            if not result.get("ok"):
                raise RuntimeError(
                    result.get(
                        "description",
                        "Error desconocido de Telegram.",
                    )
                )

            return result.get("result")

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"Telegram HTTP {error.code}: {body}"
        )


# ============================================================
# TELEGRAM — ENVIAR MENSAJE
# ============================================================

def telegram_send_message(chat_id, text):
    if not text:
        return

    max_length = 4000

    chunks = [
        text[i:i + max_length]
        for i in range(
            0,
            len(text),
            max_length,
        )
    ]

    for chunk in chunks:
        telegram_api_call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": chunk,
            },
        )


# ============================================================
# TELEGRAM — PROCESAR MENSAJE
# ============================================================

def process_telegram_message(message):
    if not isinstance(message, dict):
        return

    chat = message.get("chat", {})
    chat_id = chat.get("id")

    if chat_id is None:
        return

    if TELEGRAM_CHAT_ID:
        allowed_chat_id = str(
            TELEGRAM_CHAT_ID
        )

        if str(chat_id) != allowed_chat_id:
            print(
                f"⚠️ Mensaje ignorado del chat "
                f"{chat_id}."
            )

            return

    text = message.get("text", "")

    if not text:
        return

    text = text.strip()

    if text == "/start":
        telegram_send_message(
            chat_id,
            (
                "🤖 Jarvis está activo.\n\n"
                "Envíame una consulta y utilizaré "
                "Gemini con OpenRouter como fallback."
            ),
        )

        return

    if text == "/help":
        telegram_send_message(
            chat_id,
            (
                "🤖 Comandos disponibles:\n\n"
                "/start — Iniciar Jarvis\n"
                "/help — Mostrar ayuda\n\n"
                "También puedes enviar cualquier "
                "consulta directamente."
            ),
        )

        return

    print(
        f"📨 Consulta recibida de Telegram: "
        f"{text}"
    )

    telegram_send_message(
        chat_id,
        "⏳ Procesando tu consulta...",
    )

    try:
        respuesta, proveedor = process_jarvis_query(
            text
        )

        telegram_send_message(
            chat_id,
            (
                f"{respuesta}\n\n"
                f"🤖 Proveedor: {proveedor}"
            ),
        )

    except Exception as error:
        error_message = (
            "🚨 Error procesando la consulta.\n\n"
            f"{error}"
        )

        print(error_message)

        telegram_send_message(
            chat_id,
            error_message,
        )


# ============================================================
# TELEGRAM — BOT LONG POLLING
# ============================================================

def run_telegram_bot():
    validate_environment(
        require_telegram=True
    )

    print("🤖 Iniciando bot de Telegram...")

    bot_info = telegram_api_call(
        "getMe"
    )

    if bot_info:
        username = bot_info.get(
            "username",
            "desconocido",
        )

        print(
            f"✅ Bot conectado: @{username}"
        )

    offset = None

    while True:
        payload = {
            "timeout": TELEGRAM_POLL_TIMEOUT,
        }

        if offset is not None:
            payload["offset"] = offset

        try:
            updates = telegram_api_call(
                "getUpdates",
                payload,
            )

            if not updates:
                continue

            for update in updates:
                update_id = update.get(
                    "update_id"
                )

                if update_id is not None:
                    offset = update_id + 1

                message = update.get("message")

                if message:
                    process_telegram_message(
                        message
                    )

        except KeyboardInterrupt:
            print(
                "\n🛑 Bot de Telegram detenido."
            )

            break

        except Exception as error:
            print(
                f"⚠️ Error en polling de Telegram: "
                f"{error}"
            )

            time.sleep(5)


# ============================================================
# MAIN
# ============================================================

def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == "--telegram-bot":
            run_telegram_bot()
            return

    validate_environment()

    if len(sys.argv) < 2:
        print(
            "Uso:\n"
            '  python jarvis.py "Tu consulta"\n'
            "  python jarvis.py --telegram-bot"
        )

        sys.exit(1)

    consulta = " ".join(
        sys.argv[1:]
    ).strip()

    if not consulta:
        print(
            "❌ La consulta está vacía."
        )

        sys.exit(1)

    try:
        respuesta, proveedor = process_jarvis_query(
            consulta
        )

        print("\n" + "=" * 60)
        print("🤖 JARVIS")
        print("=" * 60)
        print(respuesta)
        print("=" * 60)
        print(
            f"Proveedor utilizado: {proveedor}"
        )

    except Exception as error:
        print(
            "\n🚨 ERROR DE JARVIS"
        )

        print(error)

        sys.exit(1)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
