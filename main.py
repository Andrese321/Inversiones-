# main.py
# Punto de entrada del programa. Pterodactyl ejecuta este archivo.
# Paso 1: instala las librerías de requirements.txt.
# Paso 2: arranca la página web de Streamlit (app.py) en el puerto 25712.
# Más adelante aquí también arrancaremos el revisor de precios en segundo plano.

import os
import subprocess
import sys

PUERTO = 25712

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

# --- Paso 2: arrancar la página web ---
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
