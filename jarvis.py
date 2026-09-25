import os
import sys

from dotenv import load_dotenv
from google import genai
from openai import OpenAI


# ============================================================
# CONFIGURACIÓN
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

GEMINI_MODEL = "gemini-2.0-flash"
OPENROUTER_MODEL = "meta-llama/llama-3-8b-instruct:free"

MAX_TOKENS = 1024


# ============================================================
# VALIDACIÓN DE CREDENCIALES
# ============================================================

def validate_environment():
    """
    Comprueba que las claves necesarias existen
    en las variables de entorno.
    """

    if not GEMINI_API_KEY:
        print("ERROR: Falta GEMINI_API_KEY en las variables de entorno.")
        sys.exit(1)

    if not OPENROUTER_API_KEY:
        print("ERROR: Falta OPENROUTER_API_KEY en las variables de entorno.")
        sys.exit(1)


# ============================================================
# CLIENTE DE GEMINI
# ============================================================

def create_gemini_client():
    """
    Crea el cliente oficial de Google Gemini.
    """

    return genai.Client(
        api_key=GEMINI_API_KEY
    )


# ============================================================
# GEMINI - IA PRINCIPAL
# ============================================================

def ask_gemini(client, prompt):
    """
    Envía una consulta a Gemini utilizando la nueva
    librería oficial google.genai.
    """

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


# ============================================================
# OPENROUTER - FALLBACK
# ============================================================

def create_openrouter_client():
    """
    Crea el cliente de OpenRouter utilizando
    la interfaz compatible con OpenAI.
    """

    return OpenAI(
        api_key=OPENROUTER_API_KEY,
        base_url="https://openrouter.ai/api/v1"
    )


def ask_openrouter(prompt):
    """
    Envía la misma consulta a OpenRouter utilizando
    un modelo gratuito.
    """

    client = create_openrouter_client()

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
            "OpenRouter no devolvió ninguna respuesta."
        )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError(
            "OpenRouter devolvió una respuesta vacía."
        )

    return content


# ============================================================
# DETERMINAR SI GEMINI DEBE ACTIVAR EL FALLBACK
# ============================================================

def should_fallback(error):
    """
    Determina si un error de Gemini debe provocar
    el cambio automático a OpenRouter.

    Se consideran recuperables los errores relacionados
    con cuota, límites, saturación o errores temporales.
    """

    error_text = str(error).lower()

    fallback_keywords = [
        "429",
        "quota",
        "rate limit",
        "rate_limit",
        "resource exhausted",
        "resource_exhausted",
        "too many requests",
        "503",
        "service unavailable",
        "unavailable",
        "overloaded",
        "capacity",
        "500",
        "internal server error",
    ]

    return any(
        keyword in error_text
        for keyword in fallback_keywords
    )


# ============================================================
# ROUTER PRINCIPAL DE JARVIS
# ============================================================

def ask_jarvis(prompt):
    """
    Router principal de Jarvis.

    Primero intenta utilizar Gemini.
    Si Gemini falla por cuota, saturación o un error
    temporal, utiliza automáticamente OpenRouter.
    """

    gemini_client = create_gemini_client()

    try:
        return ask_gemini(
            gemini_client,
            prompt
        )

    except Exception as error:

        if should_fallback(error):
            return ask_openrouter(prompt)

        raise


# ============================================================
# MAIN
# ============================================================

def main():

    # --------------------------------------------------------
    # Obtener la consulta ANTES de inicializar los clientes.
    #
    # GitHub Actions ejecuta:
    #
    # python jarvis.py "${{ github.event.inputs.consulta }}"
    #
    # Por tanto, si existe sys.argv[1], utilizamos directamente
    # los argumentos y JAMÁS ejecutamos input().
    # --------------------------------------------------------

    if len(sys.argv) > 1:
        prompt = " ".join(sys.argv[1:]).strip()
    else:
        prompt = input("Tú: ").strip()

    # --------------------------------------------------------
    # Comprobar que existe una consulta
    # --------------------------------------------------------

    if not prompt:
        print("No se ha introducido ninguna consulta.")
        return

    # --------------------------------------------------------
    # Validar variables de entorno
    # --------------------------------------------------------

    validate_environment()

    # --------------------------------------------------------
    # Ejecutar Jarvis
    # --------------------------------------------------------

    try:

        response = ask_jarvis(prompt)

        print()
        print("Jarvis:")
        print(response)

    except Exception as error:

        print()
        print("ERROR: No se pudo obtener una respuesta.")
        print(f"Detalle técnico: {error}")

        sys.exit(1)


# ============================================================
# PUNTO DE ENTRADA
# ============================================================

if __name__ == "__main__":
    main()
