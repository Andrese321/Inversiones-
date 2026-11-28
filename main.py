# main.py
# Punto de entrada del programa. Pterodactyl ejecuta este archivo.
# Paso 1: instala las librerías de requirements.txt.
# Paso 2: arranca los avisos de Discord en segundo plano (avisos.py).
# Paso 3: arranca el bot de Discord en segundo plano (bot.py).
# Paso 4: arranca la página web de Streamlit (app.py) en el puerto 25712.

import os
import subprocess
import sys
import threading

PUERTO = 25712

# Que cada print() salga en la consola al momento (y no "guardado" para después).
sys.stdout.reconfigure(line_buffering=True)

# --- Paso 1: instalar librerías ---
# pip descarga los archivos primero a una carpeta temporal (/tmp).
# En Pterodactyl /tmp es muy pequeña (unos 100 MB) y se llena con Streamlit.
# Por eso creamos nuestra propia carpeta temporal "tmp" junto a este archivo,
# que está en el disco grande del servidor.
carpeta_temporal = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tmp")
os.makedirs(carpeta_temporal, exist_ok=True)

entorno = os.environ.copy()
entorno["TMPDIR"] = carpeta_temporal  # TMPDIR = "usa esta carpeta como temporal"

print("Instalando librerías (la primera vez tarda un poco)...")
subprocess.run(
    [sys.executable, "-m", "pip", "install", "--no-cache-dir", "-r", "requirements.txt"],
    env=entorno,
)

# --- Paso 2: avisos de Discord en segundo plano ---
# Se importa aquí (y no arriba) porque necesita las librerías que se instalan en el paso 1.
import avisos

# Un "hilo" (thread) es como un segundo trabajador: corre avisos.revisar_para_siempre()
# al mismo tiempo que la página web. daemon=True = si el programa se apaga, él también.
hilo_avisos = threading.Thread(target=avisos.revisar_para_siempre, daemon=True)
hilo_avisos.start()

# --- Paso 3: bot de Discord en segundo plano ---
# Otro "trabajador" más. Si falta bot_token.txt, el bot no arranca, pero lo demás sí.
# Si algo falla al cargar el bot, la página y los avisos siguen funcionando igual.
try:
    import bot

    hilo_bot = threading.Thread(target=bot.iniciar_bot, daemon=True)
    hilo_bot.start()
except Exception as error:
    print(f"No pude iniciar el bot de Discord: {error}")

# --- Paso 4: arrancar la página web ---
print(f"Iniciando la página web en el puerto {PUERTO}...")

# Esto equivale a escribir en la terminal:
#   python -m streamlit run app.py --server.address 0.0.0.0 --server.port 25712
# sys.executable es el Python que está corriendo este archivo, así usamos el mismo.
subprocess.run([
    sys.executable, "-m", "streamlit", "run", "app.py",
    "--server.address", "0.0.0.0",   # 0.0.0.0 = aceptar conexiones desde fuera del servidor
    "--server.port", str(PUERTO),
    "--server.headless", "true",     # no intentar abrir un navegador en el servidor
])
