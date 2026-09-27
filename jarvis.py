import os
import re
import sys
import json
import urllib.request
import urllib.error
import urllib.parse

from dotenv import load_dotenv
import google.genai as genai
from openai import OpenAI


load_dotenv()


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

AIRTABLE_PERSONAL_ACCESS_TOKEN = os.getenv(
    "AIRTABLE_PERSONAL_ACCESS_TOKEN"
)
AIRTABLE_BASE_ID = os.getenv(
    "AIRTABLE_BASE_ID"
)

GEMINI_MODEL = "gemini-3.8-flash"
OPENROUTER_MODEL = "meta-llama/llama-3-8b-instruct:free"

MAX_TOKENS = 1024
MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256
AIRTABLE_TABLE = "Jarvis"


def validate_environment():
    if not GEMINI_API_KEY:
        print("ERROR: Falta GEMINI_API_KEY")
        sys.exit(1)

    if not OPENROUTER_API_KEY:
        print("ERROR: Falta OPENROUTER_API_KEY")
        sys.exit(1)


def compress_prompt(prompt):
    """
    Optimiza el texto antes de enviarlo al modelo.

    - Elimina espacios múltiples fuera de bloques de código.
    - Elimina líneas vacías consecutivas.
    - Dentro de bloques de código:
      - Elimina comentarios completos de Python (#).
      - Elimina comentarios completos de JavaScript/C-like (//).
      - Elimina líneas vacías.
      - Conserva el código y la estructura necesaria.
    """

    original_length = len(prompt)

    prompt = prompt.replace("\r\n", "\n").replace("\r", "\n")

    parts = re.split(
        r"(```.*?```)",
        prompt,
        flags=re.DOTALL
    )

    compressed_parts = []

    for part in parts:

        # ----------------------------------------------------
        # BLOQUE DE CÓDIGO
        # ----------------------------------------------------

        if part.startswith("```") and part.endswith("```"):

            lines = part.split("\n")

            if len(lines) >= 2:
                opening = lines[0]
                closing = lines[-1]
                code_lines = lines[1:-1]

                cleaned_code = []

                for line in code_lines:
                    stripped = line.strip()

                    if not stripped:
                        continue

                    if stripped.startswith("#"):
                        continue

                    if stripped.startswith("//"):
                        continue

                    cleaned_code.append(line.rstrip())

                compressed_parts.append(
                    opening
                    + "\n"
                    + "\n".join(cleaned_code)
                    + "\n"
                    + closing
                )

            else:
                compressed_parts.append(part)

        # ----------------------------------------------------
        # TEXTO NORMAL
        # ----------------------------------------------------

        else:
            part = re.sub(
                r"[ \t]+",
                " ",
                part
            )

            part = re.sub(
                r"\n[ \t]*\n+",
                "\n",
                part
            )

            compressed_parts.append(part)

    compressed = "".join(compressed_parts)

    compressed = compressed.strip()

    compressed = re.sub(
        r"\n[ \t]*\n[ \t]*\n+",
        "\n\n",
        compressed
    )

    compressed_length = len(compressed)

    if original_length > 0:
        saved_characters = (
            original_length - compressed_length
        )

        saved_percentage = (
            saved_characters / original_length
        ) * 100

    else:
        saved_characters = 0
        saved_percentage = 0

    print(
        f"[Headroom] Texto optimizado: "
        f"ahorrado un {saved_percentage:.1f}% "
        f"({saved_characters} caracteres)"
    )

    return compressed


def get_airtable_history():
    """
    Recupera los últimos registros disponibles de Airtable.

    Si Airtable no está configurado o falla, devuelve una lista vacía
    para que Jarvis pueda continuar funcionando normalmente.
    """

    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        print(
            "[Aviso Airtable] Falta "
            "AIRTABLE_PERSONAL_ACCESS_TOKEN. "
            "No se cargará memoria."
        )
        return []

    if not AIRTABLE_BASE_ID:
        print(
            "[Aviso Airtable] Falta AIRTABLE_BASE_ID. "
            "No se cargará memoria."
        )
        return []

    query_params = urllib.parse.urlencode(
        {
            "pageSize": "10"
        }
    )

    url = (
        f"https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/"
        f"{urllib.parse.quote(AIRTABLE_TABLE, safe='')}"
        f"?{query_params}"
    )

    request = urllib.request.Request(
        url,
        method="GET"
    )

    request.add_header(
        "Authorization",
        f"Bearer {AIRTABLE_PERSONAL_ACCESS_TOKEN}"
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:

            status_code = response.getcode()

            if status_code < 200 or status_code >= 300:
                raise RuntimeError(
                    f"Airtable respondió con HTTP "
                    f"{status_code}."
                )

            response_data = response.read().decode(
                "utf-8"
            )

        data = json.loads(response_data)

        records = data.get("records", [])

        if records:
            print(
                f"[Memoria] Recuperados "
                f"{len(records)} registros de Airtable."
            )

        return records

    except urllib.error.HTTPError as error:
        print(
            "[Aviso Airtable] Error HTTP al cargar "
            f"memoria: {error.code}"
        )

    except urllib.error.URLError as error:
        print(
            "[Aviso Airtable] Error de conexión al "
            f"cargar memoria: {error}"
        )

    except Exception as error:
        print(
            "[Aviso Airtable] No se pudo cargar "
            f"la memoria: {error}"
        )

    return []


def condense_history(history_records):
    """
    Convierte el historial de Airtable en memoria condensada.

    Si el historial no supera MEMORY_MAX_CHARS, se utiliza directamente.

    Si supera el límite, Gemini genera un resumen ultra-ligero
    conservando únicamente datos técnicos, enlaces y decisiones clave.
    """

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
            "CONSULTA:\n"
            + consulta
            + "\n"
            + "RESPUESTA:\n"
            + respuesta
            + "\n"
            + "PROVEEDOR:\n"
            + proveedor
        )

    history_text = "\n\n---\n\n".join(
        history_parts
    ).strip()

    if not history_text:
        return ""

    if len(history_text) <= MEMORY_MAX_CHARS:
        print(
            "[Memoria] Historial dentro del límite. "
            "No es necesario condensarlo."
        )
        return history_text

    print(
        "[Memoria] Historial superior a "
        f"{MEMORY_MAX_CHARS} caracteres. "
        "Condensando con Gemini..."
    )

    condensation_prompt = (
        "Resume el siguiente historial de conversación "
        "manteniendo solo los datos técnicos, enlaces y "
        "decisiones clave en menos de 5 líneas.\n\n"
        f"{history_text}"
    )

    try:
        client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=condensation_prompt,
            config={
                "max_output_tokens": MEMORY_MAX_OUTPUT_TOKENS
            }
        )

        if not response or not response.text:
            raise RuntimeError(
                "Gemini no devolvió una condensación."
            )

        condensed = response.text.strip()

        print(
            "[Memoria] Historial condensado "
            f"({len(history_text)} → "
            f"{len(condensed)} caracteres)."
        )

        return condensed

    except Exception as error:
        print(
            "[Aviso Memoria] No se pudo condensar "
            f"el historial con Gemini: {error}"
        )

        # Como fallback, conservar solamente los últimos
        # caracteres del historial para evitar enviar un
        # contexto gigantesco al router.
        fallback = history_text[-MEMORY_MAX_CHARS:]

        print(
            "[Memoria] Utilizando memoria de emergencia "
            f"de los últimos {MEMORY_MAX_CHARS} caracteres."
        )

        return fallback


def build_prompt_with_memory(consulta, memoria):
    """
    Combina la memoria condensada con la nueva consulta.

    La memoria se presenta como contexto previo y la consulta
    del usuario permanece claramente separada.
    """

    if not memoria:
        return consulta

    return (
        "MEMORIA PREVIA DE JARVIS:\n"
        "Utiliza esta información como contexto cuando sea "
        "relevante para responder a la nueva consulta. "
        "No inventes información que no aparezca aquí.\n\n"
        f"{memoria}\n\n"
        "--- NUEVA CONSULTA DEL USUARIO ---\n"
        f"{consulta}"
    )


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

    return response.text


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

    if not response.choices:
        raise RuntimeError(
            "OpenRouter no devolvió respuesta."
        )

    return response.choices[0].message.content


def ask_jarvis(prompt):
    try:
        response = ask_gemini(prompt)

        return response, "Gemini"

    except Exception as error:
        print(
            "[Aviso] Fallo en Gemini, activando "
            "enrutador a OpenRouter. "
            f"Detalle: {error}"
        )

        response = ask_openrouter(prompt)

        return response, "Llama (OpenRouter)"


def save_to_airtable(
    consulta,
    respuesta,
    proveedor
):
    """
    Guarda la consulta, respuesta y proveedor utilizado
    en Airtable utilizando únicamente urllib.request.
    """

    if not AIRTABLE_PERSONAL_ACCESS_TOKEN:
        print(
            "[Aviso Airtable] Falta "
            "AIRTABLE_PERSONAL_ACCESS_TOKEN. "
            "No se guardará la conversación."
        )
        return

    if not AIRTABLE_BASE_ID:
        print(
            "[Aviso Airtable] Falta "
            "AIRTABLE_BASE_ID. "
            "No se guardará la conversación."
        )
        return

    url = (
        f"https://api.airtable.com/v0/"
        f"{AIRTABLE_BASE_ID}/"
        f"{urllib.parse.quote(AIRTABLE_TABLE, safe='')}"
    )

    payload = {
        "records": [
            {
                "fields": {
                    "Consulta": consulta,
                    "Respuesta": respuesta,
                    "Proveedor": proveedor
                }
            }
        ]
    }

    data = json.dumps(
        payload
    ).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        method="POST"
    )

    request.add_header(
        "Authorization",
        f"Bearer {AIRTABLE_PERSONAL_ACCESS_TOKEN}"
    )

    request.add_header(
        "Content-Type",
        "application/json"
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:

            status_code = response.getcode()

            if status_code < 200 or status_code >= 300:
                raise RuntimeError(
                    f"Airtable respondió con HTTP "
                    f"{status_code}."
                )

        print(
            "[Airtable] Conversación guardada "
            "correctamente."
        )

    except urllib.error.HTTPError as error:
        try:
            error_body = error.read().decode(
                "utf-8",
                errors="replace"
            )
        except Exception:
            error_body = str(error)

        print(
            "[Aviso Airtable] Error HTTP "
            f"{error.code}: {error_body}"
        )

    except urllib.error.URLError as error:
        print(
            "[Aviso Airtable] Error de conexión: "
            f"{error}"
        )

    except Exception as error:
        print(
            "[Aviso Airtable] No se pudo guardar "
            f"la conversación: {error}"
        )


def main():
    validate_environment()

    # GitHub Actions proporciona la consulta como argumento:
    # python jarvis.py "${{ github.event.inputs.consulta }}"
    #
    # No se utiliza input(), evitando EOFError en
    # GitHub Actions.

    if len(sys.argv) > 1:
        user_query = " ".join(
            sys.argv[1:]
        ).strip()

    else:
        print(
            "ERROR: No se proporcionó ninguna consulta "
            "desde el flujo de trabajo."
        )
        return

    if not user_query:
        print("ERROR: La consulta está vacía.")
        return

    print("Jarvis LLM Router Activo")
    print("========================")

    # --------------------------------------------------------
    # MEMORIA - RECUPERAR HISTORIAL
    # --------------------------------------------------------

    history_records = get_airtable_history()

    memoria = condense_history(
        history_records
    )

    # --------------------------------------------------------
    # CONSTRUIR CONSULTA CON MEMORIA
    # --------------------------------------------------------

    prompt = build_prompt_with_memory(
        user_query,
        memoria
    )

    # --------------------------------------------------------
    # HEADROOM - COMPRESIÓN DEL PROMPT
    # --------------------------------------------------------

    prompt = compress_prompt(prompt)

    if not prompt:
        print(
            "ERROR: La consulta quedó vacía "
            "después de la compresión."
        )
        return

    # --------------------------------------------------------
    # EJECUTAR ROUTER
    # --------------------------------------------------------

    try:
        response, proveedor = ask_jarvis(
            prompt
        )

        print(
            f"\nJarvis:\n{response}"
        )

        # ----------------------------------------------------
        # AIRTABLE - GUARDAR CONVERSACIÓN
        # ----------------------------------------------------

        save_to_airtable(
            consulta=user_query,
            respuesta=response,
            proveedor=proveedor
        )

    except Exception as error:
        print(
            f"\nERROR: Fallo total del sistema. "
            f"Detalle: {error}"
        )


if __name__ == "__main__":
    main()
