# avisos.py
# Revisa los precios cada 15 minutos y manda avisos a Discord.
# main.py lo pone a funcionar "en segundo plano", a la vez que la página web.

import json
import math
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

from comun import (calcular_cartera, calcular_datos, cambio_porcentual, con_moneda, convertir_historial,
                   dinero, leer_archivo, leer_moneda, leer_movimientos, leer_tickers, monto, n_acciones,
                   tipo_de_cambio_hoy)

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

def partir_en_trozos(texto, maximo=1900):
    """Discord acepta como máximo 2000 letras por mensaje: si es más largo, lo partimos por líneas."""
    trozos = [""]
    for linea in texto.splitlines():
        if len(trozos[-1]) + len(linea) > maximo:
            trozos.append("")
        trozos[-1] += linea + "\n"
    return [trozo for trozo in trozos if trozo.strip()]


def mandar_a_discord(archivo_webhook, texto):
    """Manda un mensaje al canal cuyo webhook está guardado en archivo_webhook."""
    url = (leer_archivo(archivo_webhook) or "").strip()
    if not url:
        registrar(f"Falta el archivo {archivo_webhook}: no mando el mensaje.")
        return
    for trozo in partir_en_trozos(texto):
        respuesta = requests.post(url, json={"content": trozo, "username": "Mis inversiones"}, timeout=20)
        if respuesta.status_code >= 300:
            registrar(f"Discord respondió {respuesta.status_code}: {respuesta.text[:200]}")
        time.sleep(1)  # no mandar muchos mensajes seguidos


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


# ---------- Ayudas para escribir mensajes claros ----------

DIAS_DE_LA_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def fecha_bonita(fecha):
    """Por ejemplo: viernes 27/11/2026"""
    return f"{DIAS_DE_LA_SEMANA[fecha.weekday()]} {fecha.strftime('%d/%m/%Y')}"


def color(valor):
    """🟢 si es positivo, 🔴 si es negativo, ⚪ si es cero."""
    if valor > 0:
        return "🟢"
    if valor < 0:
        return "🔴"
    return "⚪"


def frase_maximo(datos, moneda):
    """Explica qué tan lejos está el precio de su máximo del último año."""
    distancia = datos["Dist. al máx. %"]
    maximo = datos["Máx. 52 sem."]
    if distancia > -1:
        return f"Está prácticamente en su precio más alto del año ({con_moneda(maximo, moneda)})"
    return f"Está {abs(distancia):.2f} % por debajo de su precio más alto del año ({con_moneda(maximo, moneda)})"


def frase_tendencia(historial, moneda):
    """Explica cómo se ha movido el precio en los últimos meses, comparándolo con su media de 200 días.
    Ojo: describe el pasado, no predice el futuro."""
    cierres = historial["Close"]
    media_200 = cierres.rolling(200).mean().iloc[-1]
    if math.isnan(media_200):  # no hay 200 días de datos
        return None
    distancia = cambio_porcentual(cierres.iloc[-1], media_200)
    if abs(distancia) < 1:  # a menos de 1 % de la media: no hay una dirección clara
        return (f"Está muy cerca de su media de 200 días ({con_moneda(media_200, moneda)}): "
                "en los últimos meses no ha tenido una dirección clara")
    if distancia > 0:
        return (f"Está {distancia:.1f} % por encima de su media de 200 días ({con_moneda(media_200, moneda)}): "
                "en los últimos meses ha venido subiendo")
    return (f"Está {abs(distancia):.1f} % por debajo de su media de 200 días ({con_moneda(media_200, moneda)}): "
            "en los últimos meses ha venido bajando")


def nota_moneda(moneda):
    """Una línea que explica en qué moneda están los números."""
    if moneda == "USD":
        return "Precios en dólares (USD)."
    try:
        return (f"Precios en pesos (MXN), convertidos con el tipo de cambio de cada día. "
                f"Hoy 1 USD = ${tipo_de_cambio_hoy():,.2f} MXN.")
    except Exception:
        return "Precios en pesos (MXN), convertidos con el tipo de cambio de cada día."


def convertir_todos(historiales, moneda):
    """Convierte todos los historiales a la moneda elegida. Si no se puede conseguir el tipo
    de cambio, se queda en dólares (y lo avisa). Devuelve (historiales, moneda usada)."""
    if moneda == "USD":
        return historiales, "USD"
    try:
        return {t: convertir_historial(h, moneda) for t, h in historiales.items()}, moneda
    except Exception as error:
        registrar(f"No pude conseguir el tipo de cambio ({error}): esta vez muestro en dólares.")
        return historiales, "USD"


# ---------- Avisos al momento ----------

def avisar_movimientos_fuertes(historiales, mis_acciones, memoria, hoy, moneda):
    """Manda los avisos de ±2 % / ±4 % que toquen. Devuelve cuántos mandó."""
    enviados = 0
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

        diferencia = precio - cierre_anterior
        datos = calcular_datos(ticker, historial)
        if nivel >= NIVELES_DE_AVISO[-1]:
            explicacion = ("Es un movimiento **muy fuerte** para un solo día. Suele pasar por noticias: "
                           "resultados de la empresa, datos de la economía o anuncios importantes.")
        else:
            explicacion = "Es un movimiento más grande de lo normal para un solo día."

        lineas = [
            f"{color(cambio)} **{ticker} {direccion} {cambio:+.2f} % hoy**",
            f"{ticker} {'ha subido' if cambio > 0 else 'ha bajado'} más de un {nivel} % desde el cierre anterior. "
            f"{explicacion}",
            f"• Precio ahora: **{con_moneda(precio, moneda)}**",
            f"• Cierre anterior: {con_moneda(cierre_anterior, moneda)} ({dinero(diferencia, moneda)} por acción)",
            f"• {frase_maximo(datos, moneda)}",
        ]
        if ticker in mis_acciones:
            acciones = mis_acciones[ticker]
            lineas.append(f"• **Tu posición:** tienes {n_acciones(acciones)}. Hoy "
                          f"{'ganan' if diferencia >= 0 else 'pierden'} {monto(acciones * diferencia, moneda)} "
                          f"y ahora valen {con_moneda(acciones * precio, moneda)}")
        lineas.append(f"-# Aviso una vez al pasar el {NIVELES_DE_AVISO[0]} % y otra si llega al "
                      f"{NIVELES_DE_AVISO[-1]} %. Los precios pueden tener unos minutos de retraso."
                      + (" En pesos, el % incluye lo que se movió el tipo de cambio." if moneda == "MXN" else ""))

        canal = WEBHOOK_MIS_ACCIONES if ticker in mis_acciones else WEBHOOK_ACCIONES
        mandar_a_discord(canal, "\n".join(lineas))
        registrar(f"Aviso enviado: {ticker} {cambio:+.2f} %")
        enviados += 1
    return enviados


# ---------- Señales para el resumen diario ----------

def buscar_senales(historial):
    """Devuelve una lista de cosas importantes que pasaron hoy con este ticker, ya explicadas."""
    cierres = historial["Close"]
    media_50 = cierres.rolling(50).mean()
    media_200 = cierres.rolling(200).mean()
    hoy, ayer = -1, -2  # posiciones en la tabla: último día y el anterior
    senales = []

    if cierres.iloc[ayer] < media_200.iloc[ayer] and cierres.iloc[hoy] >= media_200.iloc[hoy]:
        senales.append("📈 **cruzó hacia arriba su media de 200 días.** El precio pasó por encima de su "
                       "promedio del último año: se suele ver como señal de que la tendencia de largo plazo mejora.")
    if cierres.iloc[ayer] > media_200.iloc[ayer] and cierres.iloc[hoy] <= media_200.iloc[hoy]:
        senales.append("📉 **cruzó hacia abajo su media de 200 días.** El precio quedó por debajo de su "
                       "promedio del último año: se suele ver como señal de que la tendencia de largo plazo se debilita.")
    if media_50.iloc[ayer] < media_200.iloc[ayer] and media_50.iloc[hoy] >= media_200.iloc[hoy]:
        senales.append("✨ **cruce dorado.** Su media de 50 días pasó por encima de la de 200: la tendencia "
                       "de los últimos meses ya es mejor que la del último año. Mucha gente lo ve como señal positiva.")
    if media_50.iloc[ayer] > media_200.iloc[ayer] and media_50.iloc[hoy] <= media_200.iloc[hoy]:
        senales.append("💀 **cruce de la muerte.** Su media de 50 días pasó por debajo de la de 200: la tendencia "
                       "de los últimos meses es peor que la del último año. Mucha gente lo ve como señal negativa.")

    maximos = historial["High"]
    maximo_hasta_ayer = maximos.iloc[-253:-1].max()  # máximo del año anterior a hoy
    if maximos.iloc[hoy] > maximo_hasta_ayer:
        senales.append("🏔️ **nuevo máximo de 52 semanas.** Hoy llegó a su precio más alto del último año.")

    distancia_hoy = cambio_porcentual(cierres.iloc[hoy], maximos.iloc[-252:].max())
    distancia_ayer = cambio_porcentual(cierres.iloc[ayer], maximo_hasta_ayer)
    for umbral, nombre in [(-10, "corrección"), (-20, "mercado bajista")]:
        if distancia_ayer > umbral >= distancia_hoy:
            senales.append(f"⚠️ **entró en {nombre}.** Ya está más de {abs(umbral)} % por debajo de su "
                           f"precio más alto del año.")
    return senales


def bloque_de_senales(senales, titulo="Señales de hoy"):
    """Las líneas de 'Señales de hoy' para el final de un resumen."""
    lineas = ["", f"**{titulo}**"]
    lineas += senales or ["Sin señales especiales hoy."]
    lineas.append("-# Las señales ayudan a entender qué pasó; no predicen lo que va a pasar.")
    return lineas


# ---------- Resumen diario ----------

def toca_resumen(memoria, ahora):
    """True si es día de semana, ya pasó la hora del resumen y hoy todavía no se mandó."""
    if ahora.weekday() >= 5:  # 5 = sábado, 6 = domingo
        return False
    if (ahora.hour, ahora.minute) < (HORA_DEL_RESUMEN, MINUTO_DEL_RESUMEN):
        return False
    return memoria["ultimo_resumen"] != ahora.date().isoformat()


def lineas_de_ticker(ticker, historial, moneda):
    """Las líneas que describen un ticker (se usan en el resumen y en el comando /precio)."""
    d = calcular_datos(ticker, historial)
    diferencia = d["Precio"] - historial["Close"].iloc[-2]
    lineas = [
        f"**{ticker}** — {con_moneda(d['Precio'], moneda)}",
        f"• Último día: {color(d['Día %'])} {'subió' if d['Día %'] >= 0 else 'bajó'} {abs(d['Día %']):.2f} % "
        f"({dinero(diferencia, moneda)} por acción)",
        f"• Última semana: {color(d['Semana %'])} {d['Semana %']:+.2f} % · "
        f"Último año: {color(d['Año %'])} {d['Año %']:+.2f} %",
        f"• {frase_maximo(d, moneda)}",
    ]
    tendencia = frase_tendencia(historial, moneda)
    if tendencia:
        lineas.append(f"• {tendencia}")
    return lineas


def mis_acciones_de(cartera):
    """De la tabla de la cartera, saca {ticker: acciones} solo de lo que todavía tienes."""
    if cartera.empty:
        return {}
    con_acciones = cartera[cartera["Acciones"] > 0]
    return dict(zip(con_acciones["Ticker"], con_acciones["Acciones"]))


def texto_resumen_mercado(historiales, tickers_lista, mis_acciones, encabezado, moneda):
    """El resumen de tu lista de tickers. 'encabezado' son las primeras líneas (título)."""
    lineas = list(encabezado)
    senales_mercado = []
    cuantos, cuantos_suben = 0, 0
    for ticker in tickers_lista:
        if ticker not in historiales:
            lineas += ["", f"**{ticker}**: no pude conseguir su precio."]
            continue
        historial = historiales[ticker]
        cuantos += 1
        cuantos_suben += calcular_datos(ticker, historial)["Día %"] > 0
        lineas += [""] + lineas_de_ticker(ticker, historial, moneda)
        if ticker not in mis_acciones:  # las señales de lo tuyo van en el resumen de tu cartera
            senales_mercado += [f"• **{ticker}** {s}" for s in buscar_senales(historial)]
    if cuantos:
        lineas += ["", f"En total, **{cuantos_suben} de {cuantos}** subieron en el último día de bolsa."]
    lineas += bloque_de_senales(senales_mercado)
    return "\n".join(lineas)


def texto_resumen_cartera(historiales, cartera, mis_acciones, titulo, moneda):
    """El resumen de tu cartera. Devuelve None si no tienes acciones."""
    if not mis_acciones:
        return None
    detalle = []
    total_valor = total_invertido = total_hoy = 0
    senales_mias = []
    for ticker, acciones in mis_acciones.items():
        if ticker not in historiales:
            detalle += ["", f"**{ticker}**: no pude conseguir su precio."]
            continue
        cierres = historiales[ticker]["Close"]
        fila = cartera[cartera["Ticker"] == ticker].iloc[0]
        invertido, precio_promedio = fila["Invertido"], fila["Precio promedio"]
        precio = cierres.iloc[-1]
        valor = acciones * precio
        cambio_hoy = acciones * (precio - cierres.iloc[-2])
        en_papel = valor - invertido
        total_valor += valor
        total_invertido += invertido
        total_hoy += cambio_hoy
        detalle += [
            "",
            f"**{ticker}** — {n_acciones(acciones)}",
            f"• Precio: {con_moneda(precio, moneda)} · Tu precio promedio: {con_moneda(precio_promedio, moneda)}",
            f"• Valen {con_moneda(valor, moneda)} · Último día: {color(cambio_hoy)} {dinero(cambio_hoy, moneda)}",
            f"• Si las vendieras ahora: {color(en_papel)} {'ganarías' if en_papel >= 0 else 'perderías'} "
            f"{monto(en_papel, moneda)} ({cambio_porcentual(valor, invertido):+.2f} %)",
        ]
        senales_mias += [f"• **{ticker}** {s}" for s in buscar_senales(historiales[ticker])]

    total_en_papel = total_valor - total_invertido
    valor_ayer = total_valor - total_hoy
    realizada = cartera["Ganancia realizada"].sum()
    lineas = [titulo, f"-# {nota_moneda(moneda)}", ""]
    lineas.append(f"• Tus acciones valen **{con_moneda(total_valor, moneda)}** (te costaron {con_moneda(total_invertido, moneda)})")
    if valor_ayer:
        lineas.append(f"• Último día de bolsa: {color(total_hoy)} {'ganaste' if total_hoy >= 0 else 'perdiste'} "
                      f"{monto(total_hoy, moneda)} ({cambio_porcentual(total_valor, valor_ayer):+.2f} %)")
    if total_invertido:
        lineas.append(f"• Si vendieras todo ahora: {color(total_en_papel)} "
                      f"{'ganarías' if total_en_papel >= 0 else 'perderías'} {monto(total_en_papel, moneda)} "
                      f"({cambio_porcentual(total_valor, total_invertido):+.2f} %)")
        lineas.append("-# Sin contar comisiones ni impuestos de esa venta.")
    if realizada:
        lineas.append(f"• Ya ganado con tus ventas: {color(realizada)} {dinero(realizada, moneda)}")
    lineas += detalle + bloque_de_senales(senales_mias)
    return "\n".join(lineas)


def mandar_resumenes(historiales, tickers_lista, cartera, mis_acciones, hoy, moneda):
    """El resumen diario de las 2:30: uno al canal de acciones y otro al de tus acciones."""
    encabezado = [f"📊 **Resumen del mercado — {fecha_bonita(hoy)}**",
                  "La bolsa de EE. UU. ya cerró. Así terminó el día para tu lista de tickers:",
                  f"-# {nota_moneda(moneda)}"]
    mandar_a_discord(WEBHOOK_ACCIONES, texto_resumen_mercado(historiales, tickers_lista, mis_acciones, encabezado,
                                                           moneda))
    texto_cartera = texto_resumen_cartera(historiales, cartera, mis_acciones,
                                          f"💼 **Tu cartera — {fecha_bonita(hoy)}**", moneda)
    if texto_cartera:
        mandar_a_discord(WEBHOOK_MIS_ACCIONES, texto_cartera)


# ---------- Una revisión completa ----------

def revisar_una_vez(ahora=None):
    ahora = ahora or datetime.now(ZONA_HORARIA)
    hoy = ahora.date()
    recortar_registro()
    memoria = leer_memoria()

    # Qué tickers mirar: los de tickers.txt + los que tienes (aunque no estén en la lista).
    tickers_lista = leer_tickers()
    moneda = leer_moneda()
    cartera, _ = calcular_cartera(leer_movimientos())  # en dólares; abajo se recalcula en la moneda elegida
    mis_acciones = mis_acciones_de(cartera)
    todos = list(dict.fromkeys(tickers_lista + list(mis_acciones)))  # sin repetidos

    historiales = {}
    for ticker in todos:
        historial = descargar(ticker)
        if historial is not None:
            historiales[ticker] = historial

    # Una sola línea en el registro por cada revisión (con los precios en dólares, tal como llegan).
    precios = " · ".join(f"{t} ${h['Close'].iloc[-1]:,.2f}" for t, h in historiales.items())

    historiales, moneda = convertir_todos(historiales, moneda)
    if mis_acciones:
        cartera, _ = calcular_cartera(leer_movimientos(), moneda)
    nuevos = avisar_movimientos_fuertes(historiales, mis_acciones, memoria, hoy, moneda)
    fechas = sorted({fecha_del_ultimo_dato(h).strftime("%d/%m") for h in historiales.values()})
    registrar(f"Revisión: {precios} (datos del {', '.join(fechas)}). "
              + (f"Avisos nuevos: {nuevos}." if nuevos else "Sin avisos."))

    if toca_resumen(memoria, ahora):
        hubo_bolsa_hoy = any(fecha_del_ultimo_dato(h) == hoy for h in historiales.values())
        if hubo_bolsa_hoy:
            mandar_resumenes(historiales, tickers_lista, cartera, mis_acciones, hoy, moneda)
            registrar("Resumen diario enviado.")
            memoria["ultimo_resumen"] = hoy.isoformat()
        elif ahora.hour >= HORA_LIMITE_DEL_RESUMEN:
            registrar("Hoy no hubo bolsa (festivo): no mando resumen.")
            memoria["ultimo_resumen"] = hoy.isoformat()
        else:
            registrar("Todavía no hay datos de hoy en Yahoo: reintento el resumen en la próxima revisión.")

    guardar_memoria(memoria, hoy)


def mensaje_de_inicio():
    """El mensaje que se manda a Discord cada vez que arranca el servidor."""
    hora_12 = HORA_DEL_RESUMEN - 12 if HORA_DEL_RESUMEN > 12 else HORA_DEL_RESUMEN
    return "\n".join([
        "✅ **Avisos activados**",
        f"• Reviso los precios cada {MINUTOS_ENTRE_REVISIONES} minutos.",
        f"• Te aviso al momento si un ticker sube o baja más de "
        f"{' % o '.join(str(n) for n in NIVELES_DE_AVISO)} % en el día.",
        f"• Resumen diario de lunes a viernes a las {hora_12}:{MINUTO_DEL_RESUMEN:02d} "
        f"{'p. m.' if HORA_DEL_RESUMEN >= 12 else 'a. m.'} (hora de Ciudad Juárez), "
        "después del cierre de la bolsa.",
        "-# Este mensaje aparece cada vez que el servidor se reinicia.",
    ])


def revisar_para_siempre():
    """Lo que corre en segundo plano: revisar, esperar 15 minutos, y volver a empezar."""
    registrar(f"Avisos activados: reviso cada {MINUTOS_ENTRE_REVISIONES} minutos.")
    aviso_inicio = mensaje_de_inicio()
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
