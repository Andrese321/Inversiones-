# guia.py
# Los textos del comando /aprender del bot: explicaciones cortas sobre inversiones.
# Cada tema tiene: clave (lo que eliges en Discord) -> (título, texto).
# Es información general para aprender, no una recomendación personal.

TEMAS = {
    "basico": ("📌 Lo básico antes de invertir", """
**1. Primero un fondo de emergencia.** Ten guardados de 3 a 6 meses de gastos en un lugar seguro y fácil de sacar. Así nunca tendrás que vender tus inversiones en un mal momento.
**2. Invierte solo dinero que no vayas a necesitar en al menos 5 años.** A corto plazo los precios suben y bajan mucho.
**3. No pongas todos los huevos en la misma canasta.** Repartir el dinero (diversificar) reduce el riesgo. Los ETFs amplios, como VOO, ya lo hacen por ti.
**4. Piensa en años, no en días.** Lo que más ayuda es la constancia y la paciencia, no adivinar el mejor momento.
**5. Cuidado con las comisiones:** pequeñas cantidades, repetidas durante años, suman mucho.
**6. Desconfía de las promesas de dinero rápido y seguro.** En inversiones, más ganancia posible siempre viene con más riesgo.
**7. Empieza con poco** mientras aprendes cómo se siente ver tu dinero subir y bajar.
-# Esto es información general para aprender, no una recomendación personal.
"""),

    "accion": ("🏢 ¿Qué es una acción?", """
Una **acción** es un pedacito de una empresa. Si compras una acción de Apple, eres dueño de una parte (muy pequeña) de Apple.

**¿Cómo se gana dinero con una acción?**
• **Si el precio sube:** la vendes más cara de lo que la compraste.
• **Dividendos:** algunas empresas reparten parte de sus ganancias a sus accionistas (usa `/aprender dividendos`).

**¿Por qué cambia su precio?** Por lo que la gente cree que vale la empresa: sus ganancias, sus planes, noticias, la economía... Cada día hay gente comprando y vendiendo, y el precio es lo que se paga en ese momento.

**El riesgo:** una empresa concreta puede ir mal durante años o incluso quebrar. Por eso muchos principiantes empiezan con ETFs, que reparten el dinero entre muchas empresas.
"""),

    "etf": ("🧺 ¿Qué es un ETF?", """
Un **ETF** es un fondo que compra **muchas acciones a la vez**, y tú lo compras y vendes como si fuera una sola acción.

**Ejemplos:**
• **VOO:** un poquito de las **500 empresas más grandes de EE. UU.** (el índice S&P 500).
• **QQQ:** las **100 empresas más grandes del Nasdaq**, con mucho peso en tecnología.

**Ventajas:**
• **Diversificación automática:** si una empresa va mal, es solo una pequeña parte del total.
• **Comisiones bajas:** los ETFs grandes cobran muy poco al año (por ejemplo, alrededor de 0.03 % en VOO).
• **Fáciles de entender** y de comprar.

**Ojo:** un ETF diversificado también baja cuando baja todo el mercado. Reduce el riesgo, pero no lo elimina.
"""),

    "ticker": ("🔤 ¿Qué es un ticker?", """
Un **ticker** es el código corto que identifica una acción o un ETF en la bolsa. Es como su "apodo" oficial.

**Ejemplos:** Apple = `AAPL` · Microsoft = `MSFT` · Tesla = `TSLA` · ETF del S&P 500 = `VOO`

**¿Dónde lo encuentro?**
• En la app de tu bróker, junto al nombre de cada acción.
• En **finance.yahoo.com**: escribe el nombre de la empresa en el buscador. Ese código es justo el que usa este bot, porque los datos vienen de Yahoo Finance.

**Bolsas de otros países** llevan un sufijo. Por ejemplo, en la bolsa de México: `WALMEX.MX`.
"""),

    "pesos": ("💱 Pesos, dólares y fracciones", """
Las acciones y ETFs de EE. UU. cotizan en **dólares**. Desde México normalmente se compran **en pesos** (por ejemplo, a través del SIC, el Sistema Internacional de Cotizaciones): el precio en pesos es más o menos el precio en dólares × el **tipo de cambio** (cuántos pesos vale 1 dólar).

**Fracciones:** muchos brókeres permiten comprar **pedacitos** de una acción. Con $500 pesos puedes tener, por ejemplo, 0.04 de VOO, y ganas o pierdes en la misma proporción. No necesitas una acción entera para empezar. Revisa si tu bróker lo permite.

**El tipo de cambio también mueve tu dinero.** Si inviertes pesos en algo que cotiza en dólares:
• Si el **dólar sube** frente al peso, tu inversión vale **más pesos**, aunque la acción no se mueva.
• Si el **peso se fortalece**, vale **menos pesos**.
A esto se le llama **riesgo cambiario**.

**En este bot:** con `/moneda` eliges ver todo en pesos o en dólares. En pesos, cada día se convierte con el tipo de cambio de ese día, así que los % y tus ganancias ya incluyen el efecto del tipo de cambio. Al registrar una compra eliges en qué moneda pagaste, y el tipo de cambio de ese día se guarda solo.
"""),

    "broker": ("📱 ¿Qué es un bróker y cómo se compra o vende?", """
Un **bróker** es la empresa (normalmente una app) que te permite comprar y vender acciones. Tú no compras directamente en la bolsa: el bróker lo hace por ti.

**Para comprar o vender:**
1. Eliges el ticker y pulsas **Comprar** o **Vender**.
2. Eliges cuántas acciones (muchos brókeres permiten fracciones, como 0.5).
3. Eliges el **tipo de orden**:
• **A mercado:** se hace ya, al precio que haya en ese momento. Lo más sencillo.
• **Limitada:** pones un precio máximo (al comprar) o mínimo (al vender). Si nadie acepta ese precio, no se hace.

**Antes de elegir bróker revisa:** que esté regulado en tu país, sus comisiones y si permite comprar fracciones.

Cuando compres o vendas, regístralo con `/comprar` o `/vender` para que el bot calcule tus ganancias.
"""),

    "horario": ("🕐 Horario de la bolsa", """
La bolsa de EE. UU. (NYSE y Nasdaq) abre de **lunes a viernes de 9:30 a. m. a 4:00 p. m. de Nueva York**.
En hora de **Ciudad Juárez**: **de 7:30 a. m. a 2:00 p. m.**

**Fines de semana y festivos de EE. UU.** está cerrada. Algunos días (como el viernes después de Acción de Gracias) cierra temprano.

**¿Y si compro fuera de horario?** Normalmente la orden se guarda y se ejecuta cuando la bolsa vuelve a abrir, al precio de ese momento (que puede ser distinto del que viste). Por eso fuera de horario conviene usar una **orden limitada**. Algunos brókeres tienen horario extendido, con menos gente operando.

**En este bot:** fuera de horario los precios no cambian; ves el último cierre. El resumen diario llega a las 2:30 p. m., cuando ya están los precios finales del día.
"""),

    "ganancia": ("💵 Ganancia en papel y ganancia realizada", """
**Ganancia** = lo que vale ahora (o lo que te pagaron) − lo que te costó.

**Ganancia en papel (no realizada):** la que ves mientras **no has vendido**. Puede subir, bajar o desaparecer mañana. Todavía no es dinero en tu bolsillo.

**Ganancia realizada:** la que tienes **cuando vendes**. En ese momento se vuelve dinero de verdad (y es la que normalmente paga impuestos).

**Ejemplo:** compras 2 acciones a $100 (pagas $200). Hoy valen $120 cada una ($240).
• Ganancia en papel: $240 − $200 = **$40** (+20 %).
• Si vendes las 2 a $120, esos $40 pasan a ser **ganancia realizada**.

Con las pérdidas es igual: **solo pierdes de verdad si vendes**. Si no vendes y el precio se recupera, la pérdida desaparece. Por eso vender por miedo en una caída es un error tan común.
"""),

    "promedio": ("⚖️ Precio promedio", """
Si compras el mismo ticker varias veces a precios distintos, tu **precio promedio** es lo que te costó, en promedio, cada acción.

**Ejemplo:**
• Compras 2 VOO a $100 = $200
• Compras 1 VOO a $150 = $150
• Total: **3 acciones por $350** → precio promedio = $350 ÷ 3 = **$116.67**

**Al vender**, el bot usa ese precio promedio para calcular tu ganancia. Si vendes 1 VOO a $130:
• Ganancia = $130 − $116.67 = **$13.33**
• Te quedan 2 acciones, que siguen con precio promedio de $116.67.

Para impuestos, algunos brókeres usan otros métodos, así que la cifra puede no coincidir exacta. Para eso, manda siempre lo que diga tu bróker.
"""),

    "medias": ("📈 Medias móviles (50 y 200 días)", """
Una **media móvil** es el **promedio de los últimos N precios de cierre**, recalculado cada día. Sirve para **suavizar** los saltos diarios y ver mejor hacia dónde se ha movido el precio.

• **Media de 50 días** (naranja en las gráficas): cómo le ha ido en los **últimos meses**.
• **Media de 200 días** (roja): cómo le ha ido en el **último año, más o menos**.

**Cómo se suele leer:**
• Precio **por encima** de la media de 200 → en los últimos meses ha venido subiendo.
• Precio **por debajo** → ha venido bajando.
• **Cruce dorado ✨:** la media de 50 pasa por encima de la de 200. Mucha gente lo ve como señal positiva.
• **Cruce de la muerte 💀:** la de 50 pasa por debajo de la de 200. Se ve como señal negativa.

**Importante:** describen el pasado. **No predicen** lo que va a pasar (usa `/aprender tendencia`).
"""),

    "maximo": ("🏔️ Máximo de 52 semanas, corrección y mercado bajista", """
El **máximo de 52 semanas** es el precio más alto que tuvo un ticker en el **último año** (52 semanas = 1 año).

**"Del máximo"** o **"distancia al máximo"** dice cuánto está el precio de hoy por debajo de ese punto más alto.
**Ejemplo:** máximo del año $762.86, precio de hoy $650.99 → está **14.66 % por debajo**.

**Cómo leerlo:**
• **Cerca de 0 %:** está en su mejor momento del año.
• **−10 % o más:** se le llama **corrección**.
• **−20 % o más:** se le llama **mercado bajista**.

**No es señal de compra ni de venta.** Que esté lejos de su máximo no significa que vaya a subir ("está barato") ni que vaya a seguir bajando.
"""),

    "tendencia": ("🧭 ¿La tendencia predice el futuro?", """
**No.** Cuando el bot dice "en los últimos meses ha venido subiendo", describe **lo que ya pasó**, como el retrovisor de un coche: te muestra el camino recorrido, no la curva que viene.

**¿Sirve para saber si seguirá subiendo o bajando?** Solo un poco:
• **A veces las tendencias continúan** un tiempo (hay estudios que lo muestran), pero es un efecto **débil** y falla muchas veces.
• **A veces se dan la vuelta de golpe** por una noticia.
• **Nadie puede predecir los precios con seguridad.** Si alguien dice que sabe a dónde va un precio, desconfía.

**¿Para qué sirve entonces?** Para tener **contexto**: no es lo mismo que algo baje −2 % un día después de meses subiendo que después de meses bajando. Te ayuda a no asustarte ni emocionarte por un solo día.
"""),

    "volatilidad": ("🎢 ¿Por qué suben y bajan los precios?", """
Los precios cambian cada segundo porque cambian las **expectativas** de la gente sobre cuánto valen las empresas: resultados, noticias, tasas de interés, la economía, el miedo o el optimismo general.

**¿Cuánto es "normal"?**
• Para un ETF amplio como **VOO**, la mayoría de los días se mueve menos de ±1 %. Un **±2 %** en un día ya es un día movido, y **±4 %** es raro.
• Las **acciones individuales** se mueven más, porque dependen de una sola empresa.

**Caídas grandes pasan.** Históricamente, el mercado de EE. UU. ha tenido caídas de −20 % o más cada varios años, y con el tiempo se ha recuperado. Eso es historia, **no una garantía**.

**Lo que más ayuda:** no tomar decisiones con prisa por un solo día. Los avisos de este bot son para que estés informado, no para que actúes de inmediato.
"""),

    "diversificacion": ("🧩 Diversificación", """
**Diversificar** es repartir tu dinero entre muchas inversiones distintas, para que si una va mal, no arrastre todo.

**Ejemplo:** si pones todo en una sola empresa y le va mal, pierdes mucho. Si lo repartes entre 500 empresas (como con VOO) y a una le va mal, casi no lo notas.

**Formas de diversificar:**
• **ETFs amplios** (VOO, o fondos de todo el mercado): la forma más sencilla.
• **Distintos sectores:** tecnología, salud, consumo, energía...
• **Distintos países.**
• **Distintos tipos de inversión:** acciones, bonos, efectivo.

**Ojo:** tener VOO y QQQ juntos no diversifica tanto como parece, porque comparten muchas de las mismas empresas grandes (Apple, Microsoft...).
"""),

    "compuesto": ("🌱 Interés compuesto", """
El **interés compuesto** es cuando tus ganancias generan, a su vez, más ganancias. Con el tiempo, el efecto crece como una bola de nieve.

**Ejemplo (con números inventados):**
• Inviertes **$100 al mes durante 20 años** → pones en total **$24,000**.
• Si creciera un **7 % al año en promedio**, al final tendrías unos **$52,000**.
• Más de la mitad la habrían generado las propias ganancias.

**Lo que más importa:**
• **El tiempo:** cuanto antes empieces, más años tiene para crecer.
• **La constancia:** aportar cada mes, aunque sea poco.
• **No sacarlo antes de tiempo.**

Ese 7 % es solo un ejemplo: en la realidad hay años de +20 % y años de −20 %, y lo que pasó antes no garantiza lo que pasará.
"""),

    "cada_mes": ("📅 Invertir lo mismo cada mes", """
Una estrategia muy usada por principiantes: **invertir una cantidad fija cada mes** (por ejemplo, $50) en un ETF amplio, **sin importar si el precio está alto o bajo**. Se le suele llamar "promedio de costo" (en inglés, *dollar-cost averaging*).

**Por qué ayuda:**
• **No tienes que adivinar el mejor momento**, algo que ni los expertos logran de forma constante.
• Cuando el precio está **bajo**, tus $50 compran **más** acciones; cuando está **alto**, compran menos.
• Convierte invertir en un **hábito**, como pagar una cuenta.
• Evita la tentación de comprar por emoción o vender por miedo.

**Con este bot:** registra cada compra con `/comprar` y mira con `/cartera` cómo crece con el tiempo.
"""),

    "dividendos": ("💰 Dividendos", """
Un **dividendo** es una parte de las ganancias que algunas empresas **reparten a sus accionistas**, normalmente cada 3 meses.

**Ejemplo:** si una empresa paga $1 por acción al año y tienes 10 acciones, recibes $10 al año (repartidos en varios pagos).

**Datos útiles:**
• No todas las empresas pagan dividendos. Muchas prefieren usar sus ganancias para crecer.
• Los **ETFs** también reparten los dividendos de las empresas que tienen. VOO, por ejemplo, paga cada 3 meses.
• Muchos brókeres permiten **reinvertirlos automáticamente**, lo que aprovecha el interés compuesto (`/aprender compuesto`).
• Los dividendos normalmente **pagan impuestos**.

**Nota:** este bot todavía no registra dividendos; solo compras y ventas.
"""),

    "riesgos": ("⚠️ Errores comunes de principiantes", """
**1. Vender por miedo cuando todo cae.** Así una bajada temporal se vuelve una pérdida real.
**2. Comprar por emoción** porque algo "está de moda" o subió mucho (en inglés, FOMO: miedo a quedarse fuera).
**3. Intentar adivinar el mejor momento** para comprar o vender. Hasta los profesionales fallan mucho.
**4. Poner todo en una sola acción.** Si a esa empresa le va mal, pierdes mucho.
**5. Invertir dinero que vas a necesitar pronto.**
**6. Revisar el precio a cada rato.** Genera ansiedad y decisiones impulsivas.
**7. Creer en promesas de ganancias rápidas y seguras**, "cursos para vivir de la bolsa" o grupos de "señales". Casi siempre son estafas o el que gana es el que vende el curso.
**8. Olvidar las comisiones e impuestos.**
"""),

    "impuestos": ("🧾 Comisiones e impuestos", """
**Comisiones:**
• Algunos brókeres cobran por cada compra o venta; otros no.
• Los **ETFs** cobran una pequeña comisión anual, ya incluida en su precio (en VOO, alrededor de 0.03 % al año).
• Registra las comisiones en `/comprar` o `/vender` (opción *comision*) para que tus ganancias sean exactas.

**Impuestos:**
• Normalmente se pagan impuestos por la **ganancia realizada** (cuando vendes con ganancia) y por los **dividendos**.
• Las reglas **dependen de tu país** y del tipo de bróker. Revísalas antes de tu primera venta; tu bróker suele dar un resumen anual que te ayuda.
• El cálculo de ganancia de este bot es para que **entiendas** tus números. Para tus impuestos, guíate siempre por lo que diga tu bróker o un contador.
"""),
}
