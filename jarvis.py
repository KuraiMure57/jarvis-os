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
# CONFIGURACIÓN GENERAL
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
    required = {
        "GEMINI_API_KEY": GEMINI_API_KEY,
        "OPENROUTER_API_KEY": OPENROUTER_API_KEY,
        "AIRTABLE_PERSONAL_ACCESS_TOKEN": (
            AIRTABLE_PERSONAL_ACCESS_TOKEN
        ),
        "AIRTABLE_BASE_ID": AIRTABLE_BASE_ID,
    }

    if require_telegram:
        required.update(
            {
                "TELEGRAM_BOT_TOKEN": TELEGRAM_BOT_TOKEN,
                "TELEGRAM_CHAT_ID": TELEGRAM_CHAT_ID,
            }
        )

    missing = [
        name
        for name, value in required.items()
        if not value
    ]

    if missing:
        raise RuntimeError(
            "Faltan variables de entorno obligatorias: "
            + ", ".join(missing)
        )


# ============================================================
# COMPRESOR HEADROOM
# ============================================================

def compress_prompt(prompt):
    prompt = str(prompt).strip()

    if not prompt:
        return ""

    max_chars = 12000

    if len(prompt) <= max_chars:
        return prompt

    half = max_chars // 2

    return (
        prompt[:half]
        + "\n\n[CONTENIDO INTERMEDIO COMPRIMIDO POR HEADROOM]\n\n"
        + prompt[-half:]
    )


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
            data = response.read().decode("utf-8")
            payload = json.loads(data)

        return payload.get("records", [])

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Airtable "
            f"({error.code}): {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Error de conexión con Airtable: {error}"
        ) from error


def get_airtable_field(fields, field_name):
    if not isinstance(fields, dict):
        return ""

    value = fields.get(field_name, "")

    if value is None:
        return ""

    return str(value)


# ============================================================
# IDENTIDAD DINÁMICA
# ============================================================

def normalize_assistant_name(name):
    name = str(name).strip()

    name = re.sub(
        r"\s+",
        " ",
        name,
    )

    name = name.strip(
        " \t\r\n.,!?¡¿:\"'`"
    )

    if not name:
        return DEFAULT_ASSISTANT_NAME

    return name[:80]


def detect_name_change(prompt):
    patterns = [
        r"^\s*cambia\s+tu\s+nombre\s+a\s+(.+?)\s*$",
        r"^\s*ahora\s+te\s+llamas\s+(.+?)\s*$",
        r"^\s*ll[aá]mate\s+(.+?)\s*$",
    ]

    for pattern in patterns:
        match = re.match(
            pattern,
            str(prompt),
            flags=re.IGNORECASE,
        )

        if match:
            return normalize_assistant_name(
                match.group(1)
            )

    return None


def get_latest_assistant_name(history):
    latest_name = DEFAULT_ASSISTANT_NAME

    for record in history:
        fields = record.get("fields", {})

        consulta = get_airtable_field(
            fields,
            "consulta",
        )

        if consulta == IDENTITY_DIRECTIVE_MARKER:
            candidate = get_airtable_field(
                fields,
                "respuesta",
            )

            if candidate:
                latest_name = normalize_assistant_name(
                    candidate
                )

    return latest_name


def build_system_prompt(assistant_name):
    assistant_name = normalize_assistant_name(
        assistant_name
    )

    return (
        f"Tu nombre oficial es {assistant_name}. "
        f"Eres el núcleo inteligente de Kurara OS. "
        f"Nunca te llames Jarvis ni saludes de forma "
        f"decorativa, ve directo al grano y mantén "
        f"esta identidad en todas tus respuestas."
    )


def save_identity_directive(assistant_name):
    assistant_name = normalize_assistant_name(
        assistant_name
    )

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

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP guardando identidad en Airtable "
            f"({error.code}): {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión guardando identidad "
            f"en Airtable: {error}"
        ) from error


# ============================================================
# MEMORIA
# ============================================================

def condense_history(history):
    if not history:
        return ""

    relevant_records = []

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

        if (
            not consulta
            or consulta == IDENTITY_DIRECTIVE_MARKER
        ):
            continue

        relevant_records.append(
            {
                "consulta": consulta,
                "respuesta": respuesta,
                "proveedor": proveedor,
            }
        )

    if not relevant_records:
        return ""

    recent = relevant_records[-20:]

    parts = []

    for item in recent:
        consulta = item["consulta"]
        respuesta = item["respuesta"]

        parts.append(
            "Usuario: "
            + consulta
            + "\n"
            "Kurara OS: "
            + respuesta
        )

    memory = "\n\n".join(parts)

    if len(memory) <= MEMORY_MAX_CHARS:
        return memory

    return memory[-MEMORY_MAX_CHARS:]


def build_prompt_with_memory(
    consulta,
    memory,
    system_prompt=None,
):
    sections = []

    if system_prompt:
        sections.append(
            "DIRECTIVA DEL SISTEMA:\n"
            + system_prompt
        )

    if memory:
        sections.append(
            "MEMORIA RELEVANTE:\n"
            + memory
        )

    sections.append(
        "CONSULTA ACTUAL:\n"
        + str(consulta)
    )

    return "\n\n".join(sections)


# ============================================================
# GEMINI
# ============================================================

def ask_gemini(
    prompt,
    system_prompt=None,
):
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
# ROUTER DE PROVEEDORES
# ============================================================

def ask_jarvis(
    prompt,
    system_prompt=None,
):
    gemini_error = None

    try:
        response = ask_gemini(
            prompt,
            system_prompt=system_prompt,
        )

        return response, "gemini"

    except Exception as error:
        gemini_error = error

        print(
            "[Kurara OS] Gemini falló. "
            "Activando fallback OpenRouter..."
        )

        print(
            "[Kurara OS] Error Gemini:",
            repr(error),
        )

    try:
        response = ask_openrouter(
            prompt,
            system_prompt=system_prompt,
        )

        return response, "openrouter"

    except Exception as openrouter_error:
        raise RuntimeError(
            "Fallaron ambos proveedores.\n\n"
            f"Gemini: {gemini_error}\n"
            f"OpenRouter: {openrouter_error}"
        ) from openrouter_error


# ============================================================
# PERSISTENCIA DE CONSULTAS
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

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP guardando en Airtable "
            f"({error.code}): {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión guardando en Airtable: "
            f"{error}"
        ) from error


# ============================================================
# PROCESAMIENTO PRINCIPAL DE KURARA OS
# ============================================================

def process_jarvis_query(consulta):
    consulta = str(consulta).strip()

    if not consulta:
        raise ValueError(
            "La consulta no puede estar vacía."
        )

    history = get_airtable_history()

    assistant_name = get_latest_assistant_name(
        history
    )

    requested_name = detect_name_change(
        consulta
    )

    if requested_name:
        assistant_name = requested_name

        save_identity_directive(
            assistant_name
        )

        history = get_airtable_history()

    system_prompt = build_system_prompt(
        assistant_name
    )

    memory = condense_history(
        history
    )

    prompt = build_prompt_with_memory(
        consulta,
        memory,
        system_prompt=system_prompt,
    )

    prompt = compress_prompt(
        prompt
    )

    respuesta, proveedor = ask_jarvis(
        prompt,
        system_prompt=system_prompt,
    )

    save_to_airtable(
        consulta,
        respuesta,
        proveedor,
    )

    return respuesta


# ============================================================
# TELEGRAM API
# ============================================================

def telegram_api_call(
    method,
    payload=None,
):
    validate_environment(
        require_telegram=True
    )

    url = (
        TELEGRAM_API_URL
        + TELEGRAM_BOT_TOKEN
        + "/"
        + method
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

        if not result.get("ok"):
            raise RuntimeError(
                "Telegram API devolvió un error: "
                + raw
            )

        return result.get("result")

    except urllib.error.HTTPError as error:
        body = error.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            "Error HTTP de Telegram "
            f"({error.code}): {body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "Error de conexión con Telegram: "
            f"{error}"
        ) from error


def telegram_send_message(
    chat_id,
    text,
    parse_mode=None,
):
    payload = {
        "chat_id": chat_id,
        "text": str(text),
    }

    if parse_mode:
        payload["parse_mode"] = parse_mode

    return telegram_api_call(
        "sendMessage",
        payload,
    )


# ============================================================
# COMANDOS NATIVOS DE KURARA OS
# ============================================================

def telegram_help_message():
    return (
        "╔══════════════════════════════╗\n"
        "║        *KURARA OS*           ║\n"
        "║      *CENTRO DE CONTROL*     ║\n"
        "╚══════════════════════════════╝\n\n"
        "🧠 *CAPACIDADES ACTIVAS*\n\n"
        "• Gemini como proveedor principal\n"
        "• OpenRouter como fallback\n"
        "• Router automático entre proveedores\n"
        "• Memoria persistente mediante Airtable\n"
        "• Compresión de contexto Headroom\n"
        "• Identidad dinámica de Kurara OS\n"
        "• Procesamiento de consultas por Telegram\n"
        "• Analizador nativo de comandos\n"
        "• Ejecución de comandos del sistema\n\n"
        "⚙️ *COMANDOS ACTIVOS*\n\n"
        "*/help*\n"
        "Muestra esta ayuda y el listado de comandos "
        "activos.\n\n"
        "*/ayuda*\n"
        "Alias de `/help`. Muestra esta misma ayuda.\n\n"
        "*/ejecutar [nombre_proyecto]*\n"
        "Intercepta el nombre del proyecto y prepara "
        "la ejecución remota mediante la futura "
        "integración con GitHub.\n\n"
        "💡 *CONSULTAS NORMALES*\n\n"
        "También puedes escribir cualquier consulta "
        "sin utilizar una barra. Kurara OS la procesará "
        "mediante su sistema inteligente."
    )


def parse_telegram_command(text):
    text = str(text).strip()

    if not text.startswith("/"):
        return None, []

    parts = text.split()

    if not parts:
        return None, []

    command = parts[0]

    command = command.split(
        "@",
        1,
    )[0]

    command = command.lower()

    arguments = parts[1:]

    return command, arguments


def handle_telegram_command(
    chat_id,
    text,
):
    command, arguments = parse_telegram_command(
        text
    )

    if command in (
        "/help",
        "/ayuda",
    ):
        telegram_send_message(
            chat_id,
            telegram_help_message(),
            parse_mode="Markdown",
        )

        return True

    if command == "/ejecutar":
        if not arguments:
            telegram_send_message(
                chat_id,
                (
                    "⚠️ *Falta el nombre del proyecto.*\n\n"
                    "*Uso:*\n"
                    "`/ejecutar nombre_proyecto`"
                ),
                parse_mode="Markdown",
            )

            return True

        project_name = " ".join(
            arguments
        ).strip()

        print(
            "[Kurara OS] Iniciando conexión con "
            "la API de GitHub para lanzar el proyecto: "
            f"{project_name}"
        )

        telegram_send_message(
            chat_id,
            (
                "🚀 *Solicitud recibida.*\n\n"
                f"*Proyecto:* `{project_name}`\n\n"
                "Kurara OS ha interceptado el comando "
                "y ha preparado la solicitud de ejecución."
            ),
            parse_mode="Markdown",
        )

        return True

    telegram_send_message(
        chat_id,
        (
            "❓ *Comando no reconocido.*\n\n"
            "Usa `/help` o `/ayuda` para consultar "
            "los comandos disponibles."
        ),
        parse_mode="Markdown",
    )

    return True


# ============================================================
# PROCESAMIENTO DE MENSAJES DE TELEGRAM
# ============================================================

def process_telegram_message(message):
    if not isinstance(message, dict):
        return

    chat = message.get(
        "chat",
        {},
    )

    chat_id = chat.get("id")

    if chat_id is None:
        return

    # ========================================================
    # SEGURIDAD: SOLO CHAT AUTORIZADO
    # ========================================================

    if str(chat_id) != str(TELEGRAM_CHAT_ID):
        print(
            "[Kurara OS] Mensaje rechazado: "
            "chat_id no autorizado:",
            chat_id,
        )

        return

    text = message.get(
        "text",
        "",
    )

    if not text:
        return

    text = str(text).strip()

    if not text:
        return

    # ========================================================
    # COMANDOS DEL SISTEMA
    # ========================================================

    if text.startswith("/"):
        handle_telegram_command(
            chat_id,
            text,
        )

        return

    # ========================================================
    # CONSULTA NORMAL A KURARA OS
    # ========================================================

    try:
        respuesta = process_jarvis_query(
            text
        )

        telegram_send_message(
            chat_id,
            respuesta,
        )

    except Exception as error:
        error_message = (
            "❌ Kurara OS ha encontrado un error.\n\n"
            f"{error}"
        )

        print(
            "[Kurara OS] Error procesando "
            "mensaje de Telegram:",
            repr(error),
        )

        try:
            telegram_send_message(
                chat_id,
                error_message,
            )

        except Exception as telegram_error:
            print(
                "[Kurara OS] No se pudo enviar "
                "el error por Telegram:",
                repr(telegram_error),
            )


# ============================================================
# BOT DE TELEGRAM
# ============================================================

def run_telegram_bot():
    validate_environment(
        require_telegram=True
    )

    print(
        "[Kurara OS] Bot de Telegram iniciado."
    )

    print(
        "[Kurara OS] Chat autorizado:",
        TELEGRAM_CHAT_ID,
    )

    offset = None

    while True:
        payload = {
            "timeout": TELEGRAM_POLL_TIMEOUT,
            "allowed_updates": [
                "message"
            ],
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
                "[Kurara OS] Bot detenido."
            )

            break

        except Exception as error:
            print(
                "[Kurara OS] Error en polling "
                "de Telegram:",
                repr(error),
            )

            time.sleep(5)


# ============================================================
# MAIN
# ============================================================

def main():
    validate_environment()

    if len(sys.argv) == 1:
        if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
            run_telegram_bot()
            return

        print(
            "Kurara OS está configurado correctamente, "
            "pero no se proporcionó ninguna consulta."
        )

        return

    consulta = " ".join(
        sys.argv[1:]
    ).strip()

    if not consulta:
        print(
            "Kurara OS: consulta vacía."
        )

        return

    try:
        respuesta = process_jarvis_query(
            consulta
        )

        print(respuesta)

    except Exception as error:
        print(
            "[Kurara OS] Error:",
            str(error),
        )

        raise


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
