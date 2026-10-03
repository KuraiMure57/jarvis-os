# CLAUDE.md — Manual de Contexto Permanente de Kurara OS

## 1. Identidad del proyecto

**Proyecto:** Kurara OS

**Objetivo:** construir un asistente personal de IA modular, de coste gratuito o muy bajo, capaz de interpretar peticiones, seleccionar inteligentemente el agente adecuado, utilizar memoria especializada y ejecutar tareas mediante herramientas externas.

Kurara OS evoluciona desde el concepto inicial de **Jarvis OS** hacia una arquitectura basada en:

- **Marks**: generaciones/versiones evolutivas del núcleo.
- **Mission Control**: capa central de orquestación y routing semántico.
- **Agentes especializados**: módulos expertos por dominio.
- **Memoria especializada**: conocimiento persistente asociado a cada dominio.
- **Herramientas externas**: APIs, GitHub Actions, Airtable, Telegram, Twitch, n8n, etc.
- **Telemetría**: seguimiento de ejecuciones y estado del sistema.

---

## 2. MARK 1 — El Núcleo Orquestador

El archivo que anteriormente se denominaba:

```text
jarvis.py
```
queda oficialmente definido como:

Kurara OS — MARK 1 (El Núcleo Orquestador)

El nombre físico del archivo puede continuar siendo jarvis.py durante esta etapa para evitar romper integraciones existentes.

MARK 1 representa la primera generación del núcleo de Kurara OS.

Su responsabilidad principal es:

recibir la petición del usuario;
preparar el contexto;
consultar memoria cuando sea necesario;
utilizar el LLM;
determinar la intención de la petición;
comunicarse con Mission Control;
seleccionar el agente correspondiente;
ejecutar o delegar las acciones necesarias;
devolver el resultado;
guardar información relevante para futuras ejecuciones.

MARK 1 debe mantenerse como un núcleo sencillo, modular y sustituible.

## 3. Arquitectura general

La arquitectura conceptual de Kurara OS es:

                           USUARIO
                              │
                              ▼
                  ┌─────────────────────────┐
                          KURARA OS         
                                            
                            MARK 1                  
                     El Núcleo Orquestador  
                  └────────────┬────────────┘
                               │
                               ▼
                  ┌─────────────────────────┐
                        MISSION CONTROL      
                                            
                      Selector semántico      
                          de intención            
                  └────────────┬────────────┘
                               │
             ┌─────────────────┼──────────────────┐
             │                 │                  │
             ▼                 ▼                  ▼
      ┌────────────┐     ┌────────────┐     ┌────────────┐
        🎮 GAMES          📈 FINANCE         🎬 VIDEO  
         Kurara              Kurara             Kurara     
      └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
            │                  │                  │
            │                  │                  │
            └──────────────────┼──────────────────┘
                               │
                               ▼
                     ┌──────────────────┐
                       ⚙️ SYSTEMS & IoT 
                            Kurara      
                     └────────┬─────────┘
                              │
                              ▼
                     HERRAMIENTAS / APIs
                              │
                              ▼
                         TELEMETRÍA
                              │
                              ▼
                       FUTURO PANEL
                      DE MISSION CONTROL
                      
## 4. Mission Control
### 4.1 Concepto

Mission Control es la capa de coordinación inteligente de Kurara OS.

Su función es recibir una petición general del usuario y determinar:

qué quiere conseguir el usuario;
qué dominio corresponde a la petición;
qué agente debe encargarse;
qué memoria necesita consultar;
qué herramientas necesita;
si la tarea puede resolverse con un único agente;
si debe dividirse en varias subtareas;
qué resultado debe devolver al usuario.

El usuario no necesita conocer la arquitectura interna.

La interacción debe ser natural.

Por ejemplo:

"¿Cómo consigo esta pieza en Warframe?"

Mission Control identifica:

Intención → videojuego
Dominio → Games
Agente → 🎮 Kurara (Games)
Memoria → Airtable Games

Otro ejemplo:

"¿Qué pasaría con mi inversión si el mercado cae un 20%?"

Mission Control identifica:

Intención → análisis financiero
Dominio → Finance
Agente → 📈 Kurara (Finance)

Otro:

"Convierte este clip de Twitch en un TikTok."

Mission Control identifica:

Intención → edición/automatización audiovisual
Dominio → Video
Agente → 🎬 Kurara (Video Editor)

Y:

"Instala este software en el servidor remoto."

Mission Control identifica:

Intención → operación de sistemas
Dominio → Systems & IoT
Agente → ⚙️ Kurara (Systems & IoT)

## 5. Selector semántico

El selector semántico es el componente encargado de interpretar la intención de una petición.

No debe depender únicamente de palabras clave.

Debe analizar, cuando exista información suficiente:

intención;
contexto;
entidades;
dominio;
objetivo;
herramientas necesarias;
historial relevante;
memoria especializada;
complejidad;
posibles dependencias entre agentes.

La decisión conceptual sigue este flujo:

            PETICIÓN
  
               │
               
               ▼
     
    INTERPRETACIÓN SEMÁNTICA
  
               │
               
               ▼
     
    IDENTIFICACIÓN DEL DOMINIO
            
               │
               
               ▼
     
      SELECCIÓN DEL AGENTE
  
               │
               
               ▼
       
    RECUPERACIÓN DE CONTEXTO
  
               │
               
               ▼
               
            EJECUCIÓN
            
               │
               
               ▼
     
            RESULTADO

El selector debe permitir que la arquitectura crezca en el futuro sin tener que reescribir el núcleo cada vez que aparezca un nuevo agente.

## 6. Los 4 agentes activos

Mission Control distribuye actualmente el trabajo entre cuatro agentes principales.

🎮 Kurara (Games)
Rol

Agente especializado en videojuegos.

Especialización

Principalmente:

mecánicas de videojuegos;
guías;
builds;
progresión;
equipamiento;
farming;
optimización;
estrategias;
sistemas de juego;
resolución de dudas;
análisis de contenido.

Un dominio prioritario es Warframe.

Memoria de aprendizaje

El agente Games tendrá una memoria especializada en Airtable.

Ruta exacta:
https://airtable.com{AIRTABLE_BASE_ID}/Table%201
La memoria puede almacenar:

conocimiento aprendido;
descubrimientos;
builds;
configuraciones;
decisiones;
resultados de pruebas;
preferencias;
información específica del usuario;
referencias y enlaces;
información útil para futuras consultas.

La memoria debe utilizarse como conocimiento persistente del agente y no como sustituto del conocimiento general del LLM.

## 7. 📈 Kurara (Finance)

Rol

Agente especializado en inversiones y análisis financiero.

Responsabilidades

Puede trabajar con:

inversiones;
tickers de bolsa;
empresas;
ETFs;
índices;
evolución de inversiones;
rentabilidad;
escenarios;
riesgo;
simulaciones;
comparaciones;
cálculos financieros;
análisis de carteras.

El agente debe diferenciar claramente entre:

DATOS
   ↓
CÁLCULOS
   ↓
ESCENARIOS
   ↓
INTERPRETACIÓN
Los escenarios financieros deben presentarse como escenarios y no como certezas.

El agente proporciona información y análisis para que el usuario pueda tomar sus propias decisiones.

## 8. 🎬 Kurara (Video Editor)

Rol

Agente especializado en automatización audiovisual.

Su objetivo principal es automatizar el flujo:

            Twitch
               ↓
              Clip
               ↓
      Descarga / procesamiento
               ↓
            Edición
               ↓
        Formato vertical
               ↓
            Subtítulos
               ↓  
    Título / Hook / Descripción
               ↓
            Hashtags
               ↓
            Revisión
               ↓
            TikTok

Responsabilidades

Puede coordinar:

Twitch;
clips;
VODs;
FFmpeg;
edición;
formato 9:16;
subtítulos;
speakers;
títulos;
hooks;
descripciones;
hashtags;
puntuación;
revisión mediante Telegram;
correcciones;
preparación para TikTok.

La automatización existente mediante GitHub Actions, Python, FFmpeg, Telegram y Twitch forma parte de la infraestructura que este agente podrá controlar progresivamente.

## 9. ⚙️ Kurara (Systems & IoT)
Rol

Agente especializado en sistemas, instalaciones, software e infraestructuras conectadas.

Especialización

Puede encargarse de:

instalación de software;
configuración de sistemas;
servidores;
automatizaciones;
infraestructura;
IoT;
dispositivos conectados;
diagnóstico;
monitorización;
mantenimiento;
operaciones remotas;
integración entre servicios;
entornos conectados.

Su objetivo es convertirse en el agente encargado de operaciones técnicas que requieran interactuar con entornos digitales o físicos externos.

Arquitectura conceptual:

             Kurara
               ↓
         Mission Control
               ↓
        ⚙️ Systems & IoT
               ↓
    ┌─────────────────────────┐
    │ Sistemas remotos        │
    │ Servidores              │
    │ Software                │
    │ IoT                     │
    │ Automatizaciones        │
    │ Instalaciones           │
    └─────────────────────────┘

## 10. Comunicación entre agentes

Una misión no tiene por qué ser atendida por un único agente.

Mission Control debe permitir la coordinación de varios agentes cuando una tarea lo requiera.

Ejemplo:

"Analiza este clip de Warframe y prepara un TikTok."

Puede dividirse en:

    Mission Control
          │
          ├──► 🎮 Kurara (Games)
          │       └── analiza el contenido de Warframe
          │
          └──► 🎬 Kurara (Video Editor)
                  └── procesa y prepara el clip

El objetivo es que el usuario vea una única entidad:

KURARA

mientras que internamente Mission Control coordina los agentes necesarios.

## 11. Memoria

La memoria de Kurara OS debe ser modular.

Memoria del sistema

Contiene información sobre:

arquitectura;
configuración;
agentes;
herramientas;
variables;
reglas;
capacidades;
infraestructura.
Memoria especializada

Cada agente puede disponer de memoria específica de su dominio.

Ejemplo:

    🎮 Games
       └── Airtable

La memoria especializada debe utilizarse únicamente cuando sea relevante para la misión.

## 12. Airtable

Airtable funciona como una de las capas de memoria externa del sistema.

Ruta exacta:

https://airtable.com{AIRTABLE_BASE_ID}/Table%201

Variables relacionadas:

AIRTABLE_PERSONAL_ACCESS_TOKEN
AIRTABLE_BASE_ID

La integración debe mantenerse mediante HTTP/API y evitar dependencias innecesarias.

Cuando sea posible, debe preferirse la biblioteca estándar de Python (urllib.request) frente a añadir dependencias adicionales.

## 13. Flujo de memoria

El flujo conceptual de memoria es:

                Petición
                   ↓
            Mission Control
                   ↓
        Identificación del agente
                   ↓
    Consulta de memoria especializada
                   ↓
            Contexto relevante
                   ↓
                  LLM
                   ↓
              Resultado
                   ↓
          Nueva información útil
                   ↓
                Memoria

La memoria debe priorizar:

decisiones;
datos técnicos;
resultados;
configuraciones;
enlaces;
conocimiento reutilizable.

Debe evitar almacenar ruido innecesario.

## 14. Modelo LLM

El router debe mantener como modelo configurado:

openrouter/free

El identificador debe mantenerse exactamente así.

La arquitectura debe permanecer desacoplada del proveedor concreto siempre que sea posible.

El LLM se utiliza principalmente para:

comprensión;
razonamiento;
clasificación;
routing semántico;
generación;
síntesis;
planificación.

Las acciones reales deben realizarse mediante herramientas o sistemas externos cuando corresponda.

## 15. Router LLM

La arquitectura mantiene un sistema de routing entre proveedores.

Conceptualmente:

    Usuario
       ↓
    MARK 1
       ↓
    Router
       ├──► Gemini
       │
       └──► OpenRouter
               └──► openrouter/free

El cambio de proveedor debe ser transparente para el resto del sistema.

Los proveedores son intercambiables.

No se debe construir la arquitectura de forma que una sola API sea imprescindible para todas las funciones.

## 16. Tecnologías

| Tecnología         | Función                                    |
| ------------------ | ------------------------------------------ |
| Python 3.11+       | Núcleo del sistema                         |
| `jarvis.py`        | Kurara OS — MARK 1                         |
| Gemini             | Proveedor LLM                              |
| OpenRouter         | Router / proveedor alternativo             |
| `openrouter/free`  | Modelo configurado                         |
| GitHub Actions     | Ejecución automatizada                     |
| Airtable           | Memoria externa                            |
| Telegram           | Interfaz y revisión                        |
| Twitch             | Fuente audiovisual                         |
| FFmpeg             | Procesamiento de vídeo                     |
| Whisper            | Transcripción                              |
| TikTok             | Destino del flujo de vídeo                 |
| n8n                | Automatización / futura integración visual |
| `N8N_WEBHOOK_URL`  | Telemetría y comunicación futura con n8n   |
| Mission Control    | Orquestación                               |
| Selector semántico | Distribución inteligente de tareas         |

## 17. Telemetría

Se incorpora la variable:

N8N_WEBHOOK_URL

Esta variable queda reservada para la futura infraestructura de telemetría y la integración con n8n.

El objetivo es permitir que Kurara OS pueda enviar eventos como:

MISSION_STARTED
MISSION_COMPLETED
MISSION_FAILED
AGENT_SELECTED
AGENT_ERROR
TOOL_EXECUTED
MEMORY_READ
MEMORY_WRITE

Arquitectura futura:

    Kurara OS
         │
         ▼
    Mission Control
         │
         ├── Agent
         ├── Memory
         └── Tool
                 │
                 ▼
           Telemetría
                 │
                 ▼
        N8N_WEBHOOK_URL
                 │
                 ▼
                n8n
                 │
                 ▼
       CABINA DE MANDOS VISUAL

La telemetría debe mantenerse separada de la lógica principal para que un fallo de n8n no rompa el funcionamiento del sistema.

## 18. Cabina de mandos visual

La futura cabina de mandos permitirá visualizar:

estado de Mission Control;
agente actualmente activo;
misiones;
tareas;
ejecuciones;
errores;
memoria;
telemetría;
herramientas;
estado de integraciones;
histórico.

La cabina no forma parte del núcleo mínimo de MARK 1.

Se considera una evolución posterior.

## 19. Separación entre razonamiento y ejecución

Kurara OS debe mantener una separación clara entre:

         RAZONAMIENTO
              ↓
           DECISIÓN
              ↓
    SELECCIÓN DE HERRAMIENTA
              ↓
          EJECUCIÓN
              ↓
          RESULTADO
              ↓
      MEMORIA / TELEMETRÍA

El LLM puede decidir qué debe hacerse.

Una herramienta externa debe realizar la acción cuando sea necesario.

Mission Control coordina.

El agente especializado aporta conocimiento de dominio.

## 20. Flujo completo de una misión

    1. Usuario
          ↓
    2. MARK 1
          ↓
    3. Mission Control
          ↓
    4. Selector semántico
          ↓
    5. Selección de agente
          ↓
    6. Recuperación de memoria
          ↓
    7. Planificación
          ↓
    8. Herramientas
          ↓
    9. Ejecución
          ↓
    10. Validación
          ↓
    11. Respuesta
          ↓
    12. Memoria / Telemetría

## 21. GitHub Actions

GitHub Actions continúa siendo el mecanismo principal de ejecución automatizada del proyecto mientras no exista una infraestructura persistente propia.

Workflow conceptual:

    Usuario
       ↓
    GitHub Actions
       ↓
    MARK 1
       ↓
    Mission Control
       ↓
    Agente
       ↓
    Herramientas
       ↓
    Resultado

El sistema debe seguir evitando depender de un servidor 24/7 cuando no sea necesario.

## 22. Variables y secretos

Las credenciales y datos sensibles deben mantenerse exclusivamente mediante:

GitHub Secrets

o:

Variables de entorno

Nunca deben escribirse directamente en:

código;
CLAUDE.md;
workflows públicos;
logs;
respuestas generadas.

Variables principales:

GEMINI_API_KEY
OPENROUTER_API_KEY
AIRTABLE_PERSONAL_ACCESS_TOKEN
AIRTABLE_BASE_ID
N8N_WEBHOOK_URL

N8N_WEBHOOK_URL puede ser una URL no secreta en algunos escenarios, pero se tratará como variable de entorno para mantener una configuración uniforme y facilitar futuras migraciones.

## 23. Principios de desarrollo

No romper capacidades existentes

Toda evolución debe conservar las funcionalidades que ya funcionan.

Antes de sustituir una implementación:

identificar qué hace actualmente;
conservar su comportamiento;
añadir la nueva capacidad;
comprobar compatibilidad;
eliminar código únicamente cuando sea seguro.
Modularidad

Cada componente debe poder sustituirse sin reconstruir todo el sistema.

Ejemplo:

    LLM
     ↓
    Router
     ↓
    Mission Control
     ↓
    Agent
     ↓
    Tool

Cada capa debe tener responsabilidades claras.

Bajo coste

Prioridad:

herramientas gratuitas;
infraestructura existente;
GitHub Actions;
APIs gratuitas;
modelos gratuitos;
servicios de bajo coste únicamente cuando aporten una capacidad real.

No añadir infraestructura por complejidad estética.

Simplicidad

La complejidad solo debe introducirse cuando permita una capacidad real.

No crear abstracciones innecesarias.

## 24. Estructura conceptual del proyecto

    jarvis-os/
    │
    ├── jarvis.py
    │
    ├── CLAUDE.md
    │
    ├── .env
    │
    └── .github/
        └── workflows/
            └── run_jarvis.yml

La estructura podrá evolucionar posteriormente hacia una separación más clara:

    kurara-os/
    │
    ├── core/
    │   └── mark1/
    │
    ├── mission_control/
    │
    ├── agents/
    │   ├── games/
    │   ├── finance/
    │   ├── video_editor/
    │   └── systems_iot/
    │
    ├── memory/
    │
    ├── tools/
    │
    ├── telemetry/
    │
    ├── CLAUDE.md
    │
    └── .github/
        └── workflows/

Esta separación es conceptual y no implica que todos los directorios deban crearse inmediatamente.

## 25. Roadmap
MARK 1 — Núcleo Orquestador
[x] Núcleo Python
[x] Entrada de consultas
[x] Integración LLM
[x] Router
[x] Gemini
[x] OpenRouter
[x] openrouter/free
[x] Ejecución mediante GitHub Actions
[x] Variables de entorno

Mission Control
[ ] Selector semántico
[ ] Registro de agentes
[ ] Routing por dominio
[ ] Contexto por agente
[ ] Recuperación de memoria
[ ] Delegación de tareas
[ ] Coordinación multiagente

Agentes
[ ] 🎮 Kurara (Games)
[ ] 📈 Kurara (Finance)
[ ] 🎬 Kurara (Video Editor)
[ ] ⚙️ Kurara (Systems & IoT)

Integraciones
[ ] Airtable
[ ] Telegram
[ ] Twitch
[ ] GitHub Actions
[ ] FFmpeg
[ ] Whisper
[ ] n8n
[ ] N8N_WEBHOOK_URL

Cabina de mandos
[ ] Mission Control visual
[ ] Telemetría
[ ] Estado de agentes
[ ] Estado de misiones
[ ] Historial
[ ] Monitorización
[ ] Visualización de memoria
[ ] Panel de herramientas

## 26. Evolución mediante MARKs

Kurara OS utiliza el concepto de MARK para identificar generaciones importantes de la arquitectura.

    MARK 1
    └── El Núcleo Orquestador

    MARK 2
    └── Evolución futura de Mission Control
    
    MARK 3
    └── Evolución futura multiagente

    ...

Cada MARK debe representar una evolución arquitectónica significativa y no simplemente un cambio menor de código.

El objetivo es poder identificar claramente qué capacidades pertenecen a cada generación.

## 27. Principio final

Kurara OS no debe convertirse simplemente en un chatbot con muchas funciones.

El objetivo es construir un sistema donde:

                 KURARA OS
                     │
                     ▼
              MISSION CONTROL
                     │
          ┌──────────┼──────────┐
          │          │          │
          ▼          ▼          ▼
        GAMES     FINANCE     VIDEO
          │          │          │
          └──────────┼──────────┘
                     │
                     ▼
               SYSTEMS & IoT
                     │
                     ▼
                  TOOLS
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
       MEMORY               TELEMETRY
          │                     │
          └──────────┬──────────┘
                     ▼
              FUTURA CABINA
               DE MANDOS

El usuario debe interactuar con Kurara, mientras que el sistema decide internamente qué agente, memoria y herramientas son necesarias.

MARK 1 es el primer núcleo de esta arquitectura.

Mission Control es el cerebro de coordinación.

Los cuatro agentes especializados son las capacidades de dominio.

Airtable proporciona memoria externa especializada.

N8N_WEBHOOK_URL prepara la futura capa de telemetría y control visual.

La arquitectura debe evolucionar progresivamente sin sacrificar las capacidades que ya funcionan.
