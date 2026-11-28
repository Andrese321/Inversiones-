# comun.py
# Funciones que usan tanto la página (app.py) como los avisos de Discord (avisos.py).
# Así no repetimos el mismo código en dos sitios.

import pandas as pd

# Un año tiene unos 252 días de bolsa (no cuenta fines de semana ni festivos).
DIAS_DE_BOLSA_EN_UN_ANO = 252

ARCHIVO_MOVIMIENTOS = "movimientos.csv"
COLUMNAS_MOVIMIENTOS = ["Tipo", "Ticker", "Cantidad", "Precio", "Comisión", "Fecha"]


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
        return pd.read_csv(ARCHIVO_MOVIMIENTOS)
    except FileNotFoundError:
        return pd.DataFrame(columns=COLUMNAS_MOVIMIENTOS)


def calcular_cartera(movimientos):
    """Repasa los movimientos en orden de fecha y calcula, para cada ticker:
    cuántas acciones te quedan, cuánto te costaron y cuánto ganaste con las ventas.
    Usa el método del PRECIO PROMEDIO: al vender, cada acción vendida "costó"
    el precio promedio de las que tenías en ese momento.

    Devuelve dos cosas: la tabla con los números y una lista de problemas encontrados."""
    problemas = []

    # Ordenar por fecha. Si una compra y una venta son del mismo día, primero la compra.
    ordenados = movimientos.assign(orden=(movimientos["Tipo"] == "Venta").astype(int))
    ordenados = ordenados.sort_values(["Fecha", "orden"], kind="stable")

    cartera = {}  # un diccionario por ticker con sus números
    for _, mov in ordenados.iterrows():
        datos = cartera.setdefault(mov["Ticker"], {"Acciones": 0.0, "Invertido": 0.0, "Ganancia realizada": 0.0})
        if mov["Tipo"] == "Compra":
            datos["Acciones"] += mov["Cantidad"]
            # Lo que pagaste por las acciones + la comisión de la compra
            datos["Invertido"] += mov["Cantidad"] * mov["Precio"] + mov["Comisión"]
        else:  # Venta
            if mov["Cantidad"] > datos["Acciones"] + 1e-9:
                problemas.append(f"La venta de {mov['Ticker']} del {mov['Fecha']} es de más acciones "
                                 f"de las que tenías en esa fecha. No la tengo en cuenta: revisa tus movimientos.")
                continue
            precio_promedio = datos["Invertido"] / datos["Acciones"] if datos["Acciones"] else 0
            costo_de_lo_vendido = precio_promedio * mov["Cantidad"]
            lo_que_te_pagaron = mov["Cantidad"] * mov["Precio"] - mov["Comisión"]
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


def agregar_movimiento(tipo, ticker, cantidad, precio, comision, fecha):
    """Revisa que el movimiento tenga sentido y lo guarda en movimientos.csv.
    La usan la página y el bot, para que las reglas sean las mismas.
    Devuelve un mensaje de error, o None si se guardó bien."""
    ticker = ticker.strip().upper()
    if not ticker or cantidad <= 0 or precio <= 0:
        return "Rellena el ticker, la cantidad y el precio (mayores que 0)."
    if comision < 0:
        return "La comisión no puede ser negativa."
    movimientos = leer_movimientos()
    if tipo == "Venta":
        # Cuántas acciones de ese ticker tienes ahora (para no vender de más)
        cartera, _ = calcular_cartera(movimientos)
        fila = cartera[cartera["Ticker"] == ticker] if not cartera.empty else cartera
        tienes = fila["Acciones"].sum() if not fila.empty else 0
        if cantidad > tienes + 1e-9:
            return f"No puedes vender {cantidad:g} acciones de {ticker}: solo tienes {tienes:g}."
    # Añadir una fila nueva al final de la tabla y guardar el archivo.
    movimientos.loc[len(movimientos)] = [tipo, ticker, cantidad, precio, comision, str(fecha)]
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
