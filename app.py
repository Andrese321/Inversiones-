# app.py
# La página web. Streamlit vuelve a ejecutar este archivo de arriba a abajo
# cada vez que alguien abre la página o toca un botón.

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
        # iloc[0] = el primer día del historial (hace 1 año)
        "Año %": cambio_porcentual(precio, cierres.iloc[0]),
        "Máx. 52 sem.": maximo_52_semanas,
        "Dist. al máx. %": cambio_porcentual(precio, maximo_52_semanas),
    }


# ---------- La página ----------

st.title("📈 Mis inversiones")

tickers = leer_tickers()
if not tickers:
    st.warning("No hay tickers. Escribe uno por línea en el archivo tickers.txt.")
    st.stop()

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
    tabla = pd.DataFrame(filas)
    st.subheader("Precios")
    st.dataframe(
        tabla,
        hide_index=True,
        column_config={
            # pinned=True: la columna Ticker se queda fija al deslizar la tabla
            "Ticker": st.column_config.TextColumn(pinned=True),
            "Precio": st.column_config.NumberColumn(format="$%.2f"),
            "Máx. 52 sem.": st.column_config.NumberColumn(format="$%.2f"),
            "Día %": st.column_config.NumberColumn(format="%+.2f %%"),
            "Semana %": st.column_config.NumberColumn(format="%+.2f %%"),
            "Año %": st.column_config.NumberColumn(format="%+.2f %%"),
            "Dist. al máx. %": st.column_config.NumberColumn(format="%+.2f %%"),
        },
    )
    st.caption("Datos de Yahoo Finance (pueden tener unos minutos de retraso). "
               "Se actualizan cada 5 minutos al recargar la página.")


# ---------- Gráficas ----------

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
            st.line_chart(
                grafica,
                y=["Precio", "Media 50 días", "Media 200 días"],
                color=["#4c9be8", "#f5a623", "#e5484d"],  # azul, naranja, rojo
            )
