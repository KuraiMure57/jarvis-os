import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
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

AIRTABLE_PERSONAL_ACCESS_TOKEN = os.getenv(
    "AIRTABLE_PERSONAL_ACCESS_TOKEN"
)
AIRTABLE_BASE_ID = os.getenv(
    "AIRTABLE_BASE_ID"
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

GEMINI_MODEL = "gemini-3.8-flash"
OPENROUTER_MODEL = "meta-llama/llama-3-8b-instruct:free"

MAX_TOKENS = 1024
MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256

AIRTABLE_TABLE = "Jarvis"

TELEGRAM_API_URL = (
    "https://api.telegram.org/bot"
)

TELEGRAM_POLL_TIMEOUT = 30
TELEGRAM_REQUEST_TIMEOUT = 60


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
        print(
            "ERROR: Faltan las siguientes variables de entorno:"
        )

        for variable in missing:
            print(f"  - {variable}")

        sys.exit(1)


# ============================================================
# COMPRESIÓN DE PROMPTS — HEADROOM
# ============================================================

def compress_prompt(prompt):
    if not prompt:
        return ""

    original_length = len(prompt)

    prompt = prompt.replace("\r\n", "\n")
    prompt = prompt.replace("\r", "\n")

    parts = re.split(r"(```.*?```)", prompt, flags=re.DOTALL)

    compressed_parts = []

    for part in parts:
        if part.startswith("```") and part.endswith("```"):
            lines = part.split("\n")

            cleaned_lines = []

            for line in lines:
                stripped = line.strip()

                if stripped.startswith("#") or stripped.startswith("//"):
                    continue

                cleaned_lines.append(line.rstrip())

            compressed_parts.append(
                "\n".join(cleaned_lines)
            )

        else:
            lines = part.split("\n")
            cleaned_lines = []

            for line in lines:
                line = re.sub(
                    r"[ \t]+",
                    " ",
                    line.strip()
                )

                if line:
                    cleaned_lines.append(line)

            compressed_parts.append(
                "\n".join(cleaned_lines)
            )

    compressed = "\n".join(compressed_parts)

    compressed = re.sub(
        r"\n{3,}",
        "\n\n",
        compressed
    )

    compressed = compressed.strip()

    compressed_length = len(compressed)

    if original_length > 0:
        savings = (
            (original_length - compressed_length)
            / original_length
        ) * 100

        print(
            "Headroom: "
            f"{original_length} -> "
            f"{compressed_length} caracteres "
            f"({savings:.1f}% ahorrado)"
        )

    return compressed


# ============================================================
# AIRTABLE — LECTURA DEL HISTORIAL
# ============================================================

def get_airtable_history():
    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        return []

    if not AIRTABLE_BASE_ID:
        return []

    url = (
        f"https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/"
        f"{urllib.parse.quote(AIRTABLE_TABLE)}"
    )

    params = urllib.parse.urlencode({
        "pageSize": 10
    })

    url = f"{url}?{params}"

    request = urllib.request.Request(
        url,
        method="GET",
        headers={
            "Authorization": (
                "Bearer "
                f"{AIRTABLE_PERSONAL_ACCESS_TOKEN}"
            ),
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:
            data = response.read().decode("utf-8")

        return json.loads(data).get(
            "records",
            []
        )

    except Exception as exc:
        print(
            "WARNING: No se pudo leer Airtable: "
            f"{exc}"
        )
        return []


# ============================================================
# MEMORIA CONDENSADA
# ============================================================

def condense_history(history_records):
    if not history_records:
        return ""

    history_parts = []

    for record in history_records:
        fields = record.get("fields", {})

        consulta = str(
            fields.get("Consulta", "")
        ).strip()

        respuesta = str(
            fields.get("Respuesta", "")
        ).strip()

        proveedor = str(
            fields.get("Proveedor", "")
        ).strip()

        if not consulta and not respuesta:
            continue

        history_parts.append(
            f"Consulta: {consulta}\n"
            f"Respuesta: {respuesta}\n"
            f"Proveedor: {proveedor}"
        )

    history = "\n\n".join(history_parts)

    if len(history) <= MEMORY_MAX_CHARS:
        return history

    condensation_prompt = (
        "Resume el siguiente historial de conversación "
        "manteniendo únicamente los datos técnicos, "
        "enlaces y decisiones clave en menos de 5 líneas.\n\n"
        f"{history}"
    )

    try:
        client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=condensation_prompt,
            config={
                "max_output_tokens":
                    MEMORY_MAX_OUTPUT_TOKENS
            }
        )

        condensed = (
            response.text
            if response and response.text
            else ""
        )

        if condensed:
            return condensed.strip()

    except Exception as exc:
        print(
            "WARNING: No se pudo condensar la memoria: "
            f"{exc}"
        )

    return history[-MEMORY_MAX_CHARS:]


# ============================================================
# CONSTRUCCIÓN DEL PROMPT CON MEMORIA
# ============================================================

def build_prompt_with_memory(
    consulta,
    memoria
):
    if not memoria:
        return consulta

    return (
        "MEMORIA PREVIA DE JARVIS:\n"
        "Utiliza esta memoria únicamente como contexto. "
        "No inventes información que no aparezca en ella.\n\n"
        f"{memoria}\n\n"
        "--- NUEVA CONSULTA DEL USUARIO ---\n"
        f"{consulta}"
    )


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
        }
    )

    if not response or not response.text:
        raise RuntimeError(
            "Gemini no devolvió contenido."
        )

    return response.text.strip()


# ============================================================
# OPENROUTER
# ============================================================

def ask_openrouter(prompt):
    client = OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1"
    )

    response = client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        max_tokens=MAX_TOKENS
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenRouter no devolvió contenido."
        )

    return content.strip()


# ============================================================
# ROUTER PRINCIPAL
# ============================================================

def ask_jarvis(prompt):
    try:
        print("Jarvis: utilizando Gemini...")

        response = ask_gemini(prompt)

        return response, "Gemini"

    except Exception as gemini_error:
        print(
            "WARNING: Gemini falló. "
            "Activando fallback OpenRouter..."
        )
        print(
            f"Detalle Gemini: {gemini_error}"
        )

        try:
            response = ask_openrouter(prompt)

            return (
                response,
                "Llama (OpenRouter)"
            )

        except Exception as openrouter_error:
            raise RuntimeError(
                "Fallaron Gemini y OpenRouter.\n"
                f"Gemini: {gemini_error}\n"
                f"OpenRouter: {openrouter_error}"
            )


# ============================================================
# AIRTABLE — GUARDADO
# ============================================================

def save_to_airtable(
    consulta,
    respuesta,
    proveedor
):
    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        print(
            "WARNING: AIRTABLE_PERSONAL_ACCESS_TOKEN "
            "no está configurado."
        )
        return False

    if not AIRTABLE_BASE_ID:
        print(
            "WARNING: AIRTABLE_BASE_ID "
            "no está configurado."
        )
        return False

    url = (
        f"https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/"
        f"{urllib.parse.quote(AIRTABLE_TABLE)}"
    )

    payload = {
        "fields": {
            "Consulta": str(consulta),
            "Respuesta": str(respuesta),
            "Proveedor": str(proveedor),
        }
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": (
                "Bearer "
                f"{AIRTABLE_PERSONAL_ACCESS_TOKEN}"
            ),
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:
            response.read()

        print("Airtable: registro guardado.")
        return True

    except Exception as exc:
        print(
            "WARNING: No se pudo guardar en Airtable: "
            f"{exc}"
        )
        return False


# ============================================================
# PROCESAMIENTO CENTRAL DE JARVIS
# ============================================================

def process_jarvis_query(consulta):
    consulta = str(consulta).strip()

    if not consulta:
        raise ValueError(
            "La consulta está vacía."
        )

    print(
        "\n=================================================="
    )
    print("JARVIS — NUEVA CONSULTA")
    print(
        "=================================================="
    )

    history = get_airtable_history()

    memoria = condense_history(
        history
    )

    prompt = build_prompt_with_memory(
        consulta,
        memoria
    )

    prompt = compress_prompt(
        prompt
    )

    respuesta, proveedor = ask_jarvis(
        prompt
    )

    save_to_airtable(
        consulta,
        respuesta,
        proveedor
    )

    return respuesta, proveedor


# ============================================================
# TELEGRAM — API HTTP NATIVA
# ============================================================

def telegram_api_call(
    method,
    payload=None
):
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

    headers = {
        "Content-Type": "application/json"
    }

    if payload is not None:
        data = json.dumps(
            payload
        ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers=headers,
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=TELEGRAM_REQUEST_TIMEOUT
        ) as response:
            raw = response.read().decode(
                "utf-8"
            )

        result = json.loads(raw)

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode(
            "utf-8",
            errors="replace"
        )

        raise RuntimeError(
            "Telegram API HTTP error "
            f"{exc.code}: {error_body}"
        ) from exc

    except Exception as exc:
        raise RuntimeError(
            f"Error comunicando con Telegram: {exc}"
        ) from exc

    if not result.get("ok"):
        raise RuntimeError(
            "Telegram API devolvió un error: "
            f"{result}"
        )

    return result.get("result")


# ============================================================
# TELEGRAM — ENVÍO DE MENSAJES
# ============================================================

def telegram_send_message(
    chat_id,
    text
):
    if not text:
        return

    text = str(text)

    # Telegram limita los mensajes a 4096 caracteres.
    chunks = [
        text[i:i + 4000]
        for i in range(
            0,
            len(text),
            4000
        )
    ]

    for chunk in chunks:
        telegram_api_call(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": chunk,
            }
        )


# ============================================================
# TELEGRAM — PROCESAMIENTO DE MENSAJE
# ============================================================

def process_telegram_message(message):
    if not message:
        return

    chat = message.get("chat", {})
    chat_id = chat.get("id")

    if chat_id is None:
        return

    user = message.get("from", {})
    username = user.get("username")

    text = message.get("text")

    if not text:
        telegram_send_message(
            chat_id,
            (
                "Jarvis actualmente acepta "
                "mensajes de texto y enlaces de vídeo "
                "enviados como texto."
            )
        )
        return

    text = text.strip()

    if not text:
        return

    if text.startswith("/start"):
        telegram_send_message(
            chat_id,
            (
                "🤖 Jarvis OS activo.\n\n"
                "Envíame una consulta, un enlace de "
                "YouTube/Twitch o cualquier texto que "
                "quieras procesar."
            )
        )
        return

    if text.startswith("/help"):
        telegram_send_message(
            chat_id,
            (
                "Comandos disponibles:\n\n"
                "/start — Iniciar Jarvis\n"
                "/help — Mostrar esta ayuda\n\n"
                "También puedes enviar directamente "
                "una consulta o un enlace de vídeo."
            )
        )
        return

    print(
        "Telegram: mensaje recibido"
        + (
            f" de @{username}"
            if username
            else ""
        )
    )

    try:
        telegram_send_message(
            chat_id,
            "⏳ Jarvis está procesando tu consulta..."
        )

        respuesta, proveedor = process_jarvis_query(
            text
        )

        telegram_response = (
            "🤖 JARVIS OS\n\n"
            f"{respuesta}\n\n"
            f"Proveedor: {proveedor}"
        )

        telegram_send_message(
            chat_id,
            telegram_response
        )

    except Exception as exc:
        print(
            "ERROR procesando mensaje de Telegram: "
            f"{exc}"
        )

        try:
            telegram_send_message(
                chat_id,
                (
                    "❌ Jarvis no pudo procesar "
                    "la consulta.\n\n"
                    f"Error: {exc}"
                )
            )

        except Exception as telegram_error:
            print(
                "ERROR enviando error a Telegram: "
                f"{telegram_error}"
            )


# ============================================================
# TELEGRAM — POLLING
# ============================================================

def run_telegram_bot():
    validate_environment(
        require_telegram=True
    )

    print(
        "=================================================="
    )
    print("JARVIS OS — TELEGRAM BOT")
    print(
        "=================================================="
    )

    print("Comprobando conexión con Telegram...")

    bot_info = telegram_api_call(
        "getMe"
    )

    if bot_info:
        print(
            "Bot conectado: "
            f"@{bot_info.get('username', 'desconocido')}"
        )

    offset = None

    print(
        "Bot escuchando mensajes..."
    )

    while True:
        try:
            payload = {
                "timeout": TELEGRAM_POLL_TIMEOUT,
                "allowed_updates": [
                    "message"
                ],
            }

            if offset is not None:
                payload["offset"] = offset

            updates = telegram_api_call(
                "getUpdates",
                payload
            )

            if not updates:
                continue

            for update in updates:
                update_id = update.get(
                    "update_id"
                )

                if update_id is not None:
                    offset = update_id + 1

                message = update.get(
                    "message"
                )

                if message:
                    process_telegram_message(
                        message
                    )

        except KeyboardInterrupt:
            print(
                "\nTelegram: bot detenido."
            )
            break

        except Exception as exc:
            print(
                "WARNING: Error en polling de Telegram: "
                f"{exc}"
            )

            time.sleep(5)


# ============================================================
# EJECUCIÓN PRINCIPAL
# ============================================================

def main():
    if (
        len(sys.argv) > 1
        and sys.argv[1] == "--telegram-bot"
    ):
        run_telegram_bot()
        return

    validate_environment()

    if len(sys.argv) < 2:
        print(
            "Uso:"
        )
        print(
            '  python jarvis.py "Tu consulta"'
        )
        print()
        print(
            "Para iniciar el bot de Telegram:"
        )
        print(
            "  python jarvis.py --telegram-bot"
        )
        sys.exit(1)

    user_query = " ".join(
        sys.argv[1:]
    ).strip()

    respuesta, proveedor = process_jarvis_query(
        user_query
    )

    print(
        "\n=================================================="
    )
    print("RESPUESTA DE JARVIS")
    print(
        "=================================================="
    )
    print(respuesta)
    print(
        f"\nProveedor: {proveedor}"
    )


if __name__ == "__main__":
    main()
