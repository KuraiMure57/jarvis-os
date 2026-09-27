# Kurara OS

## 1. Visión del proyecto

**Kurara OS** es un asistente personal de inteligencia artificial diseñado para funcionar como un sistema modular, persistente, económico y resistente a fallos.

El objetivo es construir un núcleo inteligente capaz de coordinar memoria, modelos de lenguaje, herramientas y agentes especializados sin depender de un servidor 24/7.

La arquitectura está pensada para crecer progresivamente sin necesidad de rediseñar el sistema completo.

---

## 2. Objetivos principales

- Mantener una IA personal con identidad dinámica.
- Utilizar proveedores intercambiables de modelos de lenguaje.
- Priorizar servicios gratuitos o de coste muy bajo.
- Mantener memoria persistente mediante Airtable.
- Ejecutar procesos desde GitHub Actions sin necesidad de infraestructura permanente.
- Permitir futuras integraciones con Telegram, Discord y otras herramientas.
- Incorporar progresivamente herramientas especializadas.
- Mantener una arquitectura modular y fácilmente ampliable.
- Evitar dependencias innecesarias y complejidad que no aporte valor.

---

## 3. Identidad

La identidad oficial y definitiva del sistema es:

**Kurara OS**

El núcleo inteligente utiliza actualmente el nombre:

**Kurara**

La identidad puede modificarse dinámicamente mediante una instrucción del usuario. Cuando el usuario solicita cambiar el nombre del asistente, la nueva identidad debe almacenarse como directiva persistente y utilizarse en las respuestas posteriores.

La instrucción de identidad inicial establece:

> Tu nombre oficial es Kurara. Eres el núcleo inteligente de Kurara OS. Nunca te llames Jarvis ni saludes de forma decorativa, ve directo al grano y mantén esta identidad en todas tus respuestas.

Si el usuario cambia posteriormente el nombre, la misma directiva debe adaptarse al nuevo nombre manteniendo la identidad del sistema.

---

## 4. Arquitectura actual

La arquitectura principal de Kurara OS es:

```text
                         +----------------+
                         |   KURARA OS    |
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
5. Flujo principal

El flujo actual de Kurara OS es:
Usuario
   |
   v
GitHub Actions / Telegram
   |
   v
Procesamiento de consulta
   |
   +----> Recuperación de memoria Airtable
   |
   +----> Detección de identidad dinámica
   |
   +----> Condensación de memoria
   |
   +----> Compresor Headroom
   |
   v
Router LLM
   |
   +----> Gemini
   |
   +----> OpenRouter / openrouter/free
   |
   v
Respuesta
   |
   v
Persistencia en Airtable
   |
   v
Telegram / GitHub Actions / usuario

6. Estructura del repositorio
   /
  ├── jarvis.py
  ├── CLAUDE.md
  ├── .env
  └── .github/
      └── workflows/
          └── run_jarvis.yml
          jarvis.py

Script central de Kurara OS.

Responsabilidades actuales:

Carga de variables de entorno.
Validación de configuración.
Compresión de prompts.
Recuperación de memoria desde Airtable.
Condensación de memoria.
Gestión de identidad dinámica.
Construcción del System Prompt.
Enrutamiento entre proveedores LLM.
Fallback automático.
Persistencia de consultas y respuestas.
Comunicación con Telegram.
Ejecución mediante línea de comandos.
Gestión de errores.
.github/workflows/run_jarvis.yml

Automatización en GitHub Actions.

Responsabilidades:

Ejecutar Kurara OS en la nube.
Permitir ejecución manual mediante workflow_dispatch.
Ejecutar consultas recibidas mediante inputs.
Ejecutar el bot de Telegram.
Instalar dependencias.
Ejecutar procesos multimedia cuando sean necesarios.
.env

Plantilla local para variables de entorno.

Nunca debe contener secretos reales dentro del repositorio.

7. Requisitos técnicos
Python 3.11+
GitHub Actions
Gemini mediante google-genai
OpenRouter mediante openai
Airtable mediante urllib.request
Telegram Bot API
python-dotenv

Dependencias principales:

google-genai
openai
python-dotenv
8. Variables de entorno

Las claves y credenciales nunca deben estar hardcodeadas.

Variables utilizadas:

GEMINI_API_KEY
OPENROUTER_API_KEY
AIRTABLE_PERSONAL_ACCESS_TOKEN
AIRTABLE_BASE_ID
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
9. Modelos y sistema de fallback
Gemini

Proveedor principal.

Modelo configurado actualmente:

GEMINI_MODEL = "gemini-3.8-flash"
OpenRouter

Proveedor de fallback.

El router utilizado actualmente es:

OPENROUTER_MODEL = "openrouter/free"

openrouter/free permite utilizar el enrutador gratuito de OpenRouter en lugar de depender de un modelo gratuito concreto que pueda dejar de estar disponible.

Flujo:

Gemini
   |
   | fallo
   v
OpenRouter / openrouter/free
   |
   | fallo
   v
Error de Kurara OS
10. Límite de generación

El límite actual de generación es:

MAX_TOKENS = 4096

Este valor debe mantenerse mientras no exista una razón técnica clara para modificarlo.

Un límite demasiado bajo puede provocar respuestas truncadas, especialmente al almacenar respuestas completas en Airtable.

11. Compresor Headroom

Kurara OS utiliza un sistema de compresión de prompts inspirado en Headroom.

Objetivos:

Reducir tokens innecesarios.
Disminuir costes.
Reducir contexto redundante.
Mantener la información importante.
Permitir que la memoria histórica pueda introducirse en el prompt sin hacerlo excesivamente grande.

Flujo:

Consulta
   +
Memoria
   +
System Prompt
   |
   v
Compresor Headroom
   |
   v
Prompt optimizado
   |
   v
LLM
12. Memoria persistente

Airtable funciona como memoria persistente de Kurara OS.

La memoria contiene principalmente:

Consultas del usuario.
Respuestas del asistente.
Proveedor utilizado.
Directivas internas relevantes.
Cambios de identidad.

Cuando la memoria supera el límite establecido, Kurara OS puede condensarla para conservar el contexto importante utilizando menos espacio.

Configuración actual:

MEMORY_MAX_CHARS = 2000
MEMORY_MAX_OUTPUT_TOKENS = 256
13. URL de Airtable

La ruta actualmente utilizada para acceder a la tabla principal es:

https://airtable.com{AIRTABLE_BASE_ID}/Table%201

La tabla utilizada actualmente es:

AIRTABLE_TABLE = "Table 1"

La URL debe conservar exactamente la ruta saneada con:

Table%201

No sustituir %20 por espacios ni modificar manualmente la estructura establecida.

14. Identidad dinámica

Kurara OS analiza cada consulta del usuario para detectar instrucciones de cambio de nombre.

Ejemplos reconocidos:

cambia tu nombre a X
ahora te llamas X
llámate X

Cuando se detecta una instrucción válida:

Se extrae el nuevo nombre.
Se valida el nombre.
Se actualiza la identidad activa.
Se crea una directiva persistente.
Se guarda la identidad en Airtable.
Se reconstruye el System Prompt.
La nueva identidad pasa a utilizarse en las respuestas posteriores.

La identidad debe sobrevivir a nuevas ejecuciones de GitHub Actions gracias a la persistencia en Airtable.

15. System Prompt

El System Prompt es obligatorio para los proveedores LLM.

Su objetivo es garantizar que la IA:

Conozca su identidad actual.
No utilice el nombre antiguo.
Mantenga la identidad entre respuestas.
Evite saludos decorativos innecesarios.
Responda directamente.
Mantenga coherencia con la identidad actual del sistema.

La identidad se construye dinámicamente:

Nombre actual
      |
      v
System Prompt
      |
      +---------> Gemini
      |
      +---------> OpenRouter
16. Airtable y persistencia

Las operaciones con Airtable se realizan mediante librerías estándar de Python siempre que sea posible.

Se prioriza:

urllib.request

en lugar de introducir dependencias adicionales innecesarias.

Las operaciones principales son:

GET  -> recuperar memoria
POST -> guardar consultas y respuestas
POST -> guardar cambios de identidad
17. Telegram

Telegram actúa como una de las principales interfaces remotas de Kurara OS.

El bot permite:

Consultar al asistente.
Recibir respuestas.
Mantener la memoria mediante Airtable.
Cambiar la identidad.
Ejecutar Kurara OS desde un dispositivo móvil.
Servir como futura interfaz de control del sistema.

Comandos básicos:

/start
/help

El resto de mensajes pueden procesarse como consultas normales.

18. GitHub Actions

GitHub Actions proporciona la infraestructura de ejecución en la nube sin necesidad de mantener un servidor personal 24/7.

El sistema permite:

workflow_dispatch

para ejecutar consultas manuales.

También puede utilizarse:

--telegram-bot

para iniciar el modo de recepción mediante Telegram.

19. Procesamiento multimedia

La arquitectura contempla procesamiento de vídeo y audio.

Herramientas utilizadas o previstas:

FFmpeg
yt-dlp
Whisper

Flujo previsto:

Vídeo
  |
  v
Extracción de audio
  |
  v
Whisper
  |
  v
Texto
  |
  v
Kurara OS

Esto permite que futuras herramientas especializadas puedan utilizar información procedente de vídeo y audio.

20. Principios de desarrollo
No romper capacidades existentes

Las nuevas funciones deben integrarse sin eliminar funcionalidades que ya funcionan.

Proveedores intercambiables

El sistema debe poder cambiar de proveedor LLM sin rediseñar toda la arquitectura.

Coste bajo

Siempre que sea posible se deben priorizar:

modelos gratuitos,
APIs gratuitas,
GitHub Actions,
servicios con free tier,
herramientas locales.
Modularidad

Cada nueva capacidad debe poder evolucionar como un módulo independiente.

Simplicidad

No introducir complejidad arquitectónica si no aporta una capacidad real.

Seguridad

Nunca:

hardcodear API keys,
publicar secretos,
almacenar credenciales dentro del código,
introducir tokens directamente en Git.
Persistencia

Las decisiones importantes del sistema deben poder sobrevivir a una nueva ejecución.

21. Próximos Objetivos de Escalabilidad

La evolución de Kurara OS se realizará progresivamente mediante módulos especializados.

21.1 Módulo de Ejecución de Proyectos vía Telegram

Objetivo:

Permitir enviar desde el móvil comandos relacionados con desarrollo y proyectos directamente a Kurara OS.

Flujo conceptual:

Móvil
  |
  v
Telegram
  |
  v
Kurara OS
  |
  v
Módulo de Ejecución de Proyectos
  |
  +----> interpretar comando
  +----> seleccionar proyecto
  +----> ejecutar tarea
  +----> comprobar resultado
  +----> informar por Telegram

Este módulo permitirá evolucionar Telegram desde una simple interfaz de consultas hacia una interfaz de control remoto del entorno de desarrollo.

Debe contemplar progresivamente:

Selección de proyecto.
Ejecución de comandos.
Modificación de archivos.
Comprobaciones.
Ejecución de tests.
Generación de informes.
Confirmaciones antes de operaciones sensibles.
21.2 Módulo Especializado de Consultas de Videojuegos y Finanzas Personales

Kurara OS incorporará módulos especializados para consultas que requieran contexto específico.

Videojuegos

El módulo deberá poder especializarse en:

Información de juegos.
Builds.
Progresión.
Objetos.
Estrategias.
Eventos.
Actualizaciones.
Análisis de contenido.
Finanzas personales

El módulo deberá orientarse a:

Seguimiento financiero personal.
Presupuestos.
Ahorro.
Inversiones.
Evolución patrimonial.
Análisis de datos introducidos por el usuario.
Consultas sobre la información financiera almacenada.

Estos módulos deberán funcionar como especialistas que proporcionen información estructurada al núcleo central de Kurara OS.

21.3 Cerebro Orquestador de Agentes

Objetivo estratégico principal:

Convertir Kurara OS en el director central de agentes especializados.

Kurara OS deberá analizar cada tarea y decidir qué agentes especializados de Claude deben activarse.

Arquitectura conceptual:
                         +----------------+
                         |    KURARA OS   |
                         |   ORQUESTADOR  |
                         +-------+--------+
                                 |
                 +---------------+---------------+
                 |               |               |
                 v               v               v
          +------------+   +------------+   +------------+
          | Agente     |   | Agente     |   | Agente     |
          | Desarrollo |   | Videojuegos|   | Finanzas   |
          +------------+   +------------+   +------------+
                 |               |               |
                 +---------------+---------------+
                                 |
                                 v
                         +---------------+
                         |  Síntesis de  |
                         |    Kurara OS  |
                         +-------+-------+
                                 |
                                 v
                            Respuesta
                         +----------------+
                         |    KURARA OS   |
                         |   ORQUESTADOR  |
                         +-------+--------+
                                 |
                 +---------------+---------------+
                 |               |               |
                 v               v               v
          +------------+   +------------+   +------------+
          | Agente     |   | Agente     |   | Agente     |
          | Desarrollo |   | Videojuegos|   | Finanzas   |
          +------------+   +------------+   +------------+
                 |               |               |
                 +---------------+---------------+
                                 |
                                 v
                         +---------------+
                         |  Síntesis de  |
                         |    Kurara OS  |
                         +-------+-------+
                                 |
                                 v
                            Respuesta
                            La visión es que Kurara OS actúe como el cerebro coordinador y pueda decidir qué agentes especializados de Claude deben activarse para cada tarea.

Ejemplo para programación:

Consulta de programación
        |
        v
Kurara OS
        |
        +----> Agente de Desarrollo
        +----> Agente de Código
        |
        v
Síntesis

Ejemplo para finanzas:

Consulta financiera
        |
        v
Kurara OS
        |
        +----> Agente de Finanzas
        +----> Agente de Análisis
        |
        v
Síntesis

Ejemplo para videojuegos:

Consulta sobre videojuegos
        |
        v
Kurara OS
        |
        +----> Agente de Videojuegos
        +----> Agente de Investigación
        |
        v
Síntesis

La selección de agentes deberá ser dinámica y depender de la naturaleza de la tarea.

La arquitectura deberá permitir añadir nuevos agentes sin modificar el núcleo principal.

22. Evolución futura

Posibles módulos futuros:

Kurara OS
   |
   +---- Memoria
   |
   +---- Router LLM
   |
   +---- Telegram
   |
   +---- Web
   |
   +---- Vídeo
   |
   +---- Código
   |
   +---- Desarrollo
   |
   +---- Videojuegos
   |
   +---- Finanzas
   |
   +---- Agentes especializados
   |
   +---- Orquestador
   |
   +---- Ollama / modelos locales
   |
   +---- Alertas automáticas
   |
   +---- Discord
23. Modelo local

Una futura capa de resiliencia contempla utilizar modelos locales mediante:

Ollama

Arquitectura prevista:

Gemini
   |
   | fallo
   v
OpenRouter
   |
   | fallo
   v
Modelo local / Ollama

Esto permitiría reducir la dependencia de servicios externos y proporcionar una última capa de disponibilidad.

24. Sistema de herramientas

La arquitectura futura contempla un sistema de herramientas que permita a Kurara OS decidir cuándo utilizar capacidades externas.

Posibles herramientas:

Web.
Vídeo.
Audio.
Código.
GitHub.
Telegram.
Airtable.
Finanzas personales.
Videojuegos.
Automatización.
Agentes especializados.

El objetivo es que las herramientas sean módulos independientes y reemplazables.

25. Alertas

Se contempla incorporar alertas automáticas mediante:

Telegram.
Discord.
Otros canales futuros.

Ejemplos:

Error de proveedor
Error de GitHub Actions
Finalización de proyecto
Resultado de una tarea
Cambio importante en memoria
Eventos programados
26. Filosofía final del proyecto

Kurara OS debe evolucionar como un sistema, no como un único script monolítico.

La arquitectura final buscada es:

                    KURARA OS
                       |
                +------+------+
                | ORQUESTADOR |
                +------+------+
                       |
       +---------------+---------------+
       |               |               |
       v               v               v
    Memoria        Herramientas     Agentes
       |               |               |
       v               v               v
   Airtable       Web / Vídeo      Especialistas
                       |               |
                       +-------+-------+
                               |
                               v
                         Modelo LLM
                               |
                               v
                           Respuesta
                               |
                               v
                     Persistencia / Alertas

Principios fundamentales:

Kurara OS es el núcleo central.
La memoria debe persistir.
Los proveedores deben ser intercambiables.
Los agentes deben ser especializados y reemplazables.
El orquestador debe decidir qué capacidades activar.
Telegram debe convertirse progresivamente en una interfaz de control.
Los módulos deben poder crecer independientemente.
La arquitectura debe mantenerse sencilla mientras sea suficiente.
Las nuevas capacidades no deben romper las existentes.
El objetivo final es disponer de un sistema personal de IA modular, persistente, económico y extensible.
