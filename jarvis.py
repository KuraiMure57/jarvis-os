import os
import sys

from dotenv import load_dotenv
import google.genai as genai
from openai import OpenAI


load_dotenv()


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

GEMINI_MODEL = "gemini-3.8-flash"
OPENROUTER_MODEL = "meta-llama/llama-3-8b-instruct:free"
MAX_TOKENS = 1024


def validate_environment():
    if not GEMINI_API_KEY:
        print("ERROR: Falta GEMINI_API_KEY")
        sys.exit(1)

    if not OPENROUTER_API_KEY:
        print("ERROR: Falta OPENROUTER_API_KEY")
        sys.exit(1)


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
        return ask_gemini(prompt)

    except Exception as error:
        print(
            "[Aviso] Fallo en Gemini, activando enrutador "
            f"a OpenRouter. Detalle: {error}"
        )

        return ask_openrouter(prompt)


def main():
    validate_environment()

    # GitHub Actions proporciona la consulta como argumento:
    # python jarvis.py "${{ github.event.inputs.consulta }}"
    #
    # Si existe un argumento, se utiliza directamente.
    # No se ejecuta input(), evitando EOFError en GitHub Actions.

    if len(sys.argv) > 1:
        prompt = " ".join(sys.argv[1:]).strip()
    else:
        print(
            "ERROR: No se proporcionó ninguna consulta "
            "desde el flujo de trabajo."
        )
        return

    if not prompt:
        print("ERROR: La consulta está vacía.")
        return

    print("Jarvis LLM Router Activo")
    print("========================")

    try:
        response = ask_jarvis(prompt)

        print(f"\nJarvis:\n{response}")

    except Exception as error:
        print(
            f"\nERROR: Fallo total del sistema. "
            f"Detalle: {error}"
        )


if __name__ == "__main__":
    main()
