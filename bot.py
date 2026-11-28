# bot.py
# El bot de Discord: responde a comandos como /precio, /cartera o /comprar.
# main.py lo pone a funcionar en segundo plano, junto a la página web y los avisos.
# Los avisos automáticos y el resumen diario NO son del bot: siguen saliendo por webhook (avisos.py).

import asyncio
import io
import time
from datetime import datetime
from typing import Optional

import discord
import matplotlib
from discord import app_commands
from discord.ext import commands

matplotlib.use("Agg")  # dibujar gráficas sin pantalla (el servidor no tiene)
import matplotlib.dates as mdates
import matplotlib.ticker
import matplotlib.pyplot as plt

from avisos import (
    ZONA_HORARIA,
    bloque_de_senales,
    buscar_senales,
    color,
    convertir_todos,
    descargar,
    fecha_bonita,
    fecha_del_ultimo_dato,
    frase_tendencia,
    lineas_de_ticker,
    mis_acciones_de,
    nota_moneda,
    partir_en_trozos,
    registrar,
    texto_resumen_cartera,
    texto_resumen_mercado,
)
from comun import (
    MONEDAS,
    DIAS_DE_BOLSA_EN_UN_ANO,
    agregar_movimiento,
    agregar_ticker,
    calcular_cartera,
    con_moneda,
    dinero,
    guardar_moneda,
    guardar_movimientos,
    leer_archivo,
    leer_moneda,
    leer_movimientos,
    leer_tickers,
    monto,
    n_acciones,
    quitar_ticker,
    tipo_de_cambio_hoy,
)
from guia import TEMAS

ARCHIVO_TOKEN = "bot_token.txt"  # el token del bot (secreto): nunca en el código
COLOR_DEL_BOT = discord.Color.from_rgb(76, 155, 232)  # azul, el mismo de la línea de precio


# ---------- Solo el dueño puede usar el bot ----------

class ArbolSoloDueno(app_commands.CommandTree):
    """Antes de cada comando, comprueba que quien lo usa sea el dueño de la aplicación
    (el que la creó en el Portal de Desarrolladores de Discord)."""

    async def interaction_check(self, interaction):
        if await interaction.client.is_owner(interaction.user):
            return True
        await interaction.response.send_message("🔒 Este bot es personal: solo su dueño puede usarlo.",
                                                ephemeral=True)
        return False


# Intents = qué información pide el bot a Discord. Para comandos de barra basta con lo básico.
bot = commands.Bot(command_prefix=commands.when_mentioned, intents=discord.Intents.default(),
                   tree_cls=ArbolSoloDueno, help_command=None)


def registrar_bot(mensaje):
    registrar(f"(bot) {mensaje}")


async def sincronizar(servidor):
    """Registra los comandos en un servidor de Discord para que aparezcan al escribir /."""
    bot.tree.copy_global_to(guild=servidor)
    await bot.tree.sync(guild=servidor)


@bot.event
async def on_ready():
    if not getattr(bot, "ya_sincronizado", False):
        for servidor in bot.guilds:
            await sincronizar(servidor)
        bot.ya_sincronizado = True
    registrar_bot(f"Conectado como {bot.user} en {len(bot.guilds)} servidor(es) de Discord.")


@bot.event
async def on_guild_join(servidor):
    await sincronizar(servidor)
    registrar_bot(f"Me añadieron al servidor {servidor.name}.")


# ---------- Ayudas ----------

def cartera_actual():
    """(tabla de la cartera, {ticker: acciones que tienes})"""
    cartera, _ = calcular_cartera(leer_movimientos())
    return cartera, mis_acciones_de(cartera)


def descargar_varios(tickers):
    """Descarga varios tickers. Devuelve {ticker: historial} solo de los que funcionaron."""
    historiales = {}
    for ticker in tickers:
        historial = descargar(ticker)
        if historial is not None:
            historiales[ticker] = historial
    return historiales


def descargar_en_moneda(tickers):
    """Descarga y convierte a tu moneda. Devuelve (historiales, moneda usada)."""
    return convertir_todos(descargar_varios(tickers), leer_moneda())


def no_encontrado(ticker):
    return (f"❓ No encontré datos de **{ticker}** en Yahoo Finance. ¿Está bien escrito?\n"
            f"-# Usa `/aprender ticker` para saber cómo encontrar el código correcto.")


def fecha_corta(texto_fecha):
    """'2026-11-27' -> '27/11/2026'"""
    try:
        return datetime.strptime(str(texto_fecha), "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return str(texto_fecha)


async def responder(interaction, texto):
    """Manda un texto, partido en varios mensajes si es muy largo."""
    for trozo in partir_en_trozos(texto):
        await interaction.followup.send(trozo)


async def sugerir_tickers(interaction, escrito: str):
    """Autocompletar: sugiere tus tickers (lista + los que tienes) mientras escribes."""
    _, mis_acciones = cartera_actual()
    tickers = list(dict.fromkeys(leer_tickers() + list(mis_acciones)))
    escrito = escrito.upper()
    return [app_commands.Choice(name=t, value=t) for t in tickers if escrito in t][:25]


# ================= A. CONSULTAR =================

@bot.tree.command(name="precio", description="Precio y datos de un ticker: día, semana, año, máximo y tendencia")
@app_commands.describe(ticker="El código del ticker, por ejemplo VOO o AAPL")
@app_commands.autocomplete(ticker=sugerir_tickers)
async def precio(interaction: discord.Interaction, ticker: str):
    await interaction.response.defer(thinking=True)  # "pensando...": Yahoo puede tardar unos segundos
    ticker = ticker.strip().upper()
    historiales, moneda = await asyncio.to_thread(descargar_en_moneda, [ticker])
    if ticker not in historiales:
        await interaction.followup.send(no_encontrado(ticker))
        return
    historial = historiales[ticker]

    lineas = [f"🔎 Datos del último día de bolsa ({fecha_bonita(fecha_del_ultimo_dato(historial))})",
              f"-# {nota_moneda(moneda)}", ""]
    lineas += lineas_de_ticker(ticker, historial, moneda)
    if moneda == "MXN":  # también el precio en dólares, como referencia
        try:
            lineas.append(f"• En dólares: {con_moneda(historial['Close'].iloc[-1] / tipo_de_cambio_hoy(), 'USD')}")
        except Exception:
            pass
    _, mis_acciones = cartera_actual()
    if ticker in mis_acciones:
        acciones = mis_acciones[ticker]
        lineas.append(f"• **Tienes {n_acciones(acciones)}**, que valen "
                      f"{con_moneda(acciones * historial['Close'].iloc[-1], moneda)}. Más detalle con `/cartera`.")
    lineas += bloque_de_senales(buscar_senales(historial), titulo="Señales del último día")
    lineas.append("-# ¿Algo no se entiende? Usa `/aprender`. Gráfica con `/grafica`.")
    await responder(interaction, "\n".join(lineas))


@bot.tree.command(name="resumen", description="Resumen de toda tu lista de tickers, ahora mismo")
async def resumen(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    tickers = leer_tickers()
    if not tickers:
        await interaction.followup.send("Tu lista de tickers está vacía. Añade uno con `/agregar`.")
        return
    _, mis_acciones = cartera_actual()
    historiales, moneda = await asyncio.to_thread(descargar_en_moneda, tickers)
    if not historiales:
        await interaction.followup.send("No pude descargar ningún precio. Prueba de nuevo en un rato.")
        return
    fecha = max(fecha_del_ultimo_dato(h) for h in historiales.values())
    encabezado = [f"📊 **Tu lista de tickers — datos del {fecha_bonita(fecha)}**",
                  "Así terminó (o va, si la bolsa está abierta) el último día de bolsa:",
                  f"-# {nota_moneda(moneda)}"]
    await responder(interaction, texto_resumen_mercado(historiales, tickers, mis_acciones, encabezado, moneda))


@bot.tree.command(name="cartera", description="Cuánto valen tus acciones y cuánto ganas o pierdes")
async def cartera(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    _, mis_acciones = cartera_actual()
    historiales, moneda = await asyncio.to_thread(descargar_en_moneda, list(mis_acciones))
    tabla, _ = await asyncio.to_thread(calcular_cartera, leer_movimientos(), moneda)
    if tabla.empty:
        await interaction.followup.send("💼 Todavía no registraste ninguna compra. Usa `/comprar` cuando hagas una "
                                        "(o para practicar con una de mentira y luego `/borrar`).")
        return
    if not mis_acciones:
        realizada = tabla["Ganancia realizada"].sum()
        await interaction.followup.send(f"💼 Ahora no tienes acciones (las vendiste todas).\n"
                                        f"• Ganancia realizada con tus ventas: {color(realizada)} {dinero(realizada, moneda)}")
        return
    fecha = max((fecha_del_ultimo_dato(h) for h in historiales.values()), default=None)
    titulo = f"💼 **Tu cartera — datos del {fecha_bonita(fecha)}**" if fecha else "💼 **Tu cartera**"
    await responder(interaction, texto_resumen_cartera(historiales, tabla, mis_acciones, titulo, moneda))


# ================= B. REGISTRAR COMPRAS Y VENTAS =================

def leer_fecha(texto):
    """Convierte 'DD/MM/AAAA' en una fecha. Vacío = hoy. Devuelve (fecha, error)."""
    hoy = datetime.now(ZONA_HORARIA).date()
    if not texto:
        return hoy, None
    try:
        fecha = datetime.strptime(texto.strip(), "%d/%m/%Y").date()
    except ValueError:
        return None, "La fecha tiene que ser así: DD/MM/AAAA (por ejemplo 27/11/2026)."
    if fecha > hoy:
        return None, "La fecha no puede ser en el futuro."
    return fecha, None


async def registrar_movimiento(interaction, tipo, ticker, cantidad, precio_accion, comision, fecha_texto, moneda):
    """Lo que hacen /comprar y /vender (casi lo mismo, por eso está junto)."""
    await interaction.response.defer(thinking=True)
    ticker = ticker.strip().upper()
    fecha, error = leer_fecha(fecha_texto)
    if error:
        await interaction.followup.send(f"❌ {error}")
        return
    historial = await asyncio.to_thread(descargar, ticker)  # comprobar que el ticker existe
    if historial is None:
        await interaction.followup.send(no_encontrado(ticker))
        return

    moneda = moneda.value if moneda else leer_moneda()  # si no eliges, la de tus ajustes
    antes, _ = await asyncio.to_thread(calcular_cartera, leer_movimientos(), moneda)
    error = await asyncio.to_thread(agregar_movimiento, tipo, ticker, cantidad, precio_accion, comision, fecha, moneda)
    if error:
        await interaction.followup.send(f"❌ {error}")
        return
    despues, _ = await asyncio.to_thread(calcular_cartera, leer_movimientos(), moneda)
    fila = despues[despues["Ticker"] == ticker].iloc[0]

    total = cantidad * precio_accion
    verbo = "Compra" if tipo == "Compra" else "Venta"
    lineas = [
        f"✅ **{verbo} registrada**",
        f"• {n_acciones(cantidad)} de **{ticker}** a {con_moneda(precio_accion, moneda)} = {con_moneda(total, moneda)}"
        + (f" ({'+' if tipo == 'Compra' else '−'} {con_moneda(comision, moneda)} de comisión)" if comision else ""),
        f"• Fecha: {fecha.strftime('%d/%m/%Y')}",
    ]
    if tipo == "Venta":
        realizada_antes = antes.loc[antes["Ticker"] == ticker, "Ganancia realizada"].sum()
        ganancia = fila["Ganancia realizada"] - realizada_antes
        lineas.append(f"• Con esta venta {'ganaste' if ganancia >= 0 else 'perdiste'} "
                      f"{color(ganancia)} **{monto(ganancia, moneda)}** (calculado con tu precio promedio)")
    if fila["Acciones"] > 0:
        lineas.append(f"• Ahora tienes **{n_acciones(fila['Acciones'])}** de {ticker}, "
                      f"con precio promedio {con_moneda(fila['Precio promedio'], moneda)}")
    else:
        lineas.append(f"• Ya no te quedan acciones de {ticker}.")

    # Aviso por si hubo un error al escribir el precio (por ejemplo 66.97 en vez de 669.70)
    historiales_moneda, moneda_precio = convertir_todos({ticker: historial}, moneda)
    precio_actual = historiales_moneda[ticker]["Close"].iloc[-1]
    if moneda_precio == moneda and abs(precio_accion - precio_actual) / precio_actual > 0.5:
        lineas.append(f"⚠️ Ojo: pusiste {con_moneda(precio_accion, moneda)}, pero hoy cotiza a "
                      f"{con_moneda(precio_actual, moneda)}. ¿Elegiste bien la moneda? "
                      "Si fue un error, bórralo con `/movimientos` y `/borrar`.")
    lineas.append("-# ¿Te equivocaste? Usa `/movimientos` para ver el número y `/borrar` para quitarlo.")
    registrar_bot(f"{verbo} registrada: {cantidad:g} {ticker} a {con_moneda(precio_accion, moneda)}")
    await interaction.followup.send("\n".join(lineas))


@bot.tree.command(name="comprar", description="Registrar una compra de acciones")
@app_commands.describe(ticker="El código, por ejemplo VOO",
                       cantidad="Cuántas acciones (puede llevar decimales, como 0.5)",
                       precio="Precio por acción, en la moneda en que pagaste",
                       comision="Lo que te cobró el bróker, en esa misma moneda (si no hubo, déjalo vacío)",
                       fecha="DD/MM/AAAA. Si lo dejas vacío, se usa hoy",
                       moneda="¿Pagaste en pesos o en dólares? Si lo dejas vacío, se usa la de /moneda")
@app_commands.autocomplete(ticker=sugerir_tickers)
@app_commands.choices(moneda=[app_commands.Choice(name="Pesos mexicanos (MXN)", value="MXN"),
                             app_commands.Choice(name="Dólares (USD)", value="USD")])
async def comprar(interaction: discord.Interaction, ticker: str, cantidad: float, precio: float,
                  comision: float = 0.0, fecha: Optional[str] = None,
                  moneda: Optional[app_commands.Choice[str]] = None):
    await registrar_movimiento(interaction, "Compra", ticker, cantidad, precio, comision, fecha, moneda)


@bot.tree.command(name="vender", description="Registrar una venta de acciones")
@app_commands.describe(ticker="El código, por ejemplo VOO",
                       cantidad="Cuántas acciones vendiste",
                       precio="Precio por acción que te pagaron, en la moneda en que te pagaron",
                       comision="Lo que te cobró el bróker, en esa misma moneda (si no hubo, déjalo vacío)",
                       fecha="DD/MM/AAAA. Si lo dejas vacío, se usa hoy",
                       moneda="¿Te pagaron en pesos o en dólares? Si lo dejas vacío, se usa la de /moneda")
@app_commands.autocomplete(ticker=sugerir_tickers)
@app_commands.choices(moneda=[app_commands.Choice(name="Pesos mexicanos (MXN)", value="MXN"),
                             app_commands.Choice(name="Dólares (USD)", value="USD")])
async def vender(interaction: discord.Interaction, ticker: str, cantidad: float, precio: float,
                 comision: float = 0.0, fecha: Optional[str] = None,
                 moneda: Optional[app_commands.Choice[str]] = None):
    await registrar_movimiento(interaction, "Venta", ticker, cantidad, precio, comision, fecha, moneda)


def describir_movimiento(numero, fila):
    emoji = "🟢" if fila["Tipo"] == "Compra" else "🔴"
    texto = (f"`#{numero}` {emoji} {fila['Tipo']} · **{fila['Ticker']}** · {fila['Cantidad']:g} × "
             f"{con_moneda(fila['Precio'], fila['Moneda'])} · {fecha_corta(fila['Fecha'])}")
    if fila["Comisión"]:
        texto += f" · comisión {con_moneda(fila['Comisión'], fila['Moneda'])}"
    return texto


@bot.tree.command(name="movimientos", description="Ver tus últimas compras y ventas (con su número)")
@app_commands.describe(cuantos="Cuántos mostrar (los más recientes). Por defecto 10")
async def movimientos(interaction: discord.Interaction, cuantos: app_commands.Range[int, 1, 50] = 10):
    await interaction.response.defer(thinking=True)
    tabla = leer_movimientos()
    if tabla.empty:
        await interaction.followup.send("Todavía no hay movimientos. Usa `/comprar` para registrar el primero.")
        return
    lineas = [f"📒 **Tus movimientos** (los últimos {min(cuantos, len(tabla))} de {len(tabla)})", ""]
    for posicion, fila in tabla.tail(cuantos).iterrows():
        lineas.append(describir_movimiento(posicion + 1, fila))
    lineas.append("-# Para quitar uno, usa `/borrar` con su número.")
    await responder(interaction, "\n".join(lineas))


class Confirmar(discord.ui.View):
    """Dos botones: 'Sí, borrar' y 'Cancelar'. Solo responde a quien usó el comando."""

    def __init__(self, usuario):
        super().__init__(timeout=60)
        self.usuario = usuario
        self.confirmado = None

    async def interaction_check(self, interaction):
        return interaction.user.id == self.usuario.id

    @discord.ui.button(label="Sí, borrar", style=discord.ButtonStyle.danger)
    async def si(self, interaction, boton):
        self.confirmado = True
        await interaction.response.edit_message(view=None)
        self.stop()

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def no(self, interaction, boton):
        self.confirmado = False
        await interaction.response.edit_message(view=None)
        self.stop()


@bot.tree.command(name="borrar", description="Borrar una compra o venta (mira su número con /movimientos)")
@app_commands.describe(numero="El número del movimiento, el que sale como #3 en /movimientos")
async def borrar(interaction: discord.Interaction, numero: int):
    tabla = leer_movimientos()
    if numero < 1 or numero > len(tabla):
        await interaction.response.send_message(f"❌ No existe el movimiento #{numero}. Míralos con `/movimientos`.")
        return
    fila = tabla.iloc[numero - 1]
    vista = Confirmar(interaction.user)
    await interaction.response.send_message(f"¿Seguro que quieres borrar este movimiento?\n"
                                            f"{describir_movimiento(numero, fila)}", view=vista)
    await vista.wait()
    if not vista.confirmado:
        await interaction.followup.send("Cancelado: no borré nada.")
        return

    tabla = leer_movimientos()  # volver a leer por si cambió mientras decidías
    if numero > len(tabla) or not tabla.iloc[numero - 1].equals(fila):
        await interaction.followup.send("❌ Los movimientos cambiaron mientras decidías. Vuelve a intentarlo.")
        return
    guardar_movimientos(tabla.drop(tabla.index[numero - 1]))
    registrar_bot(f"Movimiento borrado: {fila['Tipo']} {fila['Cantidad']:g} {fila['Ticker']}")
    mensaje = "🗑️ Movimiento borrado."
    _, problemas = calcular_cartera(leer_movimientos())
    for problema in problemas:
        mensaje += f"\n⚠️ {problema}"
    await interaction.followup.send(mensaje)


# ================= C. GRÁFICAS =================

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
# Colores de las líneas, comprobados para leerse bien en fondo oscuro y con daltonismo.
COLORES_GRAFICA = {"Precio": "#4c9be8", "Media 50 días": "#d98a1a", "Media 200 días": "#e5484d"}
FONDO, TEXTO, TEXTO_SUAVE, CUADRICULA = "#1e1f22", "#dbdee1", "#949ba4", "#35373c"


def dibujar_grafica(ticker, historial, moneda):
    """Dibuja precio + medias de 50 y 200 días del último año. Devuelve la imagen PNG en memoria."""
    cierres = historial["Close"]
    lineas = {
        "Precio": cierres,
        "Media 50 días": cierres.rolling(50).mean(),
        "Media 200 días": cierres.rolling(200).mean(),
    }
    lineas = {nombre: serie.tail(DIAS_DE_BOLSA_EN_UN_ANO) for nombre, serie in lineas.items()}

    figura, eje = plt.subplots(figsize=(10, 5.2), dpi=120)
    figura.patch.set_facecolor(FONDO)
    eje.set_facecolor(FONDO)
    finales = []  # (valor final, nombre, fecha final) de cada línea, para ponerles nombre
    for nombre, serie in lineas.items():
        eje.plot(serie.index, serie.values, color=COLORES_GRAFICA[nombre], linewidth=2 if nombre == "Precio" else 1.6,
                 label=nombre)
        con_datos = serie.dropna()
        if len(con_datos):
            finales.append((con_datos.iloc[-1], nombre, con_datos.index[-1]))

    # Nombre y valor al final de cada línea, para no depender solo del color.
    # Si dos líneas terminan muy cerca, separamos sus etiquetas para que no se encimen.
    abajo, arriba = eje.get_ylim()
    separacion = (arriba - abajo) * 0.06
    posiciones = []
    for valor, nombre, fecha in sorted(finales):
        y = valor if not posiciones or valor - posiciones[-1] >= separacion else posiciones[-1] + separacion
        posiciones.append(y)
        eje.annotate(f"{nombre} ${valor:,.2f}", (fecha, valor), xytext=(eje.get_xlim()[1], y),
                     textcoords="data", xycoords="data", va="center", fontsize=9, color=TEXTO,
                     annotation_clip=False)

    eje.set_title(f"{ticker} — último año, en {MONEDAS[moneda]} ({moneda})", color=TEXTO, fontsize=14, loc="left", pad=30)
    eje.grid(axis="y", color=CUADRICULA, linewidth=0.8)
    for borde in eje.spines.values():
        borde.set_visible(False)
    eje.tick_params(colors=TEXTO_SUAVE, length=0)
    eje.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda valor, _: f"${valor:,.0f}"))
    eje.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    eje.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda valor, _: f"{MESES[mdates.num2date(valor).month - 1]} {mdates.num2date(valor):%y}"))
    # La leyenda va encima de la gráfica (fuera del dibujo), así nunca tapa las líneas
    eje.legend(loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, labelcolor=TEXTO, fontsize=9, ncols=3,
               borderaxespad=0.2)
    eje.margins(x=0.01)
    figura.subplots_adjust(right=0.80)  # espacio a la derecha para los nombres de las líneas

    imagen = io.BytesIO()
    figura.savefig(imagen, format="png", facecolor=FONDO)
    plt.close(figura)  # liberar memoria
    imagen.seek(0)
    return imagen


@bot.tree.command(name="grafica", description="Gráfica del último año con las medias de 50 y 200 días")
@app_commands.describe(ticker="El código del ticker, por ejemplo VOO")
@app_commands.autocomplete(ticker=sugerir_tickers)
async def grafica(interaction: discord.Interaction, ticker: str):
    await interaction.response.defer(thinking=True)
    ticker = ticker.strip().upper()
    historiales, moneda = await asyncio.to_thread(descargar_en_moneda, [ticker])
    if ticker not in historiales:
        await interaction.followup.send(no_encontrado(ticker))
        return
    historial = historiales[ticker]
    imagen = await asyncio.to_thread(dibujar_grafica, ticker, historial, moneda)
    texto = [f"📈 **{ticker}** — {con_moneda(historial['Close'].iloc[-1], moneda)}"]
    tendencia = frase_tendencia(historial, moneda)
    if tendencia:
        texto.append(tendencia + ".")
    texto.append("-# 🔵 Precio · 🟠 Media de 50 días (últimos meses) · 🔴 Media de 200 días (último año). "
                 "Más info con `/aprender medias`.")
    await interaction.followup.send("\n".join(texto), file=discord.File(imagen, filename=f"{ticker}.png"))


# ================= D. TU LISTA DE TICKERS =================

@bot.tree.command(name="lista", description="Ver tu lista de tickers (los que sigue el resumen diario)")
async def lista(interaction: discord.Interaction):
    tickers = leer_tickers()
    _, mis_acciones = cartera_actual()
    lineas = ["📋 **Tu lista de tickers**"]
    lineas += [f"• {t}" + (" (tienes acciones)" if t in mis_acciones else "") for t in tickers] or ["(vacía)"]
    fuera = [t for t in mis_acciones if t not in tickers]
    if fuera:
        lineas.append(f"\nTambién vigilo lo que tienes aunque no esté en la lista: {', '.join(fuera)}")
    lineas.append("-# Añade con `/agregar` y quita con `/quitar`.")
    await interaction.response.send_message("\n".join(lineas))


@bot.tree.command(name="agregar", description="Añadir un ticker a tu lista")
@app_commands.describe(ticker="El código, por ejemplo AMZN")
async def agregar(interaction: discord.Interaction, ticker: str):
    await interaction.response.defer(thinking=True)
    ticker = ticker.strip().upper()
    if ticker in leer_tickers():
        await interaction.followup.send(f"**{ticker}** ya está en tu lista.")
        return
    historiales, moneda = await asyncio.to_thread(descargar_en_moneda, [ticker])  # comprobar que existe
    if ticker not in historiales:
        await interaction.followup.send(no_encontrado(ticker))
        return
    historial = historiales[ticker]
    agregar_ticker(ticker)
    registrar_bot(f"Ticker añadido: {ticker}")
    await interaction.followup.send(f"✅ Añadí **{ticker}** ({con_moneda(historial['Close'].iloc[-1], moneda)}) a tu lista. "
                                    "Saldrá en la página, en `/resumen` y en el resumen diario.")


@bot.tree.command(name="quitar", description="Quitar un ticker de tu lista")
@app_commands.describe(ticker="El código que quieres quitar")
@app_commands.autocomplete(ticker=sugerir_tickers)
async def quitar(interaction: discord.Interaction, ticker: str):
    ticker = ticker.strip().upper()
    if not quitar_ticker(ticker):
        await interaction.response.send_message(f"**{ticker}** no está en tu lista. Mírala con `/lista`.")
        return
    registrar_bot(f"Ticker quitado: {ticker}")
    _, mis_acciones = cartera_actual()
    extra = (f"\n-# Como tienes acciones de {ticker}, los avisos lo seguirán vigilando igual."
             if ticker in mis_acciones else "")
    await interaction.response.send_message(f"🗑️ Quité **{ticker}** de tu lista.{extra}")


# ================= MONEDA =================

@bot.tree.command(name="moneda", description="Ver todo en pesos mexicanos o en dólares")
@app_commands.describe(moneda="¿En qué moneda quieres ver los precios? Si lo dejas vacío, te digo la actual")
@app_commands.choices(moneda=[app_commands.Choice(name="Pesos mexicanos (MXN)", value="MXN"),
                             app_commands.Choice(name="Dólares (USD)", value="USD")])
async def cambiar_moneda(interaction: discord.Interaction, moneda: Optional[app_commands.Choice[str]] = None):
    try:
        cambio = f"\n-# Tipo de cambio de hoy: 1 USD = ${tipo_de_cambio_hoy():,.2f} MXN."
    except Exception:
        cambio = ""
    if moneda is None:
        actual = leer_moneda()
        await interaction.response.send_message(f"💱 Ahora mismo ves todo en **{MONEDAS[actual]} ({actual})**. "
                                                f"Para cambiarlo, usa `/moneda` y elige otra.{cambio}")
        return
    guardar_moneda(moneda.value)
    registrar_bot(f"Moneda cambiada a {moneda.value}")
    await interaction.response.send_message(
        f"💱 Listo: desde ahora verás todo en **{MONEDAS[moneda.value]} ({moneda.value})**: el bot, la página "
        f"y los avisos.{cambio}")


# ================= INFORMACIÓN =================

@bot.tree.command(name="aprender", description="Explicaciones cortas sobre inversiones y sobre lo que muestra el bot")
@app_commands.describe(tema="¿Sobre qué quieres aprender?")
@app_commands.choices(tema=[app_commands.Choice(name=titulo[:100], value=clave)
                            for clave, (titulo, _) in TEMAS.items()])
async def aprender(interaction: discord.Interaction, tema: app_commands.Choice[str]):
    titulo, texto = TEMAS[tema.value]
    tarjeta = discord.Embed(title=titulo, description=texto.strip(), color=COLOR_DEL_BOT)
    tarjeta.set_footer(text="Información general para aprender, no una recomendación personal.")
    await interaction.response.send_message(embed=tarjeta)


@bot.tree.command(name="ayuda", description="Qué puede hacer este bot")
async def ayuda(interaction: discord.Interaction):
    tarjeta = discord.Embed(title="🤖 Comandos de Mis inversiones", color=COLOR_DEL_BOT,
                            description="Los avisos automáticos y el resumen diario llegan solos a sus canales. "
                                        "Estos comandos son para preguntar cuando quieras.")
    tarjeta.add_field(name="🔎 Consultar", inline=False, value=(
        "`/precio` — precio y datos de un ticker\n"
        "`/resumen` — toda tu lista, ahora mismo\n"
        "`/cartera` — cuánto valen tus acciones y cuánto ganas"))
    tarjeta.add_field(name="📝 Registrar", inline=False, value=(
        "`/comprar` · `/vender` — registrar una compra o una venta\n"
        "`/movimientos` — ver tus compras y ventas con su número\n"
        "`/borrar` — quitar un movimiento (pide confirmación)"))
    tarjeta.add_field(name="📈 Gráficas", inline=False, value="`/grafica` — precio y medias móviles del último año")
    tarjeta.add_field(name="📋 Tu lista", inline=False, value="`/lista` · `/agregar` · `/quitar`")
    tarjeta.add_field(name="💱 Moneda", inline=False, value="`/moneda` — ver todo en pesos (MXN) o en dólares (USD)")
    tarjeta.add_field(name="📚 Aprender", inline=False, value=(
        "`/aprender` — qué es cada cosa: acciones, ETFs, medias móviles, ganancias, riesgos...\n"
        "Empieza por **📌 Lo básico antes de invertir**."))
    tarjeta.set_footer(text="Los datos vienen de Yahoo Finance y pueden tener unos minutos de retraso.")
    await interaction.response.send_message(embed=tarjeta)


# ---------- Errores ----------

@bot.tree.error
async def al_fallar(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure):
        return  # ya se respondió en interaction_check (no es el dueño)
    registrar_bot(f"Error en /{interaction.command.name if interaction.command else '?'}: {error}")
    mensaje = "😵 Algo falló al hacer eso. Prueba de nuevo en un rato; el detalle quedó en avisos.log."
    if interaction.response.is_done():
        await interaction.followup.send(mensaje)
    else:
        await interaction.response.send_message(mensaje)


# ---------- Arrancar ----------

def iniciar_bot():
    """Lo que main.py pone a correr en segundo plano."""
    # Esperar a que exista bot_token.txt: se revisa cada minuto, así no hace falta reiniciar al crearlo.
    avisado = False
    while not (leer_archivo(ARCHIVO_TOKEN) or "").strip():
        if not avisado:
            registrar_bot(f"Falta el archivo {ARCHIVO_TOKEN}. Lo reviso cada minuto: en cuanto lo crees, me conecto.")
            avisado = True
        time.sleep(60)
    token = leer_archivo(ARCHIVO_TOKEN).strip()
    registrar_bot("Encontré el token. Conectando con Discord...")
    try:
        asyncio.run(bot.start(token))
    except discord.LoginFailure:
        registrar_bot(f"El token de {ARCHIVO_TOKEN} no es válido. Cópialo otra vez del Portal de Desarrolladores.")
    except Exception as error:
        registrar_bot(f"El bot se detuvo por un error: {error}")
