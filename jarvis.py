import os
import sys

import google.generativeai as genai
from dotenv import load_dotenv
from openai import OpenAI


# ============================================================
# CONFIGURACIÓN
# ============================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# Modelo principal de Gemini.
GEMINI_MODEL = "gemini-2.0-flash"

# Modelo gratuito de respaldo en OpenRouter.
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
        print("ERROR: Falta GEMINI_API_KEY en el archivo .env")
        sys.exit(1)

    if not OPENROUTER_API_KEY:
        print("ERROR: Falta OPENROUTER_API_KEY en el archivo .env")
        sys.exit(1)


# ============================================================
# CONFIGURAR GEMINI
# ============================================================

def configure_gemini():
    """
    Configura la librería oficial de Gemini.
    """

    genai.configure(
        api_key=GEMINI_API_KEY
    )


# ============================================================
# GEMINI - IA PRINCIPAL
# ============================================================

def ask_gemini(prompt):
    """
    Envía una consulta a Gemini.

    Devuelve:
        str -> respuesta generada por Gemini

    Si Gemini produce un error, la excepción se propaga
    al router para activar el fallback.
    """

    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL
    )

    response = model.generate_content(
        prompt,
        generation_config={
            "max_output_tokens": MAX_TOKENS
        }
    )

    # Comprobamos que Gemini realmente haya generado texto.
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

    return response.choices[0].message.content


# ============================================================
# DETERMINAR SI GEMINI DEBE ACTIVAR EL FALLBACK
# ============================================================

def should_fallback(error):
    """
    Determina si un error de Gemini debe provocar
    el cambio automático a OpenRouter.

    Se consideran recuperables principalmente:

        429 -> límite de cuota / demasiadas peticiones
        500 -> error temporal del servidor
        503 -> servicio temporalmente no disponible

    También comprobamos mensajes relacionados con:
        - quota
        - rate limit
        - resource exhausted
        - unavailable
        - overloaded
    """

    error_text = str(error).lower()

    # Errores habituales relacionados con cuota,
    # saturación o disponibilidad temporal.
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

    Flujo:

        1. Gemini
        2. Si Gemini falla por cuota/saturación/error temporal:
           OpenRouter

    El error de Gemini no se muestra al usuario cuando
    se puede realizar correctamente el fallback.
    """

    try:

        # ----------------------------------------------------
        # PRIMER INTENTO: GEMINI
        # ----------------------------------------------------

        return ask_gemini(prompt)

    except Exception as error:

        # ----------------------------------------------------
        # GEMINI FALLA
        # ----------------------------------------------------

        if should_fallback(error):

            # No mostramos el error técnico de Gemini.
            # Pasamos directamente al modelo de respaldo.

            return ask_openrouter(prompt)

        # ----------------------------------------------------
        # ERROR NO RECUPERABLE
        # ----------------------------------------------------

        raise


# ============================================================
# MAIN
# ============================================================

def main():

    # --------------------------------------------------------
    # Comprobar variables de entorno
    # --------------------------------------------------------

    validate_environment()

    # --------------------------------------------------------
    # Configurar Gemini
    # --------------------------------------------------------

    configure_gemini()

    print("Jarvis LLM Router")
    print("=================")
    print()

    # --------------------------------------------------------
    # Obtener consulta
    # --------------------------------------------------------

    prompt = input("Tú: ").strip()

    if not prompt:
        print("No se ha introducido ninguna consulta.")
        return

    # --------------------------------------------------------
    # Ejecutar router
    # --------------------------------------------------------

    try:

        response = ask_jarvis(prompt)

        print()
        print("Jarvis:")
        print(response)

    except Exception as error:

        # Este error solamente aparece si Gemini no pudo
        # responder y tampoco se pudo utilizar OpenRouter.

        print()
        print("ERROR: No se pudo obtener una respuesta.")
        print(f"Detalle técnico: {error}")


# ============================================================
# PUNTO DE ENTRADA
# ============================================================

if __name__ == "__main__":
    main()
