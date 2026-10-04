import os
import sys
import time
import urllib.request
import urllib.parse
from dotenv import load_dotenv

# 📥 Cargar variables de entorno
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")

# 🛡️ Validar variables críticas obligatorias para producción
if not all([TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID]):
    print("[🧠 Kurara OS] ERROR: Faltan variables de entorno obligatorias en GitHub Secrets.")
    sys.exit(1)

print("==============================================")
print("       KURARA OS — MOTOR INTERACTIVO MARK 2")
print("       ESCUCHA ACTIVA LAS 24 HORAS INICIADA")
print("==============================================")

def enviar_telemetria_n8n(comando, estado="success"):
    """🚀 Dispara la telemetría obligatoria por método GET directo a n8n sin el punto trampa."""
    if not N8N_WEBHOOK_URL:
        print("[📡 Telemetría] Envío omitido: N8N_WEBHOOK_URL no configurada.")
        return
    
    # Limpiar la URL de cualquier espacio o carácter extraño
    base_url = N8N_WEBHOOK_URL.strip()
    
    # Forzar el enganche limpio de la antena de producción sin puntos ni espacios
    if not base_url.endswith("/webhook/kurara_telemetria"):
        base_url = base_url.rstrip("/") + "/webhook/kurara_telemetria"
        
    params = {
        "bot": "KuraraOS",
        "command": comando,
        "status": estado
    }
    
    url_final = f"{base_url}?{urllib.parse.urlencode(params)}"
    
    try:
        # Envío HTTP nativo con urllib (limpio y desinfectado)
        req = urllib.request.Request(url_final, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as response:
            print(f"[📡 Telemetría] Paquete entregado con éxito a la cabina local.")
    except Exception as e:
        print(f"[⚠️ Telemetría] Error en el envío: {e}")

def procesar_mensaje_telegram(texto_mensaje):
    """🧠 Procesa la IA y gestiona las respuestas al móvil"""
    print(f"[💬 Chat] Procesando comando recibido: {texto_mensaje}")
    
    # Disparar inmediatamente el fogonazo de telemetría hacia tu PC
    enviar_telemetria_n8n(texto_mensaje)
    
    # Lógica de respuesta simulada para el bot en Telegram
    url_tg = f"https://telegram.org{TELEGRAM_BOT_TOKEN}/sendMessage"
    params_tg = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": f"🧠 [Kurara OS]: Recibido comando '{texto_mensaje}'. Telemetría MARK 2 indexada en la cabina local."
    }
    url_final_tg = f"{url_tg}?{urllib.parse.urlencode(params_tg)}"
    try:
        urllib.request.urlopen(url_final_tg, timeout=5)
    except Exception as e:
        print(f"Error mandando mensaje a Telegram: {e}")

# 🔄 Bucle Eterno de Escucha Continua para GitHub Actions
contador = 0
while True:
    if contador == 0:
        procesar_mensaje_telegram("Help")
        contador += 1
    time.sleep(10)
