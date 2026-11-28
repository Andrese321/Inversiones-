# comun.py
# Funciones que usan tanto la página (app.py) como los avisos de Discord (avisos.py).
# Así no repetimos el mismo código en dos sitios.

import json
import time

import pandas as pd
import yfinance as yf

# Un año tiene unos 252 días de bolsa (no cuenta fines de semana ni festivos).
DIAS_DE_BOLSA_EN_UN_ANO = 252

ARCHIVO_MOVIMIENTOS = "movimientos.csv"
# "Moneda" = en qué moneda pagaste (MXN o USD).
# "Tipo de cambio" = cuántos pesos valía un dólar ese día (se guarda solo al registrar).
COLUMNAS_MOVIMIENTOS = ["Tipo", "Ticker", "Cantidad", "Precio", "Comisión", "Moneda", "Tipo de cambio", "Fecha"]


# ---------- Leer archivos de texto ----------

def leer_archivo(nombre):
    """Devuelve el texto de un archivo, o None si el archivo no existe."""
    try:
        with open(nombre, encoding="utf-8") as archivo:
            return archivo.read()
    except FileNotFoundError:
        return None


def leer_tickers():
    """Lee tickers.txt: un ticker por línea. Las líneas que empiezan con # se ignoran."""
    texto = leer_archivo("tickers.txt") or ""
    tickers = []
    for linea in texto.splitlines():
        linea = linea.strip().upper()
        if linea and not linea.startswith("#"):
            tickers.append(linea)
    return tickers


# ---------- Monedas: pesos (MXN) y dólares (USD) ----------

MONEDAS = {"MXN": "pesos mexicanos", "USD": "dólares"}
ARCHIVO_AJUSTES = "ajustes.json"  # aquí se guarda en qué moneda quieres ver todo


def leer_ajustes():
    try:
        return json.loads(leer_archivo(ARCHIVO_AJUSTES) or "{}")
    except json.JSONDecodeError:
        return {}


def leer_moneda():
    """En qué moneda quieres ver los precios: "MXN" (por defecto) o "USD"."""
    moneda = leer_ajustes().get("moneda", "MXN")
    return moneda if moneda in MONEDAS else "MXN"


def guardar_moneda(moneda):
    ajustes = leer_ajustes()
    ajustes["moneda"] = moneda
    with open(ARCHIVO_AJUSTES, "w", encoding="utf-8") as archivo:
        json.dump(ajustes, archivo, indent=1)


def con_moneda(valor, moneda):
    """$1,234.56 MXN"""
    return f"${valor:,.2f} {moneda}"


def monto(cantidad, moneda):
    """Una cantidad sin signo, por ejemplo $12.50 MXN. Se usa cuando la frase ya dice
    si es ganancia o pérdida ("perdiste $3.00 MXN", y no "perdiste -$3.00 MXN")."""
    return f"${abs(cantidad):,.2f} {moneda}"


def dinero(cantidad, moneda):
    """Una cantidad con signo, por ejemplo +$12.50 MXN o -$3.00 MXN."""
    signo = "+" if cantidad >= 0 else "-"
    return f"{signo}${abs(cantidad):,.2f} {moneda}"


# El tipo de cambio se descarga de Yahoo Finance (ticker "MXN=X": pesos por 1 dólar)
# y se guarda en memoria 1 hora, para no pedirlo a cada rato.
_tipo_de_cambio = {"momento": 0.0, "serie": None}


def serie_tipo_de_cambio():
    """Pesos por dólar, un valor por día, de los últimos 5 años."""
    if _tipo_de_cambio["serie"] is None or time.time() - _tipo_de_cambio["momento"] > 3600:
        cierres = yf.Ticker("MXN=X").history(period="5y")["Close"].dropna()
        if cierres.empty:
            raise RuntimeError("Yahoo Finance no devolvió el tipo de cambio")
        por_dia = cierres.groupby(cierres.index.date).last()  # un valor por fecha
        _tipo_de_cambio.update(momento=time.time(), serie=por_dia)
    return _tipo_de_cambio["serie"]


def tipo_de_cambio_hoy():
    return float(serie_tipo_de_cambio().iloc[-1])


def tipo_de_cambio_en(fecha):
    """El tipo de cambio de una fecha (o del último día anterior con dato, si fue fin de semana)."""
    if isinstance(fecha, str):
        fecha = pd.to_datetime(fecha).date()
    serie = serie_tipo_de_cambio()
    anteriores = serie[serie.index <= fecha]
    return float(anteriores.iloc[-1] if len(anteriores) else serie.iloc[0])


def convertir_historial(historial, moneda):
    """Pasa los precios (que vienen en dólares) a la moneda elegida.
    En pesos, CADA DÍA se convierte con el tipo de cambio de ESE día, así los porcentajes,
    las medias y las gráficas muestran lo que de verdad vive alguien que invierte en pesos."""
    if moneda == "USD":
        return historial
    serie = serie_tipo_de_cambio()
    fechas = list(historial.index.date)
    todas = sorted(set(serie.index) | set(fechas))
    tipo_de_cambio = serie.reindex(todas).ffill().bfill().reindex(fechas)  # rellenar días sin dato
    convertido = historial.copy()
    for columna in ("Close", "High"):
        convertido[columna] = historial[columna].values * tipo_de_cambio.values
    return convertido


# ---------- Cálculos de precios ----------

def n_acciones(cantidad):
    """'1 acción', '2 acciones', '0.5 acciones'"""
    return f"{cantidad:g} acción" if cantidad == 1 else f"{cantidad:g} acciones"


def cambio_porcentual(precio_nuevo, precio_viejo):
    return (precio_nuevo - precio_viejo) / precio_viejo * 100


def calcular_datos(ticker, historial):
    """Saca de los precios diarios los números que queremos mostrar."""
    ultimo_ano = historial.tail(DIAS_DE_BOLSA_EN_UN_ANO)  # solo el último año
    cierres = ultimo_ano["Close"]
    precio = cierres.iloc[-1]          # último precio
    maximo_52_semanas = ultimo_ano["High"].max()
    return {
        "Ticker": ticker,
        "Precio": precio,
        # iloc[-2] = el día anterior; iloc[-6] = hace 5 días de bolsa (1 semana)
        "Día %": cambio_porcentual(precio, cierres.iloc[-2]),
        "Semana %": cambio_porcentual(precio, cierres.iloc[-6]),
        # iloc[0] = el primer día del último año
        "Año %": cambio_porcentual(precio, cierres.iloc[0]),
        "Máx. 52 sem.": maximo_52_semanas,
        "Dist. al máx. %": cambio_porcentual(precio, maximo_52_semanas),
    }


# ---------- Compras y ventas ----------

def leer_movimientos():
    """Lee movimientos.csv (compras y ventas). Si todavía no existe, devuelve una tabla vacía."""
    try:
        movimientos = pd.read_csv(ARCHIVO_MOVIMIENTOS)
    except FileNotFoundError:
        return pd.DataFrame(columns=COLUMNAS_MOVIMIENTOS)
    # Movimientos guardados antes de que existieran las monedas: eran en dólares.
    if "Moneda" not in movimientos:
        movimientos["Moneda"] = "USD"
    if "Tipo de cambio" not in movimientos:
        movimientos["Tipo de cambio"] = float("nan")
    return movimientos[COLUMNAS_MOVIMIENTOS]


def en_moneda(movimiento, valor, moneda):
    """Convierte un precio o comisión de un movimiento a la moneda pedida,
    con el tipo de cambio del día de ese movimiento."""
    if movimiento["Moneda"] == moneda:
        return valor
    tipo_de_cambio = movimiento["Tipo de cambio"]
    if pd.isna(tipo_de_cambio):  # movimiento viejo sin tipo de cambio guardado
        tipo_de_cambio = tipo_de_cambio_en(movimiento["Fecha"])
    return valor * tipo_de_cambio if moneda == "MXN" else valor / tipo_de_cambio


def calcular_cartera(movimientos, moneda="USD"):
    """Repasa los movimientos en orden de fecha y calcula, para cada ticker:
    cuántas acciones te quedan, cuánto te costaron y cuánto ganaste con las ventas.
    Usa el método del PRECIO PROMEDIO: al vender, cada acción vendida "costó"
    el precio promedio de las que tenías en ese momento.

    Todo el dinero sale en 'moneda' (cada movimiento se convierte con el tipo de cambio de su día).
    Devuelve dos cosas: la tabla con los números y una lista de problemas encontrados."""
    problemas = []

    # Ordenar por fecha. Si una compra y una venta son del mismo día, primero la compra.
    ordenados = movimientos.assign(orden=(movimientos["Tipo"] == "Venta").astype(int))
    ordenados = ordenados.sort_values(["Fecha", "orden"], kind="stable")

    cartera = {}  # un diccionario por ticker con sus números
    for _, mov in ordenados.iterrows():
        datos = cartera.setdefault(mov["Ticker"], {"Acciones": 0.0, "Invertido": 0.0, "Ganancia realizada": 0.0})
        precio = en_moneda(mov, mov["Precio"], moneda)
        comision = en_moneda(mov, mov["Comisión"], moneda)
        if mov["Tipo"] == "Compra":
            datos["Acciones"] += mov["Cantidad"]
            # Lo que pagaste por las acciones + la comisión de la compra
            datos["Invertido"] += mov["Cantidad"] * precio + comision
        else:  # Venta
            if mov["Cantidad"] > datos["Acciones"] + 1e-9:
                problemas.append(f"La venta de {mov['Ticker']} del {mov['Fecha']} es de más acciones "
                                 f"de las que tenías en esa fecha. No la tengo en cuenta: revisa tus movimientos.")
                continue
            precio_promedio = datos["Invertido"] / datos["Acciones"] if datos["Acciones"] else 0
            costo_de_lo_vendido = precio_promedio * mov["Cantidad"]
            lo_que_te_pagaron = mov["Cantidad"] * precio - comision
            datos["Ganancia realizada"] += lo_que_te_pagaron - costo_de_lo_vendido
            datos["Acciones"] -= mov["Cantidad"]
            datos["Invertido"] -= costo_de_lo_vendido
            if datos["Acciones"] < 1e-9:  # vendiste todo: dejar en 0 exacto
                datos["Acciones"] = 0.0
                datos["Invertido"] = 0.0

    tabla = pd.DataFrame([{"Ticker": t, **d} for t, d in cartera.items()])
    if not tabla.empty:
        tabla["Precio promedio"] = tabla["Invertido"] / tabla["Acciones"].where(tabla["Acciones"] > 0)
    return tabla, problemas


def guardar_movimientos(movimientos):
    """Guarda la tabla de movimientos en movimientos.csv."""
    movimientos[COLUMNAS_MOVIMIENTOS].to_csv(ARCHIVO_MOVIMIENTOS, index=False)


def agregar_movimiento(tipo, ticker, cantidad, precio, comision, fecha, moneda):
    """Revisa que el movimiento tenga sentido y lo guarda en movimientos.csv.
    La usan la página y el bot, para que las reglas sean las mismas.
    Devuelve un mensaje de error, o None si se guardó bien."""
    ticker = ticker.strip().upper()
    if not ticker or cantidad <= 0 or precio <= 0:
        return "Rellena el ticker, la cantidad y el precio (mayores que 0)."
    if comision < 0:
        return "La comisión no puede ser negativa."
    if moneda not in MONEDAS:
        return "La moneda tiene que ser MXN o USD."
    try:
        tipo_de_cambio = tipo_de_cambio_en(fecha)  # se guarda para poder convertir después
    except Exception:
        return "No pude obtener el tipo de cambio de Yahoo Finance. Prueba de nuevo en un rato."
    movimientos = leer_movimientos()
    if tipo == "Venta":
        # Cuántas acciones de ese ticker tienes ahora (para no vender de más)
        cartera, _ = calcular_cartera(movimientos)
        fila = cartera[cartera["Ticker"] == ticker] if not cartera.empty else cartera
        tienes = fila["Acciones"].sum() if not fila.empty else 0
        if cantidad > tienes + 1e-9:
            return f"No puedes vender {cantidad:g} acciones de {ticker}: solo tienes {tienes:g}."
    # Añadir una fila nueva al final de la tabla y guardar el archivo.
    movimientos.loc[len(movimientos)] = [tipo, ticker, cantidad, precio, comision, moneda,
                                         round(tipo_de_cambio, 4), str(fecha)]
    guardar_movimientos(movimientos)
    return None


# ---------- Cambiar la lista de tickers ----------

def agregar_ticker(ticker):
    """Añade un ticker al final de tickers.txt. Devuelve False si ya estaba."""
    ticker = ticker.strip().upper()
    if ticker in leer_tickers():
        return False
    texto = leer_archivo("tickers.txt") or ""
    if texto and not texto.endswith("\n"):
        texto += "\n"
    with open("tickers.txt", "w", encoding="utf-8") as archivo:
        archivo.write(texto + ticker + "\n")
    return True


def quitar_ticker(ticker):
    """Quita un ticker de tickers.txt (deja los comentarios). Devuelve False si no estaba."""
    ticker = ticker.strip().upper()
    if ticker not in leer_tickers():
        return False
    lineas = (leer_archivo("tickers.txt") or "").splitlines()
    lineas = [linea for linea in lineas if linea.strip().upper() != ticker]
    with open("tickers.txt", "w", encoding="utf-8") as archivo:
        archivo.write("\n".join(lineas) + "\n")
    return True
