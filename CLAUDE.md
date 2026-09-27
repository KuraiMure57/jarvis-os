# CLAUDE.md — Manual de Contexto Permanente de Jarvis OS

## 1. Nombre del Proyecto y Objetivo Principal

**Nombre del proyecto:** Jarvis OS

**Objetivo principal:**

Jarvis OS es un asistente personal basado en inteligencia artificial que utiliza un sistema de enrutamiento entre diferentes proveedores de modelos de lenguaje.

El objetivo principal es proporcionar un asistente flexible, gratuito o de muy bajo coste, capaz de recibir una consulta del usuario, procesarla y utilizar automáticamente el proveedor disponible.

El sistema debe poder evolucionar progresivamente para incorporar nuevas capacidades, como:

- Procesamiento y transcripción de vídeos.
- Análisis de contenido multimedia.
- Automatizaciones mediante GitHub Actions.
- Integración con nuevas APIs y proveedores de IA.
- Sistemas de fallback cuando un proveedor no está disponible.
- Procesamiento y optimización de prompts antes de enviarlos a los modelos.

La prioridad es mantener una arquitectura sencilla, modular y fácil de mantener.


## 2. Tecnologías Utilizadas

### Lenguaje principal

- Python 3.11+

### Automatización

- GitHub Actions
- Workflows mediante archivos YAML
- `workflow_dispatch` para ejecuciones manuales

### Modelos de IA

#### Proveedor principal

Google Gemini mediante el SDK:

```text
google-genai
