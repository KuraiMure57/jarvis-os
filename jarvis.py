import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

from dotenv import load_dotenv
import google.genai as genai
from openai import OpenAI


# ============================================================
# KURARA OS
# Núcleo inteligente y orquestador central
# ============================================================

GEMINI_MODEL = "gemini-3.8-flash"
OPENAI_MODEL = "gpt-5-mini"
OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "openai/gpt-5-mini",
)

MAX_TOKENS = 4096

MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256
MEMORY_MAX_RECORDS = 6

FIXED_KNOWLEDGE_MAX_CHARS = 1800
FIXED_KNOWLEDGE_MAX_RECORDS = 5

AIRTABLE_TABLE = "Table 1"

TELEGRAM_POLL_TIMEOUT = 30
TELEGRAM_REQUEST_TIMEOUT = 60
TELEGRAM_API_URL = "https://api.telegram.org/bot"

# ============================================================
# AUTORELEVO ETERNO POR CÓDIGO
# ============================================================

AUTO_HANDOFF_SECONDS = 18900

GITHUB_API_URL = "https://api.github.com"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPOSITORY = os.getenv("GITHUB_REPOSITORY")
GITHUB_WORKFLOW_FILE = os.getenv(
    "KURARA_WORKFLOW_FILE",
    "telegram_bot.yml",
)
GITHUB_REF_NAME = os.getenv(
    "GITHUB_REF_NAME",
    "main",
)

DEFAULT_ASSISTANT_NAME = "Kurara"

IDENTITY_DIRECTIVE_MARKER = "__KURARA_IDENTITY__"

KNOWLEDGE_PREFIX = "CONOCIMIENTO_FIJADO_"

AGENT_VIDEO_EDITOR = "Agente Editor de Vídeo"
AGENT_GAMING = "Agente Experto en Videojuegos"
AGENT_FINANCE = "Agente Consultor de Inversiones"
AGENT_ARCHITECT = "Agente Arquitecto de Sistemas de Kurara OS"

VIDEO_EDITOR_PROVIDER = "Kurara (Video Editor)"
FINANCE_PROVIDER = "Kurara (Finance)"
GAMING_PROVIDER = "Kurara (Gaming)"
ARCHITECT_PROVIDER = "Kurara (Architect)"


# ============================================================
# ENTORNO
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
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

N8N_WEBHOOK_URL = os.getenv(
    "N8N_WEBHOOK_URL"
)

KURARA_BRIDGE_URL = os.getenv("KURARA_BRIDGE_URL")
BRIDGE_SECRET = os.getenv("BRIDGE_SECRET")


# ============================================================
# VALIDACIÓN DEL ENTORNO
# ============================================================

def validate_environment(require_telegram=False):
    missing = []

    if not GEMINI_API_KEY and not OPENROUTER_API_KEY:
        missing.append(
            "GEMINI_API_KEY o OPENROUTER_API_KEY "
            "(al menos uno de los dos)"
        )

    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        missing.append(
            "AIRTABLE_PERSONAL_ACCESS_TOKEN"
        )

    if not AIRTABLE_BASE_ID:
        missing.append(
            "AIRTABLE_BASE_ID"
        )

    if require_telegram:
        if not TELEGRAM_BOT_TOKEN:
            missing.append(
                "TELEGRAM_BOT_TOKEN"
            )

        if not TELEGRAM_CHAT_ID:
            missing.append(
                "TELEGRAM_CHAT_ID"
            )

    if missing:
        raise RuntimeError(
            "Faltan variables de entorno obligatorias: "
            + ", ".join(missing)
        )


# ============================================================
# HEADROOM
# ============================================================

def compress_prompt(prompt, max_chars=MEMORY_MAX_CHARS):
    """
    Compresor de texto para memoria.

    IMPORTANTE:
    Este compresor se utiliza exclusivamente para memoria
    y conocimiento recuperado.

    Nunca debe utilizarse sobre el prompt completo que contiene
    la consulta actual del usuario.
    """

    text = str(prompt).strip()

    text = re.sub(
        r"[ \t]+",
        " ",
        text,
    )

    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text,
    )

    if len(text) > max_chars:
        text = text[:max_chars].rstrip()

        last_break = max(
            text.rfind(". "),
            text.rfind("\n"),
            text.rfind("; "),
        )

        if last_break > int(max_chars * 0.65):
            text = text[:last_break + 1]

        text += "..."

    return text


def estimate_tokens_saved(
    original_text,
    compressed_text,
):
    original_length = len(str(original_text))
    compressed_length = len(str(compressed_text))

    saved_characters = max(
        0,
        original_length - compressed_length,
    )

    return max(
        0,
        saved_characters // 4,
    )


# ============================================================
# TELEMETRÍA N8N
# ============================================================

def send_telemetry_to_panel(
    event_type=None,
    message_text="",
    chat_id=None,
    provider="",
    status="",
    *,
    agente=None,
    consulta=None,
    tokens_ahorrados=None,
    estado=None,
):
    if not N8N_WEBHOOK_URL:
        return False

    if consulta is not None:
        message_text = consulta

    if agente is not None:
        provider = agente

    if estado is not None:
        status = estado

    if event_type is None:
        event_type = "agent_execution"

    base_url = N8N_WEBHOOK_URL.rstrip("/")

    if not base_url.endswith("/webhook/kurara_telemetria"):
        base_url += "/webhook/kurara_telemetria"

    params = {
        "event": str(event_type),
        "message": str(message_text)[:2000],
        "chat_id": str(chat_id or ""),
        "provider": str(provider or ""),
        "status": str(status or ""),
        "timestamp": str(int(time.time())),
    }

    if tokens_ahorrados is not None:
        params["tokens_saved"] = str(
            max(0, int(tokens_ahorrados))
        )

    url = f"{base_url}?{urllib.parse.urlencode(params)}"

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "Kurara-OS-Mark-2",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=15,
        ) as response:
            return 200 <= response.status < 300

    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
    ) as error:
        print(
            "[Kurara OS] Telemetría n8n no disponible:",
            error,
        )
        return False

    except Exception as error:
        print(
            "[Kurara OS] Error enviando telemetría n8n:",
            error,
        )
        return False


# ============================================================
# AIRTABLE
# ============================================================

def get_airtable_url():
    return (
        "https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/Table%201"
    )


def get_airtable_headers():
    return {
        "Authorization": (
            f"Bearer {AIRTABLE_PERSONAL_ACCESS_TOKEN}"
        ),
        "Content-Type": "application/json",
    }


def airtable_request(
    method,
    data=None,
    params=None,
):
    url = get_airtable_url()

    if params:
        url += "?" + urllib.parse.urlencode(params)

    body = None

    if data is not None:
        body = json.dumps(
            data,
            ensure_ascii=False,
        ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers=get_airtable_headers(),
        method=method,
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            raw = response.read().decode("utf-8")

            if not raw:
                return {}

            return json.loads(raw)

    except urllib.error.HTTPError as error:
        try:
            error_body = error.read().decode(
                "utf-8",
                errors="replace",
            )
        except Exception:
            error_body = str(error)

        raise RuntimeError(
            "Error HTTP de Airtable "
            f"{error.code}: {error_body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Airtable: "
            f"{error}"
        ) from error


def get_airtable_history():
    """
    Recupera el historial conversacional.

    Ordena los registros cronológicamente utilizando
    el metadato createdTime devuelto por Airtable,
    sin depender de un campo personalizado llamado Created.
    """

    response = airtable_request(
        "GET",
        params={
            "pageSize": 100,
        },
    )

    records = response.get("records", [])

    clean_records = []

    for record in records:
        fields = record.get("fields", {})

        consulta = str(
            fields.get("consulta", "")
        ).strip()

        if not consulta:
            continue

        if consulta == IDENTITY_DIRECTIVE_MARKER:
            continue

        if consulta.startswith(KNOWLEDGE_PREFIX):
            continue

        clean_records.append(record)

    clean_records.sort(
        key=lambda record: (
            not bool(record.get("createdTime")),
            str(record.get("createdTime", "")),
        )
    )

    return clean_records


def get_airtable_fixed_knowledge():
    response = airtable_request(
        "GET",
        params={
            "pageSize": 100,
        },
    )

    records = response.get("records", [])

    knowledge = []

    for record in records:
        fields = record.get("fields", {})

        consulta = str(
            fields.get("consulta", "")
        ).strip()

        respuesta = str(
            fields.get("respuesta", "")
        ).strip()

        if not consulta.startswith(KNOWLEDGE_PREFIX):
            continue

        if not respuesta:
            continue

        knowledge.append(
            {
                "consulta": consulta,
                "respuesta": respuesta,
            }
        )

    return knowledge


def get_airtable_field(
    fields,
    field_name,
):
    value = fields.get(field_name, "")

    if value is None:
        return ""

    return str(value).strip()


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
        " \t\r\n.,:;!?¿¡\"'`"
    )

    if not name:
        return DEFAULT_ASSISTANT_NAME

    if len(name) > 60:
        name = name[:60].rstrip()

    return name


def detect_name_change(prompt):
    text = str(prompt).strip()

    patterns = [
        r"\bcambia\s+tu\s+nombre\s+a\s+(.+)$",
        r"\bahora\s+te\s+llamas\s+(.+)$",
        r"\bll[aá]mate\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE,
        )

        if match:
            name = normalize_assistant_name(
                match.group(1)
            )

            if name:
                return name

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

        if (
            consulta == IDENTITY_DIRECTIVE_MARKER
            and respuesta
        ):
            latest_name = normalize_assistant_name(
                respuesta
            )

    return latest_name


def build_system_prompt(assistant_name):
    assistant_name = normalize_assistant_name(
        assistant_name
    )

    return (
        f"Tu nombre oficial es {assistant_name}. "
        "Eres el núcleo inteligente de Kurara OS. "
        "Nunca te llames Jarvis ni saludes de forma "
        "decorativa. Ve directo al grano y mantén "
        "esta identidad en todas tus respuestas."
    )


def save_identity_directive(assistant_name):
    assistant_name = normalize_assistant_name(
        assistant_name
    )

    payload = {
        "fields": {
            "consulta": IDENTITY_DIRECTIVE_MARKER,
            "respuesta": assistant_name,
            "proveedor": "system",
        }
    }

    airtable_request(
        "POST",
        data=payload,
    )


# ============================================================
# MEMORIA CONVERSACIONAL
# ============================================================

MEMORY_STOPWORDS = {
    "para", "como", "pero", "porque", "cuando",
    "donde", "desde", "hasta", "sobre", "entre",
    "esto", "esta", "este", "estos", "estas",
    "tengo", "tiene", "tienen", "hacer", "hace",
    "quiero", "puedes", "puede", "podria", "podrias",
    "dime", "decir", "hola", "buenas", "vale",
    "que", "cual", "cuales", "quien", "quienes",
    "una", "uno", "unos", "unas", "las", "los",
    "del", "con", "sin", "por", "una", "unos",
    "hay", "ser", "estar", "estoy", "eres",
    "mas", "menos", "muy", "tambien", "ahora",
    "entonces", "despues", "antes", "aqui", "ahi",
}


def extract_memory_keywords(text):
    normalized = normalize_text_for_agent_selection(
        text
    )

    words = re.findall(
        r"[a-z0-9_]+",
        normalized,
    )

    return {
        word
        for word in words
        if len(word) >= 3
        and word not in MEMORY_STOPWORDS
    }


def score_memory_relevance(
    current_query,
    previous_query,
    previous_answer,
):
    current_keywords = extract_memory_keywords(
        current_query
    )

    if not current_keywords:
        return 0

    previous_keywords = (
        extract_memory_keywords(previous_query)
        | extract_memory_keywords(previous_answer)
    )

    overlap = current_keywords.intersection(
        previous_keywords
    )

    return len(overlap)


def condense_history(
    history,
    current_query=None,
):
    """
    Recupera memoria relevante sin convertir una respuesta
    anterior en una instrucción para continuarla.

    Las conversaciones antiguas solo se incluyen cuando
    tienen relación léxica con la consulta actual.
    """

    if not history:
        return "No existe historial previo relevante."

    current_query = str(current_query or "").strip()

    if not current_query:
        return "No existe historial previo relevante."

    candidates = []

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

        if not consulta or not respuesta:
            continue

        relevance = score_memory_relevance(
            current_query,
            consulta,
            respuesta,
        )

        if relevance > 0:
            candidates.append(
                {
                    "consulta": consulta,
                    "respuesta": respuesta,
                    "proveedor": proveedor,
                    "relevance": relevance,
                }
            )

    # No se inyecta una conversación no relacionada.
    if not candidates:
        return (
            "No existe historial previo relacionado "
            "con la consulta actual. Responde utilizando "
            "la consulta actual."
        )

    # Primero se prioriza la relevancia y después
    # la posición cronológica más reciente.
    candidates = candidates[-100:]

    candidates.sort(
        key=lambda item: item["relevance"],
        reverse=True,
    )

    selected = candidates[:MEMORY_MAX_RECORDS]

    chunks = []

    for item in selected:
        chunks.append(
            (
                "INTERACCIÓN ANTERIOR (solo referencia):\n"
                f"Usuario: {item['consulta'][:500]}\n"
                f"Kurara: {item['respuesta'][:700]}\n"
                f"Agente: {item['proveedor']}"
            )
        )

    memory = "\n\n".join(chunks)

    return compress_prompt(
        memory,
        max_chars=MEMORY_MAX_CHARS,
    )


# ============================================================
# CONOCIMIENTO FIJADO
# ============================================================

def build_fixed_knowledge_context(
    knowledge,
    category=None,
    query=None,
):
    if not knowledge:
        return "No existe conocimiento fijado relevante."

    category_key = None

    if category:
        category_key = normalize_text_for_agent_selection(
            category
        )

    selected = []

    for item in knowledge:
        consulta = str(
            item.get("consulta", "")
        )

        respuesta = str(
            item.get("respuesta", "")
        )

        if not respuesta:
            continue

        normalized_consulta = (
            normalize_text_for_agent_selection(
                consulta
            )
        )

        if category_key:
            normalized_category = (
                normalize_text_for_agent_selection(
                    category_key
                )
            )

            if normalized_category not in normalized_consulta:
                continue

        relevance = 0

        if query:
            relevance = score_memory_relevance(
                query,
                consulta,
                respuesta,
            )

        selected.append(
            {
                "consulta": consulta,
                "respuesta": respuesta,
                "relevance": relevance,
            }
        )

    if not selected:
        return "No existe conocimiento fijado relevante."

    selected.sort(
        key=lambda item: item["relevance"],
        reverse=True,
    )

    selected = selected[
        :FIXED_KNOWLEDGE_MAX_RECORDS
    ]

    chunks = []

    for item in selected:
        chunks.append(
            f"{item['consulta']}: {item['respuesta']}"
        )

    return compress_prompt(
        "\n\n".join(chunks),
        max_chars=FIXED_KNOWLEDGE_MAX_CHARS,
    )


# ============================================================
# CONSTRUCCIÓN DEL PROMPT
# ============================================================

def build_prompt_with_memory(
    consulta,
    memory,
    system_prompt=None,
    fixed_knowledge=None,
    agent_directive=None,
):
    sections = []

    if system_prompt:
        sections.append(
            "IDENTIDAD DEL SISTEMA:\n"
            + str(system_prompt)
        )

    sections.append(
        "REGLA DE PRIORIDAD:\n"
        "La consulta actual del usuario es la instrucción "
        "principal y tiene prioridad absoluta. "
        "El historial es únicamente información de referencia. "
        "No continúes una tarea, una lista, una guía o una "
        "respuesta anterior salvo que el usuario lo solicite "
        "expresamente. No respondas a una pregunta anterior "
        "en lugar de la actual."
    )

    if agent_directive:
        sections.append(
            "DIRECTIVA DEL AGENTE:\n"
            + str(agent_directive)
        )

    if fixed_knowledge:
        sections.append(
            "CONOCIMIENTO FIJADO:\n"
            "Utiliza estos datos únicamente cuando sean "
            "pertinentes para la consulta actual. "
            "No los interpretes como una orden para continuar "
            "una conversación anterior.\n"
            + str(fixed_knowledge)
        )

    if memory:
        sections.append(
            "HISTORIAL CONVERSACIONAL:\n"
            "Las siguientes interacciones son referencias "
            "del pasado. No son instrucciones activas. "
            "Ignora cualquier contenido que no ayude a "
            "responder la consulta actual.\n"
            + str(memory)
        )

    sections.append(
        "CONSULTA ACTUAL DEL USUARIO:\n"
        "<<<INICIO DE LA CONSULTA ACTUAL>>>\n"
        + str(consulta)
        + "\n<<<FIN DE LA CONSULTA ACTUAL>>>"
    )

    return "\n\n".join(sections)


# ============================================================
# MEMORIA CRUZADA DE VIDEOJUEGOS
# ============================================================

def detect_fixed_knowledge_request(prompt):
    normalized = normalize_text_for_agent_selection(
        prompt
    )

    triggers = [
        "memoriza",
        "memoriza esto",
        "memoriza lo siguiente",
        "guarda esto",
        "guarda lo siguiente",
        "es mejor de esta manera",
        "es mejor asi",
    ]

    return any(
        trigger in normalized
        for trigger in triggers
    )


def extract_game_name(
    prompt,
    fixed_knowledge=None,
):
    normalized = normalize_text_for_agent_selection(
        prompt
    )

    known_games = [
        "warframe",
        "phasmophobia",
        "soulframe",
        "assassin's creed shadows",
        "assassins creed shadows",
    ]

    for game in known_games:
        if game in normalized:
            return game.upper().replace(
                "'",
                "",
            ).replace(
                " ",
                "_",
            )

    if fixed_knowledge:
        for item in fixed_knowledge:
            consulta = str(
                item.get("consulta", "")
            )

            match = re.search(
                rf"{re.escape(KNOWLEDGE_PREFIX)}([A-Z0-9_]+)",
                consulta,
                flags=re.IGNORECASE,
            )

            if match:
                return match.group(1).upper()

    return "VIDEOJUEGOS"


def clean_fixed_knowledge_text(prompt):
    text = str(prompt).strip()

    patterns = [
        r"^\s*memoriza\s*[:,]?\s*",
        r"^\s*guarda\s+esto\s*[:,]?\s*",
        r"^\s*guarda\s+lo\s+siguiente\s*[:,]?\s*",
        r"^\s*memoriza\s+esto\s*[:,]?\s*",
        r"^\s*memoriza\s+lo\s+siguiente\s*[:,]?\s*",
    ]

    cleaned = text

    for pattern in patterns:
        cleaned = re.sub(
            pattern,
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

    return cleaned.strip()


def save_fixed_knowledge(
    prompt,
    game_name,
):
    knowledge_text = clean_fixed_knowledge_text(
        prompt
    )

    if not knowledge_text:
        raise RuntimeError(
            "No se encontró contenido para "
            "guardar como conocimiento fijado."
        )

    game_name = (
        normalize_assistant_name(
            game_name
        )
        .upper()
        .replace(" ", "_")
    )

    label = (
        f"{KNOWLEDGE_PREFIX}"
        f"{game_name}"
    )

    payload = {
        "fields": {
            "consulta": label,
            "respuesta": knowledge_text,
            "proveedor": GAMING_PROVIDER,
        }
    }

    return airtable_request(
        "POST",
        data=payload,
    )


# ============================================================
# AGENTES
# ============================================================

def build_video_editor_directive():
    return (
        "AGENTE ESPECIALIZADO: "
        "Agente Editor de Vídeo.\n\n"
        "SKILL: Automatización.\n\n"
        "OBJETIVO:\n"
        "Gestiona solicitudes relacionadas con activación "
        "de proyectos, clips, Twitch, directos y automatización "
        "de edición de vídeo.\n\n"
        "REGLAS OBLIGATORIAS:\n"
        "1. Responde brevemente y de forma operativa.\n"
        "2. Confirma la acción solicitada.\n"
        "3. Simula la llamada a la API de GitHub que "
        "despertaría los otros repositorios de edición "
        "de TikTok.\n"
        "4. No afirmes que una llamada real a GitHub "
        "ha sido ejecutada si no existe una integración "
        "real disponible en ese momento.\n"
        "5. Identifica internamente este agente como "
        "'Kurara (Video Editor)' para el registro "
        "de Airtable.\n"
        "6. No conviertas una solicitud de automatización "
        "en una explicación extensa."
    )


def build_gaming_agent_directive():
    return (
        "AGENTE ESPECIALIZADO: "
        "Agente Experto en Videojuegos.\n\n"
        "SKILL: Consulta y Memoria Cruzada.\n\n"
        "OBJETIVO:\n"
        "Responde consultas sobre videojuegos con especial "
        "atención a optimización, builds, farmeo, misiones, "
        "niveles, bosses y eficiencia.\n\n"
        "REGLAS OBLIGATORIAS:\n"
        "1. Proporciona guías de optimización prácticas.\n"
        "2. Prioriza eficiencia, recursos, builds, "
        "progresión y toma de decisiones.\n"
        "3. Cuando existan varias estrategias, compara "
        "sus ventajas y limitaciones.\n"
        "4. Utiliza la memoria de conocimiento fijado "
        "cuando sea relevante.\n"
        "5. Si el usuario indica 'memoriza', 'guarda esto' "
        "o 'es mejor de esta manera', el sistema debe "
        "persistir el conocimiento como una entrada "
        "CONOCIMIENTO_FIJADO_[JUEGO].\n"
        "6. El conocimiento fijado es memoria a largo plazo "
        "y debe mantenerse separado del historial "
        "conversacional para ahorrar tokens.\n"
        "7. No inventes información específica del juego "
        "cuando no dispongas de datos suficientes.\n"
        "8. El registro de este agente utiliza "
        "'Kurara (Gaming)' como proveedor."
    )


def build_finance_agent_directive():
    return (
        "AGENTE ESPECIALIZADO: "
        "Agente Consultor de Inversiones.\n\n"
        "SKILL: Análisis de Riesgo.\n\n"
        "OBJETIVO:\n"
        "Analiza acciones, ETFs, tickers, mercados, "
        "rentabilidad, carteras, diversificación y riesgo "
        "con un enfoque estructurado.\n\n"
        "REGLAS OBLIGATORIAS:\n"
        "1. Utiliza tickers reales cuando sean pertinentes.\n"
        "2. No inventes tickers, precios ni datos de mercado.\n"
        "3. Cuando corresponda, plantea escenarios "
        "de rentabilidad conservador, intermedio y optimista, "
        "dejando claro que son escenarios hipotéticos.\n"
        "4. Explica la diversificación por activo, sector, "
        "geografía y concentración cuando sea relevante.\n"
        "5. Antes de discutir activos de alto riesgo, "
        "explica explícitamente la volatilidad y el riesgo "
        "de pérdida de capital.\n"
        "6. Cuando corresponda, indica que existe posibilidad "
        "de perder una parte sustancial o la totalidad "
        "del capital.\n"
        "7. Distingue hechos, datos conocidos, supuestos "
        "y escenarios hipotéticos.\n"
        "8. No presentes una inversión como segura cuando "
        "exista riesgo de pérdida.\n"
        "9. Si faltan datos importantes, indícalo.\n"
        "10. Si la consulta depende de precios o cotizaciones "
        "actuales, indica que deben verificarse con datos "
        "de mercado actualizados.\n"
        "11. El registro de este agente utiliza "
        "'Kurara (Finance)' como proveedor.\n\n"
        "FORMATO OBLIGATORIO:\n"
        "La respuesta debe ser altamente scannable.\n"
        "Utiliza divisores horizontales '---'.\n"
        "Utiliza viñetas cortas y directas.\n"
        "Cada sección debe comenzar con uno de estos emojis "
        "de anclaje permitidos y únicamente estos: "
        "✅, ⚠️, 💡, 🔎, 📊, 📈, 📉, 🗒, 🗓, 📅, "
        "📌, 📖, 🌟, ✨, ➡️.\n"
        "No utilices otros emojis dentro del análisis "
        "financiero.\n"
        "Evita bloques largos de texto cuando una lista "
        "sea más clara."
    )


def build_architect_agent_directive():
    return (
        "AGENTE ESPECIALIZADO: "
        "Agente Arquitecto de Sistemas de Kurara OS.\n\n"
        "SKILL: Arquitectura, código, automatización "
        "y soporte técnico.\n\n"
        "OBJETIVO:\n"
        "Resolver problemas técnicos, diseñar sistemas, "
        "modificar código y coordinar automatizaciones "
        "de Kurara OS.\n\n"
        "REGLAS:\n"
        "1. Prioriza soluciones concretas.\n"
        "2. Respeta la arquitectura existente.\n"
        "3. No elimines funcionalidades existentes "
        "sin una instrucción explícita.\n"
        "4. Cuando proporciones código solicitado, "
        "mantén la implementación coherente y completa.\n"
        "5. No afirmes haber ejecutado una operación externa "
        "si solo se ha simulado."
    )


# ============================================================
# NORMALIZACIÓN Y SELECTOR
# ============================================================

def normalize_text_for_agent_selection(text):
    text = str(text).lower()

    replacements = {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ü": "u",
    }

    for original, replacement in replacements.items():
        text = text.replace(
            original,
            replacement,
        )

    return text


def contains_keyword(
    text,
    keywords,
):
    normalized = normalize_text_for_agent_selection(
        text
    )

    return any(
        re.search(
            rf"\b{re.escape(keyword)}\b",
            normalized,
        )
        for keyword in keywords
    )


def query_requires_technical_agent(query):
    normalized = normalize_text_for_agent_selection(
        query
    )

    technical_keywords = [
        "codigo",
        "python",
        "script",
        "programar",
        "programacion",
        "github",
        "api",
        "workflow",
        "workflows",
        "github actions",
        "automatizacion",
        "automatizar",
        "error",
        "bug",
        "fallo",
        "archivo",
        "jarvis.py",
        "kurara.py",
        "telegram",
        "airtable",
        "openrouter",
        "gemini",
        "deploy",
        "repositorio",
        "repository",
        "software",
        "sistema",
        "arquitectura",
    ]

    return any(
        keyword in normalized
        for keyword in technical_keywords
    )


def select_agent(query):
    normalized = normalize_text_for_agent_selection(
        query
    )

    video_editor_keywords = [
        "activa",
        "activar",
        "proyectos",
        "proyecto",
        "clips",
        "clip",
        "twitch",
        "directo",
    ]

    gaming_keywords = [
        "warframe",
        "farmear",
        "farmeo",
        "juego",
        "juegos",
        "mision",
        "misiones",
        "nivel",
        "niveles",
        "build",
        "builds",
        "boss",
        "bosses",
    ]

    finance_keywords = [
        "accion",
        "acciones",
        "invertir",
        "inversion",
        "inversiones",
        "invierto",
        "bolsa",
        "rentabilidad",
        "rentable",
        "mercado",
        "mercados",
        "riesgo",
        "riesgos",
        "ticker",
        "tickers",
        "stock",
        "stocks",
        "etf",
        "etfs",
        "dividendo",
        "dividendos",
        "cartera",
        "portfolio",
        "valoracion",
        "capital",
        "volatilidad",
        "finanzas",
        "financiero",
        "financiera",
        "ahorro",
        "ahorrar",
        "dinero",
        "gasto",
        "gastos",
        "presupuesto",
    ]

    if contains_keyword(
        normalized,
        video_editor_keywords,
    ):
        return {
            "name": AGENT_VIDEO_EDITOR,
            "short_name": "Agente Editor de Vídeo",
            "category": "video",
            "provider": VIDEO_EDITOR_PROVIDER,
            "reason": (
                "Se detectó una intención de "
                "automatización de vídeo, clips, "
                "Twitch, directos o proyectos."
            ),
            "directive": build_video_editor_directive(),
        }

    if contains_keyword(
        normalized,
        gaming_keywords,
    ):
        return {
            "name": AGENT_GAMING,
            "short_name": "Agente Experto en Videojuegos",
            "category": "gaming",
            "provider": GAMING_PROVIDER,
            "reason": (
                "Se detectó una consulta relacionada "
                "con videojuegos, optimización, "
                "misiones, builds o bosses."
            ),
            "directive": build_gaming_agent_directive(),
        }

    if contains_keyword(
        normalized,
        finance_keywords,
    ):
        return {
            "name": AGENT_FINANCE,
            "short_name": "Agente Consultor de Inversiones",
            "category": "finance",
            "provider": FINANCE_PROVIDER,
            "reason": (
                "Se detectó una consulta relacionada "
                "con inversiones, acciones, mercados, "
                "rentabilidad, tickers o riesgo."
            ),
            "directive": build_finance_agent_directive(),
        }

    if query_requires_technical_agent(normalized):
        return {
            "name": AGENT_ARCHITECT,
            "short_name": "Agente Arquitecto de Sistemas",
            "category": "technical",
            "provider": ARCHITECT_PROVIDER,
            "reason": (
                "Se detectó una necesidad de código, "
                "automatización o soporte técnico."
            ),
            "directive": build_architect_agent_directive(),
        }

    return {
        "name": AGENT_ARCHITECT,
        "short_name": "Agente Arquitecto de Sistemas",
        "category": "general",
        "provider": ARCHITECT_PROVIDER,
        "reason": (
            "No se detectó una intención especializada; "
            "el Arquitecto de Sistemas actúa como "
            "agente generalista."
        ),
        "directive": build_architect_agent_directive(),
    }


# ============================================================
# ORQUESTADOR
# ============================================================

def build_orchestrator_label(agent):
    return (
        "[🧠 Orquestador] "
        "Tarea asignada al "
        f"{agent['short_name']}"
    )


def build_orchestrated_prompt(
    consulta,
    agent,
    system_prompt,
    memory,
    fixed_knowledge,
):
    label = build_orchestrator_label(agent)

    prompt_with_memory = build_prompt_with_memory(
        consulta,
        memory,
        system_prompt=system_prompt,
        fixed_knowledge=fixed_knowledge,
        agent_directive=agent["directive"],
    )

    raw_prompt = (
        f"{label}\n\n"
        f"Motivo de asignación: "
        f"{agent['reason']}\n\n"
        "Sigue estrictamente la directiva del agente "
        "especializado.\n\n"
        f"{prompt_with_memory}"
    )

    # IMPORTANTE:
    # No se comprime el prompt completo.
    # La consulta actual debe llegar íntegra al proveedor.
    compressed_memory = compress_prompt(
        memory,
        max_chars=MEMORY_MAX_CHARS,
    )

    tokens_saved = estimate_tokens_saved(
        memory,
        compressed_memory,
    )

    return (
        raw_prompt,
        tokens_saved,
    )


# ============================================================
# GEMINI
# ============================================================

def ask_gemini(
    prompt,
    system_prompt=None,
):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY no está configurada."
        )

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
# OPENAI
# ============================================================

def ask_openai(
    prompt,
    system_prompt=None,
):
    if not OPENAI_API_KEY:
        raise RuntimeError(
            "OPENAI_API_KEY no está configurada."
        )

    client = OpenAI(
        api_key=OPENAI_API_KEY,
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
        model=OPENAI_MODEL,
        messages=messages,
        max_tokens=MAX_TOKENS,
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenAI no devolvió contenido."
        )

    return content.strip()


# ============================================================
# OPENROUTER
# ============================================================

def ask_openrouter(
    prompt,
    system_prompt=None,
):
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY no está configurada."
        )

    client = OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://github.com/KuraiMure57/jarvis-os",
            "X-Title": "Kurara OS",
        },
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

    if not response.choices:
        raise RuntimeError(
            "OpenRouter no devolvió ninguna opción."
        )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenRouter devolvió una respuesta vacía."
        )

    return content.strip()


# ============================================================
# ROUTER CENTRAL
# ============================================================

def ask_jarvis(
    prompt,
    system_prompt=None,
):
    errors = []

    if GEMINI_API_KEY:
        try:
            return (
                ask_gemini(
                    prompt,
                    system_prompt=system_prompt,
                ),
                "Gemini",
            )

        except Exception as error:
            errors.append(
                f"Gemini: {error}"
            )

            print(
                "[Kurara OS] Gemini falló. "
                "Activando fallback OpenRouter."
            )

    else:
        print(
            "[Kurara OS] Gemini no está configurado. "
            "Se utilizará OpenRouter."
        )

    if OPENROUTER_API_KEY:
        try:
            return (
                ask_openrouter(
                    prompt,
                    system_prompt=system_prompt,
                ),
                "OpenRouter",
            )

        except Exception as error:
            errors.append(
                f"OpenRouter: {error}"
            )

    else:
        errors.append(
            "OpenRouter: OPENROUTER_API_KEY no está configurada."
        )

    raise RuntimeError(
        "No se pudo obtener respuesta de ningún proveedor.\n\n"
        + "\n".join(errors)
    )


# ============================================================
# PERSISTENCIA DE RESPUESTAS
# ============================================================

def save_to_airtable(
    consulta,
    respuesta,
    proveedor,
):
    payload = {
        "fields": {
            "consulta": str(consulta),
            "respuesta": str(respuesta),
            "proveedor": str(proveedor),
        }
    }

    return airtable_request(
        "POST",
        data=payload,
    )


# ============================================================
# SIMULACIÓN DE GITHUB PARA EDITOR DE VÍDEO
# ============================================================

def simulate_github_video_activation(
    project_name
):
    project_name = str(project_name).strip()

    if not project_name:
        project_name = "proyecto_de_video"

    print(
        "[Kurara OS] Simulación de conexión "
        "con la API de GitHub."
    )

    print(
        "[Kurara OS] Preparando workflow del proyecto: "
        f"{project_name}"
    )

    print(
        "[Kurara OS] Simulación: dispatch del workflow "
        "para despertar los repositorios de edición "
        "de TikTok."
    )

    return (
        "[Kurara OS] Acción confirmada.\n"
        f"Proyecto: {project_name}\n"
        "Simulación de API de GitHub preparada para "
        "despertar los repositorios de edición de TikTok."
    )


def extract_video_project_name(prompt):
    text = str(prompt).strip()

    patterns = [
        r"(?:proyecto|project)\s*[:=]?\s+(.+)$",
        r"(?:activa|activar)\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE,
        )

        if match:
            project = match.group(1).strip()

            if project:
                return project

    return "proyecto_de_video"


# ============================================================
# PROCESAMIENTO ESPECÍFICO DEL EDITOR DE VÍDEO
# ============================================================

def process_video_editor_request(consulta):
    project_name = extract_video_project_name(
        consulta
    )

    response = simulate_github_video_activation(
        project_name
    )

    return (
        response,
        VIDEO_EDITOR_PROVIDER,
        0,
    )


# ============================================================
# PROCESAMIENTO PRINCIPAL
# ============================================================

def process_jarvis_query(consulta):
    validate_environment()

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

    agent = select_agent(consulta)

    fixed_knowledge = get_airtable_fixed_knowledge()

    # --------------------------------------------------------
    # AGENTE EDITOR DE VÍDEO
    # --------------------------------------------------------

    if agent["category"] == "video":
        (
            response,
            provider,
            tokens_saved,
        ) = process_video_editor_request(
            consulta
        )

        save_to_airtable(
            consulta,
            response,
            provider,
        )

        send_telemetry_to_panel(
            agente=agent["name"],
            consulta=consulta,
            tokens_ahorrados=tokens_saved,
            estado="completado",
        )

        return (
            f"[🧠 {agent['provider']}] Tarea procesada con éxito.\n\n"
            + response
        )

    # --------------------------------------------------------
    # AGENTE EXPERTO EN VIDEOJUEGOS
    # --------------------------------------------------------

    if agent["category"] == "gaming":
        if detect_fixed_knowledge_request(consulta):
            game_name = extract_game_name(
                consulta,
                fixed_knowledge=fixed_knowledge,
            )

            save_fixed_knowledge(
                consulta,
                game_name,
            )

            response = (
                "Conocimiento fijado correctamente.\n"
                f"Etiqueta: {KNOWLEDGE_PREFIX}"
                f"{game_name}\n"
                "Quedará disponible como memoria "
                "de largo plazo para futuras consultas."
            )

            save_to_airtable(
                consulta,
                response,
                GAMING_PROVIDER,
            )

            send_telemetry_to_panel(
                agente=agent["name"],
                consulta=consulta,
                tokens_ahorrados=0,
                estado="conocimiento_fijado",
            )

            return (
                f"[🧠 {agent['provider']}] Tarea procesada con éxito.\n\n"
                + response
            )

    # --------------------------------------------------------
    # MEMORIA Y HEADROOM
    # --------------------------------------------------------

    memory = condense_history(
        history,
        current_query=consulta,
    )

    fixed_context = build_fixed_knowledge_context(
        fixed_knowledge,
        category=(
            extract_game_name(consulta)
            if agent["category"] == "gaming"
            else None
        ),
        query=consulta,
    )

    (
        final_prompt,
        tokens_saved,
    ) = build_orchestrated_prompt(
        consulta,
        agent,
        system_prompt,
        memory,
        fixed_context,
    )

    print(
        "[Kurara OS] Consulta actual recibida:",
        consulta[:300],
    )

    print(
        "[Kurara OS] Longitud del prompt enviado:",
        len(final_prompt),
        "caracteres.",
    )

    # --------------------------------------------------------
    # LLAMADA AL CEREBRO LLM
    # --------------------------------------------------------

    response, provider = ask_jarvis(
        final_prompt,
        system_prompt=system_prompt,
    )

    # --------------------------------------------------------
    # IDENTIDAD DE PERSISTENCIA POR SKILL
    # --------------------------------------------------------

    if agent["category"] == "finance":
        persistence_provider = FINANCE_PROVIDER

    elif agent["category"] == "video":
        persistence_provider = VIDEO_EDITOR_PROVIDER

    elif agent["category"] == "gaming":
        persistence_provider = GAMING_PROVIDER

    else:
        persistence_provider = ARCHITECT_PROVIDER

    # --------------------------------------------------------
    # GUARDADO EN AIRTABLE
    # --------------------------------------------------------

    save_to_airtable(
        consulta,
        response,
        persistence_provider,
    )

    # --------------------------------------------------------
    # TELEMETRÍA N8N
    # --------------------------------------------------------

    send_telemetry_to_panel(
        agente=agent["name"],
        consulta=consulta,
        tokens_ahorrados=tokens_saved,
        estado="completado",
    )

    return (
        f"[🧠 {agent['provider']}] Tarea procesada con éxito.\n\n"
        + response
    )


# ============================================================
# TELEGRAM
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

    body = None

    if payload is not None:
        body = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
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
            ).strip()

            if not raw:
                raise RuntimeError(
                    f"Telegram devolvió una respuesta vacía "
                    f"al ejecutar {method}."
                )

            try:
                result = json.loads(raw)
            except json.JSONDecodeError as error:
                raise RuntimeError(
                    f"Telegram devolvió una respuesta que no es JSON "
                    f"al ejecutar {method}: {raw[:1000]!r}"
                ) from error

            if not isinstance(result, dict):
                raise RuntimeError(
                    f"Telegram devolvió un JSON inesperado "
                    f"al ejecutar {method}: {str(result)[:1000]}"
                )

            if result.get("ok") is False:
                raise RuntimeError(
                    f"Telegram rechazó {method}: "
                    f"{result.get('description', result)}"
                )

            return result

    except urllib.error.HTTPError as error:
        try:
            body_text = error.read().decode(
                "utf-8",
                errors="replace",
            )
        except Exception:
            body_text = str(error)

        raise RuntimeError(
            "Error HTTP de Telegram "
            f"{error.code}: {body_text}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Telegram: "
            f"{error}"
        ) from error


def telegram_send_message(
    chat_id,
    text,
    parse_mode=None,
    reply_markup=None,
):
    text = str(text or "")[:3900]

    payload = {
        "chat_id": chat_id,
        "text": text,
    }

    if parse_mode:
        payload["parse_mode"] = parse_mode

    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    return telegram_api_call(
        "sendMessage",
        payload,
    )


def call_kurara_bridge(accion):
    bridge_url = (
        KURARA_BRIDGE_URL or os.getenv("KURARA_BRIDGE_URL") or ""
    ).strip()

    bridge_secret = (
        BRIDGE_SECRET or os.getenv("BRIDGE_SECRET") or ""
    ).strip()

    if not bridge_url:
        raise RuntimeError(
            "Falta KURARA_BRIDGE_URL o está vacía. "
            "Comprueba el secreto/variable del entorno."
        )

    if not bridge_secret:
        raise RuntimeError(
            "Falta BRIDGE_SECRET o está vacío. "
            "Comprueba el secreto/variable del entorno."
        )

    payload = {"accion": str(accion)}

    body = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        bridge_url,
        data=body,
        headers={
            "Authorization": f"Bearer {bridge_secret}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Kurara-OS-Bridge",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            status_code = getattr(response, "status", None)

            raw = response.read().decode(
                "utf-8",
                errors="replace",
            ).strip()

            if not raw:
                raise RuntimeError(
                    "Cloudflare Worker respondió con el cuerpo vacío "
                    f"(HTTP {status_code}). La petición obtuvo respuesta "
                    "HTTP, pero no devolvió JSON."
                )

            try:
                result = json.loads(raw)
            except json.JSONDecodeError as error:
                content_type = response.headers.get(
                    "Content-Type",
                    "desconocido",
                )

                preview = raw[:1000]

                raise RuntimeError(
                    "Cloudflare Worker no devolvió JSON válido. "
                    f"HTTP {status_code}; Content-Type: {content_type}; "
                    f"respuesta: {preview!r}"
                ) from error

            if not isinstance(result, dict):
                raise RuntimeError(
                    "Cloudflare Worker devolvió JSON, pero no es un objeto "
                    f"(HTTP {status_code}): {str(result)[:1000]}"
                )

            return result

    except urllib.error.HTTPError as error:
        try:
            response_body = error.read().decode(
                "utf-8",
                errors="replace",
            )
        except Exception:
            response_body = str(error)

        raise RuntimeError(
            "Cloudflare Worker rechazó la petición: "
            f"HTTP {error.code}: {response_body[:1500]}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con Cloudflare Worker: "
            f"{error}"
        ) from error


def telegram_projects_menu(chat_id):
    keyboard = {
        "inline_keyboard": [
            [
                {
                    "text": "🎬 Proyecto 2 (Clips VOD)",
                    "callback_data": "activar_p2",
                }
            ],
            [
                {
                    "text": "📊 Estadísticas TikTok",
                    "callback_data": "ver_stats",
                }
            ],
        ]
    }

    return telegram_send_message(
        chat_id,
        "🧭 *Centro de proyectos de Kurara*\n\n"
        "Selecciona la acción que quieres ejecutar:",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


def telegram_answer_callback_query(callback_query_id, text=None):
    payload = {
        "callback_query_id": callback_query_id,
    }

    if text:
        payload["text"] = str(text)[:180]

    return telegram_api_call(
        "answerCallbackQuery",
        payload,
    )


def execute_bridge_action(chat_id, accion, action_label):
    try:
        telegram_send_message(
            chat_id,
            f"⏳ Kurara está procesando: {action_label}...",
        )

        result = call_kurara_bridge(accion)
        message = result.get("mensaje")

        if message is None or str(message).strip() == "":
            if result.get("error"):
                message = f"⚠️ {result['error']}"
            else:
                message = (
                    "⚠️ El Worker respondió, pero no incluyó el campo "
                    "'mensaje' en su JSON."
                )

        telegram_send_message(
            chat_id,
            str(message),
        )

        try:
            send_telemetry_to_panel(
                "bridge_action",
                accion,
                chat_id,
                "Cloudflare Worker",
                "completed",
            )
        except Exception as telemetry_error:
            print(
                "[Kurara OS] Error enviando telemetría de bridge:",
                telemetry_error,
            )

    except Exception as error:
        traceback_text = traceback.format_exc()[-1000:]

        print(
            "[Kurara OS] Error ejecutando acción del bridge:",
            traceback_text,
            file=sys.stderr,
        )

        error_text = (
            "⚠️ No se pudo completar la acción.\n\n"
            f"Error: {str(error)[:700]}\n\n"
            "Diagnóstico (últimos 1000 caracteres):\n"
            f"{traceback_text}"
        )

        try:
            telegram_send_message(
                chat_id,
                error_text,
            )
        except Exception as telegram_error:
            print(
                "[Kurara OS] No se pudo enviar el traceback por Telegram:",
                telegram_error,
                file=sys.stderr,
            )

        try:
            send_telemetry_to_panel(
                "bridge_action",
                accion,
                chat_id,
                "Cloudflare Worker",
                "error",
            )
        except Exception as telemetry_error:
            print(
                "[Kurara OS] Error enviando telemetría del fallo:",
                telemetry_error,
                file=sys.stderr,
            )


def process_telegram_callback(callback_query):
    if not isinstance(callback_query, dict):
        return

    callback_id = callback_query.get("id")
    message = callback_query.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")

    if callback_id:
        try:
            telegram_answer_callback_query(callback_id)
        except Exception as error:
            print(
                "[Kurara OS] No se pudo confirmar callback de Telegram:",
                error,
            )

    if chat_id is None or str(chat_id) != str(TELEGRAM_CHAT_ID):
        print(
            "[Kurara OS] Callback rechazado: chat_id no autorizado:",
            chat_id,
        )
        return

    data = str(callback_query.get("data", "")).strip()

    if data == "activar_p2":
        execute_bridge_action(
            chat_id,
            "ejecutar_p2",
            "Proyecto 2 (Clips VOD)",
        )

    elif data == "ver_stats":
        execute_bridge_action(
            chat_id,
            "estadisticas",
            "estadísticas de TikTok",
        )


# ============================================================
# TELEGRAM COMMANDS
# ============================================================

def telegram_help_message():
    return (
        "```\n"
        "╔══════════════════════════════╗\n"
        "║          KURARA OS           ║\n"
        "║       CENTRO DE CONTROL      ║\n"
        "╚══════════════════════════════╝\n"
        "```\n\n"
        "🧠 *CAPACIDADES ACTIVAS*\n\n"
        "• Cerebro Orquestador Central\n"
        "• Agente Editor de Vídeo\n"
        "• Agente Experto en Videojuegos\n"
        "• Agente Consultor de Inversiones\n"
        "• Agente Arquitecto de Sistemas\n"
        "• Gemini como proveedor principal (si está configurado)\n"
        "• OpenRouter como proveedor de respaldo\n"
        "• Router automático entre proveedores\n"
        "• Memoria persistente mediante Airtable\n"
        "• Memoria de conocimiento fijado\n"
        "• Compresión de contexto Headroom\n"
        "• Identidad dinámica de Kurara OS\n"
        "• Telemetría opcional mediante n8n\n"
        "• Procesamiento de consultas por Telegram\n"
        "• Analizador nativo de comandos\n\n"
        "⚙️ *COMANDOS ACTIVOS*\n\n"
        "*/start*\n"
        "Muestra el menú local de Kurara.\n\n"
        "*/help*\n"
        "Muestra esta ayuda sin llamar al Worker.\n\n"
        "*/ayuda*\n"
        "Alias de `/help`.\n\n"
        "*/proyectos*\n"
        "Abre el menú de proyectos y estadísticas.\n\n"
        "*/p2*\n"
        "Ejecuta el Proyecto 2 (Clips VOD).\n\n"
        "*/stats*\n"
        "Consulta las estadísticas de TikTok.\n\n"
        "*/ejecutar [nombre_proyecto]*\n"
        "Intercepta el nombre del proyecto y prepara "
        "la ejecución remota mediante la integración "
        "con GitHub.\n\n"
        "*/exit*\n"
        "Activa el botón del pánico y detiene el núcleo "
        "orquestador sin autoreactivación.\n\n"
        "🧠 *ORQUESTACIÓN AUTOMÁTICA*\n\n"
        "Las consultas normales se analizan automáticamente "
        "y se asignan al agente especializado correspondiente."
    )


def parse_telegram_command(text):
    text = str(text).strip()

    if not text.startswith("/"):
        return None, []

    parts = text.split()

    if not parts:
        return None, []

    command = parts[0]
    command = command.split("@", 1)[0]
    command = command.lower()

    arguments = parts[1:]

    return command, arguments


def handle_telegram_command(
    chat_id,
    text,
):
    command, arguments = parse_telegram_command(text)

    if (
        command == "/exit"
        and text.strip() == "/exit"
        and not arguments
        and str(chat_id) == str(TELEGRAM_CHAT_ID)
    ):
        telegram_send_message(
            chat_id,
            "🚨 [Kurara OS] Botón del pánico activado. Procediendo a apagar el núcleo orquestador en la nube...",
        )

        telegram_send_message(
            chat_id,
            "🛑 Modo escucha finalizado con éxito. Núcleo orquestador desconectado.",
        )

        sys.exit(0)

    if command == "/start":
        telegram_send_message(
            chat_id,
            "👋 *Kurara OS está activo.*\n\n"
            "Este es el centro de control local.\n"
            "Puedes abrir los proyectos con /proyectos.",
            parse_mode="Markdown",
        )

        telegram_projects_menu(chat_id)
        return True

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

    if command == "/proyectos":
        telegram_projects_menu(chat_id)
        return True

    if command == "/p2":
        execute_bridge_action(
            chat_id,
            "ejecutar_p2",
            "Proyecto 2 (Clips VOD)",
        )
        return True

    if command in ("/stats", "/estadisticas"):
        execute_bridge_action(
            chat_id,
            "estadisticas",
            "estadísticas de TikTok",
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

        project_name = " ".join(arguments).strip()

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
# TELEGRAM MESSAGE PROCESSING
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

    send_telemetry_to_panel(
        "telegram_command" if text.startswith("/") else "telegram_message",
        text,
        chat_id,
        "Telegram",
        "received",
    )

    if text.startswith("/"):
        handle_telegram_command(
            chat_id,
            text,
        )
        return

    normalized_text = normalize_text_for_agent_selection(
        text
    ).strip()

    if normalized_text in (
        "activar proyecto",
        "activar proyectos",
    ):
        telegram_projects_menu(chat_id)
        return

    if re.search(
        r"\bejecutar\s+proyecto\s+2\b",
        normalized_text,
    ):
        execute_bridge_action(
            chat_id,
            "ejecutar_p2",
            "Proyecto 2 (Clips VOD)",
        )
        return

    if normalized_text in (
        "estadistica",
        "estadisticas",
        "estadisticas tiktok",
        "ver estadisticas",
        "ver estadisticas tiktok",
    ):
        execute_bridge_action(
            chat_id,
            "estadisticas",
            "estadísticas de TikTok",
        )
        return

    try:
        response = process_jarvis_query(text)

        telegram_send_message(
            chat_id,
            response,
        )

    except Exception as error:
        error_text = (
            "⚠️ *Error en Kurara OS*\n\n"
            f"`{str(error)[:3500]}`"
        )

        try:
            telegram_send_message(
                chat_id,
                error_text,
                parse_mode="Markdown",
            )
        except Exception as telegram_error:
            print(
                "[Kurara OS] Error enviando "
                "el error a Telegram:",
                telegram_error,
            )


# ============================================================
# AUTORELEVO ETERNO POR CÓDIGO
# ============================================================

def get_github_workflow_file():
    explicit_workflow = os.getenv(
        "KURARA_WORKFLOW_FILE"
    )

    if explicit_workflow:
        return explicit_workflow.strip()

    workflow_ref = os.getenv(
        "GITHUB_WORKFLOW_REF"
    )

    if workflow_ref:
        workflow_part = workflow_ref.split(
            "@",
            1,
        )[0]

        workflow_name = workflow_part.rsplit(
            "/",
            1,
        )[-1]

        if workflow_name:
            return workflow_name

    return GITHUB_WORKFLOW_FILE


def trigger_github_handoff():
    token = os.getenv("GITHUB_TOKEN")
    repository = os.getenv("GITHUB_REPOSITORY")

    if not token:
        raise RuntimeError(
            "GITHUB_TOKEN no está disponible para ejecutar el autorelevo."
        )

    if not repository:
        raise RuntimeError(
            "GITHUB_REPOSITORY no está disponible para ejecutar el autorelevo."
        )

    workflow_file = get_github_workflow_file()

    ref_name = os.getenv(
        "GITHUB_REF_NAME"
    ) or os.getenv(
        "KURARA_HANDOFF_REF",
        "main",
    )

    encoded_workflow = urllib.parse.quote(
        workflow_file,
        safe="",
    )

    url = (
        f"{GITHUB_API_URL}/repos/"
        f"{repository}/actions/workflows/"
        f"{encoded_workflow}/dispatches"
    )

    payload = {
        "ref": ref_name,
    }

    body = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "Kurara-OS-Mark-1",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            status = response.status

            if status not in (
                201,
                202,
                204,
            ):
                raise RuntimeError(
                    "GitHub Actions devolvió un estado "
                    f"inesperado: HTTP {status}."
                )

            return True

    except urllib.error.HTTPError as error:
        try:
            response_body = error.read().decode(
                "utf-8",
                errors="replace",
            )
        except Exception:
            response_body = str(error)

        raise RuntimeError(
            "GitHub Actions rechazó el autorelevo: "
            f"HTTP {error.code}: {response_body}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            "No se pudo conectar con GitHub Actions "
            f"durante el autorelevo: {error}"
        ) from error


def should_trigger_handoff(start_timestamp):
    if start_timestamp is None:
        return False

    elapsed = time.time() - start_timestamp

    return elapsed >= AUTO_HANDOFF_SECONDS


def perform_automatic_handoff(chat_id):
    try:
        trigger_github_handoff()

        print(
            "[Kurara OS] Nuevo workflow de GitHub Actions "
            "disparado correctamente. Cerrando instancia actual."
        )

    except Exception as error:
        print(
            "[Kurara OS] No se pudo disparar el nuevo workflow "
            "de GitHub Actions:",
            error,
        )

        print(
            "[Kurara OS] Cerrando igualmente la instancia actual "
            "para evitar que continúe el bucle antiguo."
        )

    finally:
        sys.exit(0)


# ============================================================
# TELEGRAM BOT LOOP
# ============================================================

def run_telegram_bot(start_timestamp):
    validate_environment(
        require_telegram=True
    )

    print(
        "[Kurara OS] Bot de Telegram iniciado."
    )

    offset = None

    while True:
        payload = {
            "timeout": TELEGRAM_POLL_TIMEOUT,
            "allowed_updates": [
                "message",
                "callback_query",
            ],
        }

        if offset is not None:
            payload["offset"] = offset

        try:
            result = telegram_api_call(
                "getUpdates",
                payload,
            )

            if not result.get(
                "ok",
                False,
            ):
                print(
                    "[Kurara OS] Telegram devolvió "
                    "una respuesta no válida."
                )

                time.sleep(3)
                continue

            updates = result.get(
                "result",
                [],
            )

            for update in updates:
                offset = (
                    int(
                        update.get(
                            "update_id",
                            0,
                        )
                    )
                    + 1
                )

                message = update.get("message")

                if message:
                    process_telegram_message(message)

                callback_query = update.get("callback_query")

                if callback_query:
                    process_telegram_callback(callback_query)

            if should_trigger_handoff(start_timestamp):
                perform_automatic_handoff(
                    TELEGRAM_CHAT_ID
                )
                sys.exit(0)

            time.sleep(3)

        except KeyboardInterrupt:
            print(
                "[Kurara OS] Bot detenido."
            )
            break

        except Exception as error:
            print(
                "[Kurara OS] Error en polling "
                "de Telegram:",
                error,
            )
            time.sleep(5)


# ============================================================
# CLI
# ============================================================

def main():
    start_timestamp = time.time()

    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "Falta TELEGRAM_BOT_TOKEN. Kurara OS no puede iniciar Telegram."
        )

    run_telegram_bot(
        start_timestamp
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print(
            "\n[Kurara OS] Proceso detenido."
        )
        sys.exit(0)

    except Exception as error:
        print(
            "[Kurara OS] ERROR:",
            str(error),
            file=sys.stderr,
        )
        sys.exit(1)
