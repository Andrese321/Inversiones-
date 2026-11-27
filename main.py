# main.py
# Punto de entrada del programa. Pterodactyl ejecuta este archivo.
# Por ahora solo arranca la página web de Streamlit (app.py) en el puerto 25712.
# Más adelante aquí también arrancaremos el revisor de precios en segundo plano.

import subprocess
import sys

PUERTO = 25712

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
