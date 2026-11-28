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
