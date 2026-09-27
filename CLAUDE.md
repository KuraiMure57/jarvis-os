# CLAUDE.md — Manual de Contexto Permanente de Jarvis OS

## 1. Nombre del Proyecto y Objetivo Principal
**Nombre del proyecto:** Jarvis OS

**Objetivo principal:**
Jarvis OS es un asistente personal basado en inteligencia artificial que utiliza un sistema de enrutamiento entre diferentes proveedores de modelos de lenguaje.
El objetivo principal es proporcionar un asistente flexible, gratuito o de muy bajo coste, capaz de recibir una consulta del usuario, procesarla y utilizar automáticamente el proveedor disponible.

La prioridad es mantener una arquitectura sencilla, modular y fácil de mantener sin servidores 24/7.

## 2. Tecnologías Utilizadas
- **Lenguaje principal:** Python 3.11+
- **Automatización:** GitHub Actions (workflows manuales mediante `workflow_dispatch`).
- **Modelos de IA:** Google Gemini (SDK oficial `google-genai`) como motor principal y OpenRouter (modelos `:free`) como sistema de fallback automático.
- **Base de Datos Visual:** Airtable (vía peticiones HTTP nativas con `urllib.request`).

## 3. Estructura del Repositorio
- `jarvis.py`: Script central de Python. Contiene el compresor de tokens, el lector de historial condensado de Airtable, el router automático de LLMs y el inyector de datos final.
- `.github/workflows/run_jarvis.yml`: Automatizador en la nube. Instala dependencias, inyecta de forma segura los Secrets, descarga el audio de los vídeos usando `yt-dlp` y gestiona la transcripción con Whisper `base`.
- `.env`: Plantilla local para desarrollo (no subir claves reales aquí).

## 4. Comandos Frecuentes
Para ejecutar el script de forma manual pasándole una consulta directa por línea de comandos:
```bash
python jarvis.py "Tu consulta o pregunta aquí"
```

## 5. Reglas de Desarrollo del Proyecto
- **Economía de tokens:** Las respuestas e instrucciones deben ir directo al grano, omitiendo saludos o textos de relleno decorativos.
- **Seguridad estricta:** Jamás escribir credenciales o llaves API en texto plano dentro del código. Usar siempre variables de entorno y los Repository Secrets de GitHub.
- **Independencia de librerías:** Priorizar el uso de librerías nativas de Python (como `urllib` para Airtable) para agilizar las ejecuciones en el servidor.

## 6. Capacidades Actuales y Plan de Escalabilidad

### 6.1 Habilidad de Compresión — Headroom
Jarvis incorpora un sistema de optimización de prompts antes de enviarlos al enrutador de modelos.

#### Funciones principales
- Normaliza saltos de línea.
- Elimina espacios y líneas vacías innecesarias.
- Detecta bloques de código delimitados mediante triple backtick e integra limpieza de comentarios inútiles.
- Calcula y muestra el porcentaje aproximado de caracteres ahorrados en la consola.

### 6.2 Habilidad de Memoria Condensada
Jarvis utiliza Airtable como almacenamiento persistente del historial de conversaciones.
Antes de procesar una nueva consulta:
1. Recupera los últimos registros disponibles de Airtable.
2. Construye un historial textual.
3. Si supera los 2000 caracteres, utiliza Gemini de fondo para resumir el contexto manteniendo solo los datos técnicos, enlaces y decisiones clave en menos de 5 líneas antes de enviar la nueva consulta.

### 6.3 Habilidad Visual — Airtable
Airtable actúa como una base de datos visual y gratuita para consultar y revisar el historial de Jarvis.
La tabla principal utiliza la siguiente estructura exacta:
- `consulta`: Texto original enviado por el usuario o transcripción del vídeo.
- `respuesta`: Respuesta resumida o generada por Jarvis.
- `proveedor`: Modelo/proveedor de IA que salvó la respuesta (Gemini o Llama).

### 6.4 Arquitectura Actual Flujo General
```text
Usuario ➔ GitHub Actions (Whisper Audio) ➔ Historial Airtable ➔ Condensación de Memoria ➔ Headroom (Compresor) ➔ Router (Gemini o OpenRouter Fallback) ➔ Guardado final en Airtable
```

### 6.5 Próximos Objetivos de Escalabilidad
- **Módulo de Alertas Automáticas:** Creación de un sistema de notificaciones automáticas para alertar de fallos o fines de tareas vía Telegram o Discord.
- **Enrutador Local:** Integración de un tercer nivel de fallback personal ejecutando un modelo local open-source mediante Ollama cuando el hardware lo permita.
- **Sistema de Herramientas:** Convertir a Jarvis en un agente capaz de decidir de forma inteligente si necesita usar la herramienta web, la herramienta de vídeo o el analizador de código según la intención del input.

### 6.6 Principio de Escalabilidad

Cada nueva funcionalidad debe seguir tres principios básicos:

1. **No romper las capacidades existentes.**
2. **Mantener los proveedores intercambiables.**
3. **Añadir complejidad únicamente cuando aporte una capacidad real al asistente.**

La evolución objetivo de Jarvis OS es pasar progresivamente de un simple script que consulta un LLM a un sistema modular de agente personal:

```text
                         +----------------+
                         |    JARVIS OS   |
                         +-------+--------+
                                 |
              +------------------+------------------+
              |                  |                  |
              v                  v                  v
       +-------------+    +-------------+    +-------------+
       |   MEMORIA   |    | HERRAMIENTAS|    |   ROUTER    |
       +------+------+    +------+------+    +------+------+
              |                  |                  |
              v                  v                  v
       +-------------+    +-------------+    +-------------+
       |  Airtable   |    | Vídeo / Web |    |   Gemini    |
       +------+------+    | / Código... |    +------+------+
              |           +-------------+           |
              v                                      v
       +-------------+                        +-------------+
       | Condensación|                        | OpenRouter  |
       +-------------+                        +------+------+
                                                       |
                                                       v
                                                +-------------+
                                                | Modelo local|
                                                |  (Ollama)   |
                                                +------+------+
                                                       |
                         +-----------------------------+
                         |
                         v
                  +-------------+
                  |  Respuesta  |
                  +------+------+
                         |
                         v
              +---------------------+
              | Persistencia /      |
              | Alertas automáticas |
              +---------------------+
```

**Objetivo a largo plazo:** construir un asistente personal modular, persistente, económico, resistente a fallos de proveedores y capaz de ampliar sus herramientas progresivamente sin necesidad de rediseñar todo el sistema.
