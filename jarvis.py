import os
import re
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

    # Normalizar saltos de línea.
    prompt = prompt.replace("\r\n", "\n").replace("\r", "\n")

    # Detectar bloques de código delimitados por ```
    parts = re.split(r"(```.*?```)", prompt, flags=re.DOTALL)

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

                    # Eliminar líneas completamente vacías.
                    if not stripped:
                        continue

                    # Eliminar comentarios completos de Python.
                    if stripped.startswith("#"):
                        continue

                    # Eliminar comentarios completos de JavaScript,
                    # TypeScript, Java, C, C++, etc.
                    if stripped.startswith("//"):
                        continue

                    # Eliminar espacios finales.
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
            # Convertir múltiples espacios/tabs en un único espacio.
            part = re.sub(r"[ \t]+", " ", part)

            # Eliminar líneas vacías consecutivas.
            part = re.sub(r"\n[ \t]*\n+", "\n", part)

            compressed_parts.append(part)

    compressed = "".join(compressed_parts)

    # Limpiar espacios innecesarios al principio y final.
    compressed = compressed.strip()

    # Eliminar saltos de línea vacíos que puedan haber quedado
    # alrededor de los bloques de código.
    compressed = re.sub(
        r"\n[ \t]*\n[ \t]*\n+",
        "\n\n",
        compressed
    )

    compressed_length = len(compressed)

    # --------------------------------------------------------
    # CALCULAR AHORRO
    # --------------------------------------------------------

    if original_length > 0:
        saved_characters = original_length - compressed_length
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

    # --------------------------------------------------------
    # HEADROOM - COMPRESIÓN DEL PROMPT
    # --------------------------------------------------------

    prompt = compress_prompt(prompt)

    if not prompt:
        print("ERROR: La consulta quedó vacía después de la compresión.")
        return

    # --------------------------------------------------------
    # EJECUTAR ROUTER
    # --------------------------------------------------------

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
