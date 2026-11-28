# app.py
# La página web. Streamlit vuelve a ejecutar este archivo de arriba a abajo
# cada vez que alguien abre la página o toca un botón.

import altair as alt
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Mis inversiones", page_icon="📈")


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


# ---------- Contraseña ----------

contrasena_correcta = leer_archivo("password.txt")

if not contrasena_correcta or not contrasena_correcta.strip():
    st.error("Falta el archivo password.txt (o está vacío). Créalo junto a app.py "
             "y escribe dentro tu contraseña.")
    st.stop()  # st.stop() = no seguir mostrando nada más

# st.session_state recuerda cosas mientras tengas la página abierta.
if not st.session_state.get("entrado"):
    st.title("🔒 Mis inversiones")
    escrita = st.text_input("Contraseña", type="password")
    if st.button("Entrar"):
        if escrita == contrasena_correcta.strip():
            st.session_state["entrado"] = True
            st.rerun()  # recargar la página, ahora ya dentro
        else:
            st.error("Contraseña incorrecta")
    st.stop()


# ---------- Datos de precios ----------

# @st.cache_data guarda el resultado 5 minutos (ttl=300 segundos),
# así no le pedimos los datos a Yahoo cada vez que se recarga la página.
@st.cache_data(ttl=300)
def descargar_historial(ticker):
    """Precios diarios de los últimos 2 años de un ticker.
    Pedimos 2 años (y no 1) porque la media de 200 días necesita
    200 días de bolsa anteriores para poder calcularse."""
    return yf.Ticker(ticker).history(period="2y")


# Un año tiene unos 252 días de bolsa (no cuenta fines de semana ni festivos).
DIAS_DE_BOLSA_EN_UN_ANO = 252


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


# Formatos de las columnas de números, para no repetirlos en cada tabla.
DINERO = st.column_config.NumberColumn(format="$%.2f")
PORCENTAJE = st.column_config.NumberColumn(format="%+.2f %%")
TICKER_FIJO = st.column_config.TextColumn(pinned=True)  # se queda fija al deslizar


# ---------- Precios ----------

st.title("📈 Mis inversiones")

tickers = leer_tickers()
if not tickers:
    st.warning("No hay tickers. Escribe uno por línea en el archivo tickers.txt.")

filas = []
historiales = {}  # guardamos los precios de cada ticker para las gráficas
for ticker in tickers:
    try:
        historial = descargar_historial(ticker)
    except Exception as error:  # por ejemplo, si Yahoo no responde
        st.warning(f"No pude descargar {ticker}: {error}")
        continue
    if len(historial) < 6:
        st.warning(f"No encontré datos suficientes para {ticker}. ¿Está bien escrito?")
        continue
    filas.append(calcular_datos(ticker, historial))
    historiales[ticker] = historial

if filas:
    st.subheader("Precios")
    st.dataframe(
        pd.DataFrame(filas),
        hide_index=True,
        column_config={
            "Ticker": TICKER_FIJO,
            "Precio": DINERO,
            "Máx. 52 sem.": DINERO,
            "Día %": PORCENTAJE,
            "Semana %": PORCENTAJE,
            "Año %": PORCENTAJE,
            "Dist. al máx. %": PORCENTAJE,
        },
    )
    st.caption("Datos de Yahoo Finance (pueden tener unos minutos de retraso). "
               "Se actualizan cada 5 minutos al recargar la página.")


# ---------- Gráficas ----------

COLORES = {"Precio": "#4c9be8", "Media 50 días": "#f5a623", "Media 200 días": "#e5484d"}

if historiales:
    st.subheader("Gráficas (último año)")
    # st.tabs crea una pestaña por ticker; tocas una para ver su gráfica.
    pestanas = st.tabs(list(historiales.keys()))
    for pestana, (ticker, historial) in zip(pestanas, historiales.items()):
        with pestana:
            cierres = historial["Close"]
            grafica = pd.DataFrame({
                "Precio": cierres,
                # rolling(50).mean() = promedio de los últimos 50 cierres, día a día
                "Media 50 días": cierres.rolling(50).mean(),
                "Media 200 días": cierres.rolling(200).mean(),
            })
            grafica = grafica.tail(DIAS_DE_BOLSA_EN_UN_ANO)  # mostrar solo el último año
            grafica.index.name = "Fecha"

            # Altair necesita los datos "a lo largo": una fila por (fecha, línea, valor).
            datos = grafica.reset_index().melt("Fecha", var_name="Línea", value_name="Valor")
            dibujo = alt.Chart(datos).mark_line().encode(
                x=alt.X("Fecha:T", title=None),
                # zero=False: el eje vertical no empieza en 0, sino cerca del precio más bajo
                y=alt.Y("Valor:Q", title=None, scale=alt.Scale(zero=False)),
                color=alt.Color(
                    "Línea:N",
                    scale=alt.Scale(domain=list(COLORES.keys()), range=list(COLORES.values())),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
            )
            st.altair_chart(dibujo, use_container_width=True)


# ---------- Mis compras y ventas ----------

ARCHIVO_MOVIMIENTOS = "movimientos.csv"
COLUMNAS_MOVIMIENTOS = ["Tipo", "Ticker", "Cantidad", "Precio", "Comisión", "Fecha"]


def leer_movimientos():
    """Lee movimientos.csv (compras y ventas). Si todavía no existe, devuelve una tabla vacía."""
    try:
        return pd.read_csv(ARCHIVO_MOVIMIENTOS)
    except FileNotFoundError:
        return pd.DataFrame(columns=COLUMNAS_MOVIMIENTOS)


def guardar_movimientos(movimientos):
    """Guarda la tabla de movimientos en movimientos.csv."""
    movimientos[COLUMNAS_MOVIMIENTOS].to_csv(ARCHIVO_MOVIMIENTOS, index=False)


def calcular_cartera(movimientos):
    """Repasa los movimientos en orden de fecha y calcula, para cada ticker:
    cuántas acciones te quedan, cuánto te costaron y cuánto ganaste con las ventas.
    Usa el método del PRECIO PROMEDIO: al vender, cada acción vendida "costó"
    el precio promedio de las que tenías en ese momento."""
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
                st.warning(f"La venta de {mov['Ticker']} del {mov['Fecha']} es de más acciones "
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
    return tabla


st.header("💼 Mis compras y ventas")
movimientos = leer_movimientos()

# st.form agrupa los campos: nada se guarda hasta pulsar "Guardar".
with st.form("nuevo_movimiento", clear_on_submit=True):
    st.write("**Registrar una compra o una venta**")
    tipo = st.radio("Tipo", ["Compra", "Venta"], horizontal=True)
    ticker_mov = st.text_input("Ticker (por ejemplo VOO)")
    cantidad = st.number_input("Cantidad de acciones", min_value=0.0, step=1.0, format="%.4f")
    precio_mov = st.number_input("Precio por acción ($)", min_value=0.0, step=1.0, format="%.2f")
    comision = st.number_input("Comisión que te cobró el bróker ($, si no hubo deja 0)",
                               min_value=0.0, step=1.0, format="%.2f")
    fecha = st.date_input("Fecha", format="DD/MM/YYYY")
    if st.form_submit_button("Guardar"):
        ticker_mov = ticker_mov.strip().upper()
        # Cuántas acciones de ese ticker tienes ahora (para no vender de más)
        cartera_actual = calcular_cartera(movimientos)
        fila = cartera_actual[cartera_actual["Ticker"] == ticker_mov] if not cartera_actual.empty else cartera_actual
        acciones_que_tienes = fila["Acciones"].sum() if not fila.empty else 0

        if not ticker_mov or cantidad <= 0 or precio_mov <= 0:
            st.error("Rellena el ticker, la cantidad y el precio.")
        elif tipo == "Venta" and cantidad > acciones_que_tienes + 1e-9:
            st.error(f"No puedes vender {cantidad:g} acciones de {ticker_mov}: "
                     f"solo tienes {acciones_que_tienes:g}.")
        else:
            # Añadir una fila nueva al final de la tabla y guardar el archivo.
            movimientos.loc[len(movimientos)] = [tipo, ticker_mov, cantidad, precio_mov, comision, str(fecha)]
            guardar_movimientos(movimientos)
            st.success(f"{tipo} de {ticker_mov} guardada.")

if movimientos.empty:
    st.info("Todavía no has registrado movimientos. Puedes probar con una compra de mentira "
            "y borrarla después.")
else:
    cartera = calcular_cartera(movimientos)

    # --- Precio de hoy de lo que todavía tienes ---
    precios_actuales = {}
    for ticker in cartera.loc[cartera["Acciones"] > 0, "Ticker"]:
        try:
            precios_actuales[ticker] = descargar_historial(ticker)["Close"].iloc[-1]
        except Exception:  # ticker mal escrito o Yahoo no responde
            st.warning(f"No encontré el precio actual de {ticker}.")

    cartera["Precio actual"] = cartera["Ticker"].map(precios_actuales).astype(float)
    cartera["Valor actual"] = cartera["Acciones"] * cartera["Precio actual"]
    # Ganancia "en papel": lo que ganarías si vendieras todo ahora
    cartera["Ganancia en papel $"] = cartera["Valor actual"] - cartera["Invertido"]
    cartera["Ganancia en papel %"] = cartera["Ganancia en papel $"] / cartera["Invertido"] * 100

    # --- Totales ---
    total_invertido = cartera["Invertido"].sum()
    total_valor = cartera["Valor actual"].sum()
    total_en_papel = total_valor - total_invertido
    total_realizada = cartera["Ganancia realizada"].sum()

    columna1, columna2 = st.columns(2)
    columna1.metric("Invertido ahora", f"${total_invertido:,.2f}")
    columna2.metric("Valor actual", f"${total_valor:,.2f}")
    columna3, columna4 = st.columns(2)
    porcentaje = f"{total_en_papel / total_invertido * 100:+.2f} %" if total_invertido else None
    columna3.metric("Ganancia en papel", f"${total_en_papel:,.2f}", delta=porcentaje,
                    help="Lo que ganarías (o perderías) si vendieras todo ahora, sin contar "
                         "comisiones ni impuestos de esa venta.")
    columna4.metric("Ganancia realizada", f"${total_realizada:,.2f}",
                    help="Lo que ya ganaste (o perdiste) de verdad con las ventas que hiciste.")

    st.write("**Por ticker**")
    st.dataframe(
        cartera[["Ticker", "Acciones", "Precio promedio", "Invertido", "Precio actual",
                 "Valor actual", "Ganancia en papel $", "Ganancia en papel %", "Ganancia realizada"]],
        hide_index=True,
        column_config={
            "Ticker": TICKER_FIJO,
            "Acciones": st.column_config.NumberColumn(format="%.4f"),
            "Precio promedio": DINERO,
            "Invertido": DINERO,
            "Precio actual": DINERO,
            "Valor actual": DINERO,
            "Ganancia en papel $": DINERO,
            "Ganancia en papel %": PORCENTAJE,
            "Ganancia realizada": DINERO,
        },
    )

    # --- Historial y borrar ---
    st.write("**Historial de movimientos**")
    st.dataframe(
        movimientos[COLUMNAS_MOVIMIENTOS],
        hide_index=True,
        column_config={
            "Tipo": st.column_config.TextColumn(pinned=True),
            "Cantidad": st.column_config.NumberColumn(format="%.4f"),
            "Precio": DINERO,
            "Comisión": DINERO,
        },
    )

    with st.expander("🗑️ Borrar un movimiento"):
        def describir(numero_fila):
            fila = movimientos.loc[numero_fila]
            return (f"{fila['Tipo']} {fila['Ticker']}: {fila['Cantidad']:g} "
                    f"a ${fila['Precio']:.2f} ({fila['Fecha']})")

        a_borrar = st.selectbox("¿Cuál?", options=movimientos.index, format_func=describir)
        if st.button("Borrar este movimiento"):
            guardar_movimientos(movimientos.drop(a_borrar))
            st.rerun()
