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

GEMINI_MODEL = "gemini-3.8-flash"
OPENROUTER_MODEL = "openrouter/free"

MAX_TOKENS = 4096
MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256

AIRTABLE_TABLE = "Table 1"

TELEGRAM_POLL_TIMEOUT = 30
TELEGRAM_REQUEST_TIMEOUT = 60
TELEGRAM_API_URL = "https://api.telegram.org/bot"

DEFAULT_ASSISTANT_NAME = "Kurara"

IDENTITY_DIRECTIVE_MARKER = "__KURARA_IDENTITY__"


# ============================================================
# VARIABLES DE ENTORNO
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

TELEGRAM_BOT_TOKEN = os.getenv(
    "TELEGRAM_BOT_TOKEN"
)
TELEGRAM_CHAT_ID = os.getenv(
    "TELEGRAM_CHAT_ID"
)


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
        missing.append(
            "AIRTABLE_PERSONAL_ACCESS_TOKEN"
        )

    if not AIRTABLE_BASE_ID:
        missing.append("AIRTABLE_BASE_ID")

    if require_telegram:
        if not TELEGRAM_BOT_TOKEN:
            missing.append("TELEGRAM_BOT_TOKEN")

        if not TELEGRAM_CHAT_ID:
            missing.append("TELEGRAM_CHAT_ID")

    if missing:
        raise RuntimeError(
            "Faltan variables de entorno obligatorias: "
            + ", ".join(missing)
        )


# ============================================================
# COMPRESOR HEADROOM
# ============================================================

def compress_prompt(prompt):
    if not prompt:
        return ""

    original_length = len(prompt)

    text = str(prompt).strip()

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text
    )

    text = text.strip()

    compressed_length = len(text)

    reduction = original_length - compressed_length

    percentage = (
        (reduction / original_length) * 100
        if original_length
        else 0
    )

    print(
        "🗜️ Prompt comprimido: "
        f"{original_length} → "
        f"{compressed_length} caracteres "
        f"(-{reduction}, {percentage:.1f}%)"
    )

    return text


# ============================================================
# AIRTABLE
# ============================================================

def get_airtable_url():
    return (
        f"https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/Table%201"
    )


def get_airtable_headers():
    return {
        "Authorization": (
            f"Bearer {AIRTABLE_PERSONAL_ACCESS_TOKEN}"
        ),
        "Content-Type": "application/json",
    }


def get_airtable_history():
    url = get_airtable_url()
    headers = get_airtable_headers()

    request = urllib.request.Request(
        url,
        headers=headers,
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            data = json.loads(
                response.read().decode("utf-8")
            )

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Airtable al recuperar "
            f"memoria: {error.code} - {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión con Airtable al "
            f"recuperar memoria: {error}"
        ) from error

    records = data.get("records", [])

    print(
        f"📚 Registros recuperados: {len(records)}"
    )

    return records


def get_airtable_field(fields, field_name):
    value = fields.get(field_name)

    if value is None:
        return ""

    if isinstance(value, list):
        return ", ".join(
            str(item)
            for item in value
        )

    return str(value)


# ============================================================
# IDENTIDAD DINÁMICA
# ============================================================

def normalize_assistant_name(name):
    if not name:
        return None

    name = str(name).strip()

    name = re.sub(
        r"\s+",
        " ",
        name,
    )

    name = name.strip(
        " \t\r\n.,;:!?\"'“”‘’()[]{}"
    )

    if not name:
        return None

    if len(name) > 40:
        return None

    if not re.fullmatch(
        r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 _-]*",
        name,
    ):
        return None

    return name


def detect_name_change(prompt):
    if not prompt:
        return None

    text = str(prompt).strip()

    patterns = [
        r"\bcambia\s+tu\s+nombre\s+a\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 _-]{0,39}?)(?:\s*[.!?,;:]|$)",
        r"\bahora\s+te\s+llamas\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 _-]{0,39}?)(?:\s*[.!?,;:]|$)",
        r"\bll[aá]mate\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 _-]{0,39}?)(?:\s*[.!?,;:]|$)",
    ]

    for pattern in patterns:
        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE,
        )

        if match:
            candidate = normalize_assistant_name(
                match.group(1)
            )

            if candidate:
                return candidate

    return None


def get_latest_assistant_name(history):
    latest_name = DEFAULT_ASSISTANT_NAME

    for record in history:
        fields = record.get("fields", {})

        consulta = get_airtable_field(
            fields,
            "consulta",
        )

        respuesta = get_airtable_field(
            fields,
            "respuesta",
        )

        if consulta.strip() == IDENTITY_DIRECTIVE_MARKER:
            candidate = normalize_assistant_name(
                respuesta
            )

            if candidate:
                latest_name = candidate

    return latest_name


def build_system_prompt(assistant_name):
    assistant_name = (
        normalize_assistant_name(assistant_name)
        or DEFAULT_ASSISTANT_NAME
    )

    return (
        f'Tu nombre oficial es {assistant_name}. '
        f'Eres el núcleo inteligente de {assistant_name} OS. '
        "Nunca te llames Jarvis ni saludes de forma decorativa, "
        "ve directo al grano y mantén esta identidad en todas "
        "tus respuestas."
    )


def save_identity_directive(assistant_name):
    assistant_name = normalize_assistant_name(
        assistant_name
    )

    if not assistant_name:
        return

    url = get_airtable_url()
    headers = get_airtable_headers()

    payload = {
        "fields": {
            "consulta": IDENTITY_DIRECTIVE_MARKER,
            "respuesta": assistant_name,
            "proveedor": "system",
        }
    }

    data = json.dumps(payload).encode("utf-8")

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
            "🧠 Identidad actualizada: "
            f"{assistant_name}"
        )

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Airtable al guardar "
            f"la identidad: {error.code} - {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión con Airtable al "
            f"guardar la identidad: {error}"
        ) from error


# ============================================================
# CONDENSACIÓN DE MEMORIA
# ============================================================

def condense_history(history):
    if not history:
        return ""

    relevant_entries = []

    for record in history:
        fields = record.get("fields", {})

        consulta = get_airtable_field(
            fields,
            "consulta",
        )

        respuesta = get_airtable_field(
            fields,
            "respuesta",
        )

        proveedor = get_airtable_field(
            fields,
            "proveedor",
        )

        if consulta == IDENTITY_DIRECTIVE_MARKER:
            continue

        if not consulta and not respuesta:
            continue

        relevant_entries.append(
            {
                "consulta": consulta,
                "respuesta": respuesta,
                "proveedor": proveedor,
            }
        )

    if not relevant_entries:
        return ""

    memory_parts = []

    for entry in relevant_entries:
        consulta = entry["consulta"]
        respuesta = entry["respuesta"]

        memory_parts.append(
            f"Usuario: {consulta}\n"
            f"Asistente: {respuesta}"
        )

    memory = "\n\n".join(memory_parts)

    if len(memory) <= MEMORY_MAX_CHARS:
        return memory

    print(
        "🧠 Memoria excede el límite de "
        f"{MEMORY_MAX_CHARS} caracteres."
    )

    try:
        memory_prompt = (
            "Condensa la siguiente memoria de "
            "conversación conservando únicamente "
            "la información útil para responder "
            "consultas futuras. "
            "No inventes información.\n\n"
            f"{memory}"
        )

        compressed_memory = ask_gemini(
            memory_prompt,
            system_prompt=(
                "Condensa memoria de forma precisa, "
                "sin inventar datos y manteniendo "
                "preferencias y contexto importantes."
            ),
        )

        if compressed_memory:
            return compressed_memory[
                :MEMORY_MAX_CHARS
            ]

    except Exception as error:
        print(
            "⚠️ No se pudo condensar la memoria: "
            f"{error}"
        )

    return memory[
        -MEMORY_MAX_CHARS:
    ]


# ============================================================
# CONSTRUCCIÓN DEL PROMPT
# ============================================================

def build_prompt_with_memory(
    consulta,
    memory,
    system_prompt=None,
):
    if system_prompt is None:
        system_prompt = build_system_prompt(
            DEFAULT_ASSISTANT_NAME
        )

    parts = [
        system_prompt,
        "",
        "Memoria relevante:",
        memory if memory else "(sin memoria relevante)",
        "",
        "Consulta actual del usuario:",
        consulta,
    ]

    return "\n".join(parts)


# ============================================================
# GEMINI
# ============================================================

def ask_gemini(prompt, system_prompt=None):
    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    if system_prompt:
        contents = [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            system_prompt
                            + "\n\n"
                            + prompt
                        )
                    }
                ],
            }
        ]
    else:
        contents = prompt

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config={
            "max_output_tokens": MAX_TOKENS,
        },
    )

    content = getattr(
        response,
        "text",
        None,
    )

    if not content:
        raise RuntimeError(
            "Gemini no devolvió contenido."
        )

    return content.strip()


# ============================================================
# OPENROUTER
# ============================================================

def ask_openrouter(
    prompt,
    system_prompt=None,
):
    client = OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1",
    )

    messages = []

    if system_prompt:
        messages.append(
            {
                "role": "system",
                "content": system_prompt,
            }
        )

    messages.append(
        {
            "role": "user",
            "content": prompt,
        }
    )

    response = client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=messages,
        max_tokens=MAX_TOKENS,
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenRouter no devolvió contenido."
        )

    return content.strip()


# ============================================================
# ROUTER DE MODELOS
# ============================================================

def ask_jarvis(
    prompt,
    system_prompt=None,
):
    print(
        "🤖 Intentando responder con Gemini..."
    )

    gemini_error = None

    try:
        return (
            ask_gemini(
                prompt,
                system_prompt=system_prompt,
            ),
            "Gemini",
        )

    except Exception as error:
        gemini_error = error

        print(
            "⚠️ Gemini falló: "
            f"{error}"
        )

    print(
        "🔄 Intentando fallback mediante OpenRouter..."
    )

    openrouter_error = None

    try:
        return (
            ask_openrouter(
                prompt,
                system_prompt=system_prompt,
            ),
            "OpenRouter",
        )

    except Exception as error:
        openrouter_error = error

        print(
            "⚠️ OpenRouter falló: "
            f"{error}"
        )

    raise RuntimeError(
        "Fallaron ambos proveedores.\n\n"
        f"Gemini: {gemini_error}\n"
        f"OpenRouter: {openrouter_error}"
    )


# ============================================================
# GUARDADO EN AIRTABLE
# ============================================================

def save_to_airtable(
    consulta,
    respuesta,
    proveedor,
):
    url = get_airtable_url()
    headers = get_airtable_headers()

    payload = {
        "fields": {
            "consulta": str(consulta),
            "respuesta": str(respuesta),
            "proveedor": str(proveedor),
        }
    }

    data = json.dumps(payload).encode(
        "utf-8"
    )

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
            "💾 Respuesta guardada en Airtable."
        )

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Airtable al guardar "
            f"la respuesta: {error.code} - {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión con Airtable al "
            f"guardar la respuesta: {error}"
        ) from error


# ============================================================
# PROCESAMIENTO PRINCIPAL
# ============================================================

def process_jarvis_query(consulta):
    # ========================================================
    # SYSTEM PROMPT OBLIGATORIO
    # ========================================================

    assistant_name = DEFAULT_ASSISTANT_NAME

    system_prompt = build_system_prompt(
        assistant_name
    )

    # ========================================================
    # DETECCIÓN DE CAMBIO DE IDENTIDAD
    # ========================================================

    requested_name = detect_name_change(
        consulta
    )

    # ========================================================
    # MEMORIA DE AIRTABLE
    # ========================================================

    print(
        "📚 Recuperando memoria de Airtable..."
    )

    history = get_airtable_history()

    stored_name = get_latest_assistant_name(
        history
    )

    if stored_name:
        assistant_name = stored_name

    # ========================================================
    # ACTUALIZACIÓN DINÁMICA DE IDENTIDAD
    # ========================================================

    if requested_name:
        assistant_name = requested_name

        system_prompt = build_system_prompt(
            assistant_name
        )

        save_identity_directive(
            assistant_name
        )

        history.append(
            {
                "fields": {
                    "consulta": (
                        IDENTITY_DIRECTIVE_MARKER
                    ),
                    "respuesta": assistant_name,
                    "proveedor": "system",
                }
            }
        )

        print(
            "🔄 Nueva identidad establecida: "
            f"{assistant_name}"
        )

    else:
        system_prompt = build_system_prompt(
            assistant_name
        )

    # ========================================================
    # MEMORIA
    # ========================================================

    memory = condense_history(
        history
    )

    print(
        "🧠 Memoria disponible: "
        f"{len(memory)} caracteres."
    )

    # ========================================================
    # PROMPT FINAL
    # ========================================================

    prompt = build_prompt_with_memory(
        consulta,
        memory,
        system_prompt=system_prompt,
    )

    prompt = compress_prompt(
        prompt
    )

    # ========================================================
    # CONSULTA A LOS PROVEEDORES
    # ========================================================

    print(
        "🧠 Consultando proveedores LLM..."
    )

    respuesta, proveedor = ask_jarvis(
        prompt,
        system_prompt=system_prompt,
    )

    # ========================================================
    # PERSISTENCIA
    # ========================================================

    save_to_airtable(
        consulta,
        respuesta,
        proveedor,
    )

    return respuesta, proveedor


# ============================================================
# TELEGRAM API
# ============================================================

def telegram_api_call(
    method,
    payload=None,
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

    payload = payload or {}

    data = json.dumps(
        payload
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=TELEGRAM_REQUEST_TIMEOUT,
        ) as response:
            raw = response.read().decode(
                "utf-8"
            )

        result = json.loads(raw)

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Telegram: "
            f"{error.code} - {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión con Telegram: "
            f"{error}"
        ) from error

    if not result.get("ok"):
        raise RuntimeError(
            "Telegram API devolvió un error: "
            f"{result}"
        )

    return result.get("result")


def telegram_send_message(
    chat_id,
    text,
):
    if not text:
        return

    text = str(text)

    max_length = 4000

    chunks = [
        text[index:index + max_length]
        for index in range(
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
# PROCESAMIENTO DE MENSAJES TELEGRAM
# ============================================================

def process_telegram_message(message):
    if not message:
        return

    chat = message.get("chat", {})
    chat_id = chat.get("id")

    if chat_id is None:
        return

    if (
        TELEGRAM_CHAT_ID
        and str(chat_id) != str(TELEGRAM_CHAT_ID)
    ):
        print(
            "⚠️ Mensaje de Telegram ignorado: "
            "chat no autorizado."
        )
        return

    text = message.get(
        "text",
        "",
    ).strip()

    if not text:
        return

    if text == "/start":
        telegram_send_message(
            chat_id,
            (
                "Conexión establecida. "
                "Envíame una consulta."
            ),
        )
        return

    if text == "/help":
        telegram_send_message(
            chat_id,
            (
                "Envíame cualquier consulta y "
                "la procesaré mediante el sistema "
                "de IA."
            ),
        )
        return

    try:
        respuesta, proveedor = (
            process_jarvis_query(text)
        )

        telegram_send_message(
            chat_id,
            (
                f"{respuesta}\n\n"
                f"Proveedor: {proveedor}"
            ),
        )

    except Exception as error:
        print(
            "🚨 ERROR PROCESANDO TELEGRAM:"
        )
        print(error)

        telegram_send_message(
            chat_id,
            (
                "🚨 Error de procesamiento:\n\n"
                f"{error}"
            ),
        )


# ============================================================
# BOT DE TELEGRAM
# ============================================================

def run_telegram_bot():
    validate_environment(
        require_telegram=True
    )

    print(
        "🤖 Bot de Telegram iniciado."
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

                message = update.get(
                    "message"
                )

                if message:
                    process_telegram_message(
                        message
                    )

        except KeyboardInterrupt:
            print(
                "\n🛑 Bot detenido."
            )
            break

        except Exception as error:
            print(
                "⚠️ Error en el ciclo de "
                f"Telegram: {error}"
            )

            time.sleep(5)


# ============================================================
# MAIN
# ============================================================

def main():
    if (
        len(sys.argv) > 1
        and sys.argv[1] == "--telegram-bot"
    ):
        run_telegram_bot()
        return

    validate_environment()

    if len(sys.argv) > 1:
        consulta = " ".join(
            sys.argv[1:]
        ).strip()

    else:
        consulta = input(
            "Tú: "
        ).strip()

    if not consulta:
        print(
            "No se recibió ninguna consulta."
        )
        return

    try:
        respuesta, proveedor = (
            process_jarvis_query(
                consulta
            )
        )

        print(
            "\n"
            + respuesta
        )

        print(
            f"\nProveedor: {proveedor}"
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
