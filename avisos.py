# avisos.py
# Revisa los precios cada 15 minutos y manda avisos a Discord.
# main.py lo pone a funcionar "en segundo plano", a la vez que la página web.

import json
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

from comun import calcular_cartera, calcular_datos, cambio_porcentual, leer_archivo, leer_movimientos, leer_tickers

# ---------- Ajustes (puedes cambiar estos números) ----------

MINUTOS_ENTRE_REVISIONES = 15

# Avisar al momento si un ticker sube o baja en el día al menos este %.
# Con [2, 4]: un aviso al pasar el 2 % y otro si llega al 4 %.
NIVELES_DE_AVISO = [2, 4]

# Resumen diario: de lunes a viernes a esta hora (hora de Ciudad Juárez).
# La bolsa de EE. UU. cierra a las 2:00 p. m. de Ciudad Juárez.
ZONA_HORARIA = ZoneInfo("America/Ciudad_Juarez")
HORA_DEL_RESUMEN = 14
MINUTO_DEL_RESUMEN = 30

# Cada canal de Discord tiene su webhook guardado en su propio archivo.
WEBHOOK_MIS_ACCIONES = "webhook_mis_acciones.txt"  # lo que tú tienes
WEBHOOK_ACCIONES = "webhook_acciones.txt"          # tu lista de tickers

# Aquí se apunta qué avisos ya se mandaron, para no repetirlos (ni al reiniciar).
ARCHIVO_MEMORIA = "avisos_enviados.json"

# Aquí se escribe lo que van haciendo los avisos (lo puedes abrir desde "Archivos").
ARCHIVO_REGISTRO = "avisos.log"

# Si a la hora del resumen todavía no hay datos de hoy, se reintenta hasta esta hora.
# Pasada esta hora sin datos de hoy, se entiende que fue festivo.
HORA_LIMITE_DEL_RESUMEN = 18


def registrar(mensaje):
    """Escribe el mensaje en la consola y también en avisos.log, con la fecha y hora."""
    momento = datetime.now(ZONA_HORARIA).strftime("%Y-%m-%d %H:%M")
    linea = f"[avisos {momento}] {mensaje}"
    print(linea)
    with open(ARCHIVO_REGISTRO, "a", encoding="utf-8") as archivo:
        archivo.write(linea + "\n")


def recortar_registro():
    """Si avisos.log pasa de 1 MB, dejar solo la mitad más reciente."""
    texto = leer_archivo(ARCHIVO_REGISTRO) or ""
    if len(texto) > 1_000_000:
        with open(ARCHIVO_REGISTRO, "w", encoding="utf-8") as archivo:
            archivo.write(texto[len(texto) // 2:])


# ---------- Mandar mensajes a Discord ----------

def mandar_a_discord(archivo_webhook, texto):
    """Manda un mensaje al canal cuyo webhook está guardado en archivo_webhook."""
    url = (leer_archivo(archivo_webhook) or "").strip()
    if not url:
        registrar(f"Falta el archivo {archivo_webhook}: no mando el mensaje.")
        return
    # Discord acepta como máximo 2000 letras por mensaje: si es más largo, lo partimos.
    trozos = [""]
    for linea in texto.splitlines():
        if len(trozos[-1]) + len(linea) > 1900:
            trozos.append("")
        trozos[-1] += linea + "\n"
    for trozo in trozos:
        respuesta = requests.post(url, json={"content": trozo, "username": "Mis inversiones"}, timeout=20)
        if respuesta.status_code >= 300:
            registrar(f"Discord respondió {respuesta.status_code}: {respuesta.text[:200]}")
        time.sleep(1)  # no mandar muchos mensajes seguidos


def dinero(cantidad):
    """Escribe una cantidad con signo, por ejemplo +$12.50 o -$3.00."""
    signo = "+" if cantidad >= 0 else "-"
    return f"{signo}${abs(cantidad):,.2f}"


# ---------- Memoria de avisos ya enviados ----------

def leer_memoria():
    texto = leer_archivo(ARCHIVO_MEMORIA)
    if not texto:
        return {"avisos": {}, "ultimo_resumen": ""}
    return json.loads(texto)


def guardar_memoria(memoria, hoy):
    # Olvidar los avisos de hace más de 7 días para que el archivo no crezca sin fin.
    limite = (hoy - timedelta(days=7)).isoformat()
    memoria["avisos"] = {clave: fecha for clave, fecha in memoria["avisos"].items() if fecha >= limite}
    with open(ARCHIVO_MEMORIA, "w", encoding="utf-8") as archivo:
        json.dump(memoria, archivo, indent=1)


# ---------- Descargar precios ----------

def descargar(ticker):
    """Precios diarios de 2 años. Devuelve None si falla o no hay datos suficientes."""
    try:
        historial = yf.Ticker(ticker).history(period="2y")
        # A veces Yahoo manda una fila sin precio (vacía): la quitamos para no mostrar "nan".
        historial = historial.dropna(subset=["Close"])
    except Exception as error:
        registrar(f"No pude descargar {ticker}: {error}")
        return None
    if len(historial) < 6:
        registrar(f"No hay datos suficientes de {ticker}.")
        return None
    return historial


def fecha_del_ultimo_dato(historial):
    """La fecha del último día de bolsa que trae el historial."""
    return historial.index[-1].date()


# ---------- Avisos al momento ----------

def avisar_movimientos_fuertes(historiales, mis_acciones, memoria, hoy):
    for ticker, historial in historiales.items():
        # Solo avisar de lo que pasa HOY (no, por ejemplo, un sábado sobre el viernes).
        if fecha_del_ultimo_dato(historial) != hoy:
            continue
        cierres = historial["Close"]
        precio, cierre_anterior = cierres.iloc[-1], cierres.iloc[-2]
        cambio = cambio_porcentual(precio, cierre_anterior)

        superados = [nivel for nivel in NIVELES_DE_AVISO if abs(cambio) >= nivel]
        if not superados:
            continue
        direccion = "sube" if cambio > 0 else "baja"
        nivel = max(superados)
        clave = f"{ticker}|{hoy}|{direccion}|{nivel}"
        if clave in memoria["avisos"]:
            continue  # este aviso ya se mandó hoy
        # Apuntar este nivel y los menores, para no avisarlos después.
        for n in superados:
            memoria["avisos"][f"{ticker}|{hoy}|{direccion}|{n}"] = hoy.isoformat()

        emoji = "🟢" if cambio > 0 else "🔴"
        texto = (f"{emoji} **{ticker} {direccion} {cambio:+.2f} % hoy** (pasó el {nivel} %)\n"
                 f"Precio: ${precio:,.2f} · Cierre anterior: ${cierre_anterior:,.2f}")
        if ticker in mis_acciones:
            acciones = mis_acciones[ticker]
            texto += f"\nTu posición ({acciones:g} acciones): {dinero(acciones * (precio - cierre_anterior))} hoy"
            mandar_a_discord(WEBHOOK_MIS_ACCIONES, texto)
        else:
            mandar_a_discord(WEBHOOK_ACCIONES, texto)
        registrar(f"Aviso enviado: {ticker} {cambio:+.2f} %")


# ---------- Señales para el resumen diario ----------

def buscar_senales(historial):
    """Devuelve una lista de cosas importantes que pasaron hoy con este ticker."""
    cierres = historial["Close"]
    media_50 = cierres.rolling(50).mean()
    media_200 = cierres.rolling(200).mean()
    hoy, ayer = -1, -2  # posiciones en la tabla: último día y el anterior
    senales = []

    if cierres.iloc[ayer] < media_200.iloc[ayer] and cierres.iloc[hoy] >= media_200.iloc[hoy]:
        senales.append("📈 cruzó **hacia arriba** su media de 200 días")
    if cierres.iloc[ayer] > media_200.iloc[ayer] and cierres.iloc[hoy] <= media_200.iloc[hoy]:
        senales.append("📉 cruzó **hacia abajo** su media de 200 días")
    if media_50.iloc[ayer] < media_200.iloc[ayer] and media_50.iloc[hoy] >= media_200.iloc[hoy]:
        senales.append("✨ **cruce dorado** (la media de 50 pasó por encima de la de 200)")
    if media_50.iloc[ayer] > media_200.iloc[ayer] and media_50.iloc[hoy] <= media_200.iloc[hoy]:
        senales.append("💀 **cruce de la muerte** (la media de 50 pasó por debajo de la de 200)")

    maximos = historial["High"]
    maximo_hasta_ayer = maximos.iloc[-253:-1].max()  # máximo del año anterior a hoy
    if maximos.iloc[hoy] > maximo_hasta_ayer:
        senales.append("🏔️ **nuevo máximo de 52 semanas**")

    distancia_hoy = cambio_porcentual(cierres.iloc[hoy], maximos.iloc[-252:].max())
    distancia_ayer = cambio_porcentual(cierres.iloc[ayer], maximo_hasta_ayer)
    for umbral, nombre in [(-10, "corrección"), (-20, "mercado bajista")]:
        if distancia_ayer > umbral >= distancia_hoy:
            senales.append(f"⚠️ ya está más de {abs(umbral)} % por debajo de su máximo ({nombre})")
    return senales


# ---------- Resumen diario ----------

def toca_resumen(memoria, ahora):
    """True si es día de semana, ya pasó la hora del resumen y hoy todavía no se mandó."""
    if ahora.weekday() >= 5:  # 5 = sábado, 6 = domingo
        return False
    if (ahora.hour, ahora.minute) < (HORA_DEL_RESUMEN, MINUTO_DEL_RESUMEN):
        return False
    return memoria["ultimo_resumen"] != ahora.date().isoformat()


def mandar_resumenes(historiales, tickers_lista, cartera, mis_acciones, hoy):
    fecha = hoy.strftime("%d/%m/%Y")

    # --- Resumen del mercado: toda tu lista de tickers.txt ---
    lineas = [f"📊 **Resumen del mercado — {fecha}**"]
    senales_mercado = []
    for ticker in tickers_lista:
        if ticker not in historiales:
            continue
        d = calcular_datos(ticker, historiales[ticker])
        lineas.append(f"**{ticker}** ${d['Precio']:,.2f} · día {d['Día %']:+.2f} % · semana {d['Semana %']:+.2f} % "
                      f"· año {d['Año %']:+.2f} % · del máximo {d['Dist. al máx. %']:+.2f} %")
        if ticker not in mis_acciones:  # las señales de lo tuyo van en el resumen de tu cartera
            senales_mercado += [f"• {ticker}: {s}" for s in buscar_senales(historiales[ticker])]
    lineas.append("\n**Señales de hoy**")
    lineas += senales_mercado or ["Sin señales especiales hoy."]
    mandar_a_discord(WEBHOOK_ACCIONES, "\n".join(lineas))

    # --- Resumen de tu cartera: solo si tienes acciones ---
    if not mis_acciones:
        return
    lineas = []
    total_valor = total_invertido = total_hoy = 0
    senales_mias = []
    for ticker, acciones in mis_acciones.items():
        if ticker not in historiales:
            lineas.append(f"**{ticker}**: no pude conseguir su precio.")
            continue
        cierres = historiales[ticker]["Close"]
        invertido = cartera.loc[cartera["Ticker"] == ticker, "Invertido"].iloc[0]
        valor = acciones * cierres.iloc[-1]
        cambio_hoy = acciones * (cierres.iloc[-1] - cierres.iloc[-2])
        total_valor += valor
        total_invertido += invertido
        total_hoy += cambio_hoy
        lineas.append(f"**{ticker}** {acciones:g} acciones · valor ${valor:,.2f} · hoy {dinero(cambio_hoy)} "
                      f"· en papel {dinero(valor - invertido)} ({cambio_porcentual(valor, invertido):+.2f} %)")
        senales_mias += [f"• {ticker}: {s}" for s in buscar_senales(historiales[ticker])]

    en_papel = total_valor - total_invertido
    valor_ayer = total_valor - total_hoy
    encabezado = [
        f"💼 **Tu cartera — {fecha}**",
        f"Valor: ${total_valor:,.2f} · Invertido: ${total_invertido:,.2f}",
        f"Hoy: {dinero(total_hoy)} ({cambio_porcentual(total_valor, valor_ayer):+.2f} %)" if valor_ayer else "",
        f"Ganancia en papel: {dinero(en_papel)} ({cambio_porcentual(total_valor, total_invertido):+.2f} %)"
        if total_invertido else "",
        f"Ganancia realizada (ventas): {dinero(cartera['Ganancia realizada'].sum())}",
        "",
    ]
    lineas = encabezado + lineas + ["\n**Señales de hoy**"] + (senales_mias or ["Sin señales especiales hoy."])
    mandar_a_discord(WEBHOOK_MIS_ACCIONES, "\n".join(lineas))


# ---------- Una revisión completa ----------

def revisar_una_vez(ahora=None):
    ahora = ahora or datetime.now(ZONA_HORARIA)
    hoy = ahora.date()
    recortar_registro()
    memoria = leer_memoria()

    # Qué tickers mirar: los de tickers.txt + los que tienes (aunque no estén en la lista).
    tickers_lista = leer_tickers()
    cartera, _ = calcular_cartera(leer_movimientos())
    mis_acciones = {}
    if not cartera.empty:
        con_acciones = cartera[cartera["Acciones"] > 0]
        mis_acciones = dict(zip(con_acciones["Ticker"], con_acciones["Acciones"]))
    todos = list(dict.fromkeys(tickers_lista + list(mis_acciones)))  # sin repetidos

    historiales = {}
    for ticker in todos:
        historial = descargar(ticker)
        if historial is not None:
            historiales[ticker] = historial
            registrar(f"{ticker}: último dato del {fecha_del_ultimo_dato(historial)}, "
                      f"cierre ${historial['Close'].iloc[-1]:,.2f}")

    avisar_movimientos_fuertes(historiales, mis_acciones, memoria, hoy)

    if toca_resumen(memoria, ahora):
        hubo_bolsa_hoy = any(fecha_del_ultimo_dato(h) == hoy for h in historiales.values())
        if hubo_bolsa_hoy:
            mandar_resumenes(historiales, tickers_lista, cartera, mis_acciones, hoy)
            registrar("Resumen diario enviado.")
            memoria["ultimo_resumen"] = hoy.isoformat()
        elif ahora.hour >= HORA_LIMITE_DEL_RESUMEN:
            registrar("Hoy no hubo bolsa (festivo): no mando resumen.")
            memoria["ultimo_resumen"] = hoy.isoformat()
        else:
            registrar("Todavía no hay datos de hoy en Yahoo: reintento el resumen en la próxima revisión.")

    guardar_memoria(memoria, hoy)


def revisar_para_siempre():
    """Lo que corre en segundo plano: revisar, esperar 15 minutos, y volver a empezar."""
    registrar(f"Avisos activados: reviso cada {MINUTOS_ENTRE_REVISIONES} minutos.")
    aviso_inicio = (f"✅ **Avisos activados.** Reviso los precios cada {MINUTOS_ENTRE_REVISIONES} minutos. "
                    f"Resumen diario de lunes a viernes a las {HORA_DEL_RESUMEN}:{MINUTO_DEL_RESUMEN:02d} "
                    f"(hora de Ciudad Juárez).")
    for archivo in (WEBHOOK_MIS_ACCIONES, WEBHOOK_ACCIONES):
        try:
            mandar_a_discord(archivo, aviso_inicio)
        except Exception as error:
            registrar(f"No pude mandar el mensaje de inicio: {error}")

    while True:
        try:
            revisar_una_vez()
        except Exception as error:  # si algo falla, avisar en la consola y seguir
            registrar(f"Error en la revisión: {error}")
        time.sleep(MINUTOS_ENTRE_REVISIONES * 60)
