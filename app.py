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


# ---------- Mis compras ----------

ARCHIVO_COMPRAS = "compras.csv"
COLUMNAS_COMPRAS = ["Ticker", "Cantidad", "Precio", "Fecha"]


def leer_compras():
    """Lee compras.csv. Si todavía no existe, devuelve una tabla vacía."""
    try:
        return pd.read_csv(ARCHIVO_COMPRAS)
    except FileNotFoundError:
        return pd.DataFrame(columns=COLUMNAS_COMPRAS)


def guardar_compras(compras):
    """Guarda la tabla de compras en compras.csv."""
    compras[COLUMNAS_COMPRAS].to_csv(ARCHIVO_COMPRAS, index=False)


st.header("💼 Mis compras")
compras = leer_compras()

# st.form agrupa los campos: nada se guarda hasta pulsar "Guardar compra".
with st.form("nueva_compra", clear_on_submit=True):
    st.write("**Registrar una compra**")
    ticker_compra = st.text_input("Ticker (por ejemplo VOO)")
    cantidad = st.number_input("Cantidad de acciones", min_value=0.0, step=1.0, format="%.4f")
    precio_compra = st.number_input("Precio por acción ($)", min_value=0.0, step=1.0, format="%.2f")
    fecha = st.date_input("Fecha de compra", format="DD/MM/YYYY")
    if st.form_submit_button("Guardar compra"):
        ticker_compra = ticker_compra.strip().upper()
        if not ticker_compra or cantidad <= 0 or precio_compra <= 0:
            st.error("Rellena el ticker, la cantidad y el precio.")
        else:
            # Añadir una fila nueva al final de la tabla y guardar el archivo.
            compras.loc[len(compras)] = [ticker_compra, cantidad, precio_compra, str(fecha)]
            guardar_compras(compras)
            st.success(f"Compra de {ticker_compra} guardada.")

if compras.empty:
    st.info("Todavía no has registrado compras. Puedes probar con una compra de mentira "
            "y borrarla después.")
else:
    # --- Resumen por ticker ---
    compras["Invertido"] = compras["Cantidad"] * compras["Precio"]
    resumen = compras.groupby("Ticker", as_index=False).agg(
        Cantidad=("Cantidad", "sum"),
        Invertido=("Invertido", "sum"),
    )

    precios_actuales = {}
    for ticker in resumen["Ticker"]:
        try:
            precios_actuales[ticker] = descargar_historial(ticker)["Close"].iloc[-1]
        except Exception:  # ticker mal escrito o Yahoo no responde
            precios_actuales[ticker] = None
            st.warning(f"No encontré el precio actual de {ticker}.")

    resumen["Precio actual"] = resumen["Ticker"].map(precios_actuales).astype(float)
    resumen["Valor actual"] = resumen["Cantidad"] * resumen["Precio actual"]
    resumen["Ganancia $"] = resumen["Valor actual"] - resumen["Invertido"]
    resumen["Ganancia %"] = resumen["Ganancia $"] / resumen["Invertido"] * 100

    # --- Totales ---
    total_invertido = resumen["Invertido"].sum()
    total_valor = resumen["Valor actual"].sum()
    total_ganancia = total_valor - total_invertido

    columna1, columna2, columna3 = st.columns(3)
    columna1.metric("Total invertido", f"${total_invertido:,.2f}")
    columna2.metric("Valor actual", f"${total_valor:,.2f}")
    columna3.metric("Ganancia / pérdida", f"${total_ganancia:,.2f}",
                    delta=f"{total_ganancia / total_invertido * 100:+.2f} %")

    st.write("**Por ticker**")
    st.dataframe(
        resumen,
        hide_index=True,
        column_config={
            "Ticker": TICKER_FIJO,
            "Cantidad": st.column_config.NumberColumn(format="%.4f"),
            "Invertido": DINERO,
            "Precio actual": DINERO,
            "Valor actual": DINERO,
            "Ganancia $": DINERO,
            "Ganancia %": PORCENTAJE,
        },
    )

    # --- Historial y borrar ---
    st.write("**Historial de compras**")
    st.dataframe(
        compras[COLUMNAS_COMPRAS],
        hide_index=True,
        column_config={
            "Ticker": TICKER_FIJO,
            "Cantidad": st.column_config.NumberColumn(format="%.4f"),
            "Precio": DINERO,
        },
    )

    with st.expander("🗑️ Borrar una compra"):
        def describir(numero_fila):
            fila = compras.loc[numero_fila]
            return f"{fila['Ticker']}: {fila['Cantidad']:g} a ${fila['Precio']:.2f} ({fila['Fecha']})"

        a_borrar = st.selectbox("¿Cuál?", options=compras.index, format_func=describir)
        if st.button("Borrar esta compra"):
            guardar_compras(compras.drop(a_borrar))
            st.rerun()
