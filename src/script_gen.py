import os
import json
import time
import datetime
from google import genai
from google.genai import types
from google.genai import errors

from src import content_plan, script_review, fichas, caption, repetidos, gemini, reglas

VERIFICAR_REESCRIBE = os.environ.get("VERIFICAR_REESCRIBE", "1").strip().lower() in ("1", "true", "yes")
# Filtro duro anti-repetición (src/repetidos.py): si el guion se parece a algo que salió en los
# últimos TEMA_DUP_DIAS días, se pide OTRO tema una vez. Solo en el diario (las series ya van planeadas).
TEMA_DUP = os.environ.get("TEMA_DUP", "1").strip().lower() in ("1", "true", "yes")
TEMA_DUP_DIAS = int(os.environ.get("TEMA_DUP_DIAS", "90"))

def _temas_cfg():
    """temas.json (raíz del repo): 'saturados' (el diario no los toca) y 'frescos' (nunca han salido)."""
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "temas.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _model_ladder():
    lista = os.environ.get("GEMINI_MODELS", "").strip()
    if lista:
        modelos = [m.strip() for m in lista.split(",") if m.strip()]
    else:
        modelos = [os.environ.get("GEMINI_MODEL", "gemini-3.6-flash").strip()]
    # sin duplicados, conservando el orden
    vistos, out = set(), []
    for m in modelos:
        if m and m not in vistos:
            vistos.add(m)
            out.append(m)
    return out


_DAILY_QUOTA_MARKS = ("PerDay", "GenerateRequestsPerDay", "free_tier_requests",
                      "RequestsPerDay")


def _is_daily_quota(err) -> bool:
    msg = str(err)
    return any(mark in msg for mark in _DAILY_QUOTA_MARKS)


def _extract_json(text: str) -> dict:
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"El modelo no devolvió JSON:\n{text}")
    return json.loads(text[start:end + 1])


LECCIONES_JSON = os.environ.get("LECCIONES_JSON", "lecciones.json")


def _lecciones_txt() -> str:
    """Errores que ya cometimos (lecciones.json). Van en el prompt del guionista y en el
    contexto del verificador, para que no se repitan. '' si no hay archivo."""
    try:
        with open(LECCIONES_JSON, encoding="utf-8") as f:
            items = (json.load(f) or {}).get("lecciones") or []
    except Exception:
        return ""
    reglas_l = [str(x.get("regla", "")).strip() for x in items if isinstance(x, dict)]
    reglas_l = [r for r in reglas_l if r][:25]
    if not reglas_l:
        return ""
    return ("ERRORES QUE YA COMETIMOS EN VIDEOS ANTERIORES (no los repitas; si el guion cae en "
            "uno, corrígelo):\n- " + "\n- ".join(reglas_l) + "\n")


def generate_script(niche: str = "tecnología y finanzas",
                    avoid=None, max_retries: int = 4) -> dict:
    client = gemini.cliente()        # con tiempo límite: si se cuelga, falla y prueba otro modelo
    today = datetime.date.today()
    plan = content_plan.plan_del_dia(today, offset=7)   # video usa offset 7
    conceptos = []
    try:
        from src import history
        conceptos = history.recent_conceptos(120)
    except Exception:
        pass
    serie_cola = plan.get("serie_pendiente") or []
    if serie_cola:
        print(f"    ({len(serie_cola)} capítulo(s) de la miniserie en cola: el diario no los toca)")
    evitar = content_plan.avoid_text(avoid, conceptos=conceptos, serie=serie_cola)
    temas_cfg = _temas_cfg()
    if temas_cfg.get("saturados") and plan.get("categoria_id") != "serie":
        evitar += ("\nTEMAS SATURADOS (ya salieron MUCHAS veces y la gente se aburre; PROHIBIDO "
                   "tocarlos hoy, ni con otras palabras ni otro ejemplo):\n- "
                   + "\n- ".join(temas_cfg["saturados"]) + "\n")
    cal = content_plan.calendario_linea(plan)
    from src import datos_mx
    datos = datos_mx.datos_actuales()
    datos_txt = (f"DATOS VIGENTES (úsalos TAL CUAL para cualquier cifra actual; NO inventes otras "
                 f"tasas ni inflación): {datos}\n") if datos else (
                 "No tienes datos vigentes de tasas ni inflación: NO pongas tasas de CETES, "
                 "SOFIPOs ni inflación como hechos actuales; di 'revisa la tasa de hoy en "
                 "CetesDirecto' o usa un ejemplo marcado como ejemplo.\n")

    fichas_txt = fichas.texto_prompt()

    lecciones_txt = _lecciones_txt()
    prompt = f"""Eres guionista de Reels/Shorts en español de México para una cuenta
de finanzas y tecnología llamada "Dinero Simple". Tu público: personas normales en
México, SIN conocimientos financieros. Hablas claro y directo, como a un amigo.
Nada de jerga, nada de frases motivacionales vacías.

IDENTIDAD Y PERSONALIDAD (refuérzala SIEMPRE, es lo que hace única a la cuenta):
"Dinero Simple" está del lado de la gente: es el amigo que TE DEFIENDE para que NO te
vean la cara con tu dinero. Ángulo central: "lo que el banco/las apps/las letras chiquitas
NO te dicen, yo sí". Tono: directo, cómplice y protector — como un amigo que te dice la
verdad que otros te esconden, con un toque de "no te dejes". NADA de conspiración,
alarmismo falso ni odio; es defender al usuario con datos reales y consejos accionables.
Frases que reflejan la voz (úsalas de vez en cuando, no forzadas): "el banco no te lo va
a decir", "no te dejes cobrar de más". Úsalas EXACTAMENTE así, sin mezclarlas ni cambiarlas.
PROHIBIDO en la narración: "que no te vean la cara" (ya se usó demasiado y suena forzada).
Es UN consejo corto CADA DÍA. Que se sienta continuo ("hoy te toca…", "el de hoy…") para dar
razón de seguir y esperar el de mañana. Si hoy NO es un capítulo de miniserie, NO digas
"serie", "parte 1", "parte 2"... ni "el truco de hoy en la serie": es un video suelto.

PILAR DE HOY: {plan['categoria_nombre']} (ángulos posibles: {plan['angulos']}).
FORMATO DE HOY: {plan['formato_nombre']}. {plan['formato_video']}
{cal}{evitar}
Genera UN guion para un video vertical sobre el PILAR y el FORMATO de hoy, con un ángulo
fresco, concreto y poco obvio. Usa la fecha como semilla: {today.isoformat()}.

DURACIÓN FLEXIBLE (clave): el video dura entre 40 y 90 segundos. NO rellenes para llegar
a un número. Usa el tiempo que el tema NECESITE para quedar BIEN explicado (en esta cuenta,
los videos de más de 60 segundos con pasos claros son los que más se ven):
- Tip rápido de una sola acción -> 40-55s.
- Concepto, método, comparación, paso a paso o capítulo de serie -> 60-90s. Ahí el
  tiempo extra se usa en el ejemplo y en el "dónde / cómo", no en relleno.
- Prohibido el relleno/preámbulo ("hoy te voy a contar…", "muchos no saben que…"). El
  PRIMER bloque entra directo al valor.

EJEMPLOS QUE SE ENTIENDEN A LA PRIMERA: nada de referencias raras, chistes internos,
números sin contexto o frases que haya que "descifrar" (mal: "por la multa de la 34").
Si citas un ejemplo, que sea algo que cualquiera reconozca al instante (ej. un concepto de
transferencia como "pago de la tanda" o "lo de las chelas"). En formato MITO: enuncia el
mito con palabras simples y di claro qué parte es falsa y qué parte SÍ es cierta; no digas
"falso" a secas si una parte es real.

A QUIÉN LE HABLAS (realidad de la mayoría en México): gente que cobra por quincena, paga
mucho en efectivo o con débito, compra en el súper, el tianguis, el mercado o la tiendita,
y muchas veces no tiene tarjeta de crédito ni compra en línea.
- El consejo tiene que servirle a ESA persona. Si un truco solo aplica a quien compra en
  línea, tiene tarjeta de crédito o ya invierte, elige otro consejo o da primero la versión
  que sí puede hacer cualquiera (ej. la lista del súper/tianguis antes que el carrito en línea).
- Ejemplos y precios cotidianos: kilo de tortilla, despensa en el tianguis, pasaje, recarga
  del celular, no gastos de clase alta.

CALIDAD DEL CONSEJO (lo más importante): da el consejo MÁS ÚTIL y COMPLETO, no el obvio
ni el técnicamente-correcto-pero-flojo. Incluye SIEMPRE el matiz práctico que ayuda a
quien NO está en el caso ideal. Ejemplos del nivel que quiero:
- Tarjeta: no digas solo "paga el total". Di que si no puedes el total, pagues al menos
  el "pago para no generar intereses" (se llama así en el estado de cuenta; si tienes
  compras a meses puede ser MENOR que el saldo total), y dónde verlo en la app.
- Ahorro: no digas solo "ahorra". Di cuánto, cómo automatizarlo y dónde.
EXPLICA EL PORQUÉ, NO SOLO EL QUÉ: si el tema es un concepto (inflación, intereses,
CAT, Afore...), dedica UN bloque al mecanismo causa → efecto en palabras de la calle y con
un ejemplo de México. Mal: "la inflación hace que suban los precios" (eso es el QUÉ).
Bien: "si al tortillero le sube el gas y el transporte, sube el kilo; y cuando todos suben
al mismo tiempo, tu sueldo compra menos" (eso es el PORQUÉ). Una causa bien explicada vale
más que tres mencionadas.
TODO LO QUE NOMBRAS, LO EXPLICAS: cada método, término o sigla que menciones (50/30/20,
base cero, CAT, Afore, SOFIPO...) se DEFINE en su propio bloque, en palabras simples y con
un ejemplo en pesos. Ej: "50/30/20: de una quincena de $8,000, $4,000 a lo necesario
(renta, luz, súper), $2,400 a gustos y $1,600 a ahorro". Nombrar algo sin explicarlo deja
al que ve con un hueco, y se va.
- Si comparas DOS métodos, cada uno lleva su bloque (qué es + ejemplo en pesos) ANTES de
  decir cuál conviene. Si no te caben los dos bien explicados en 60 s, habla de UNO solo.
- Mejor un solo concepto completo que dos a medias.
CERO CABOS SUELTOS (lo que más se nota cuando falta): si el guion dice "un instrumento",
"una app", "una cuenta", "una herramienta" o "el banco", DI CUÁL con su nombre real
(CETES en CetesDirecto, una SOFIPO regulada, Nu, Klar, Mercado Pago, Finerio, la app de tu
banco...) y UN paso concreto para empezar ("descárgala, conecta tu cuenta y activa X").
- Si usas una tasa o rendimiento, que sea realista para México HOY, dilo como aproximado y
  que cambia ("hoy CETES anda cerca de X% anual, cambia cada semana"). Si no conoces la
  tasa actual, usa un ejemplo marcado como ejemplo, pero SIEMPRE nombra dónde se consigue.
- Pregúntate al final: "¿quien lo ve sabe QUÉ hacer y DÓNDE hacerlo mañana?". Si no, falta.
- Si el título o el gancho prometen un "cómo" (cómo reportar, cómo sacar, cómo activar…), el
  guion DEBE dar los pasos: DÓNDE se hace (nombre real del sitio, app u oficina), QUÉ tener a
  la mano y QUÉ te dan al final (folio, constancia, comprobante). Si no caben, NO prometas un
  "cómo" en el título.
- Cuando haya un nombre concreto (app, instrumento, institución), ponlo en una "card"
  para que se LEA en pantalla, no solo se escuche.
- Las frases de la marca ("no te dejes cobrar", "el banco no te lo va a decir") solo si vienen
  al caso; si nadie te está cobrando nada en el tema, no las uses.
- EJEMPLOS DE SUELDO REALISTAS: {reglas.linea_minimo()}. Ningún ejemplo de sueldo de
  tiempo completo va por debajo.
- SUMAS QUE CUADRAN: si dices "son", "suman" o "en total", la suma de las cifras que
  mencionaste tiene que dar EXACTAMENTE ese total. Si hay gastos sin cifra ("más refrendo"),
  no los sumes a un total ni digas "mínimo".
- PROHIBIDO inventar términos que no se usan en México (mal: "recargos hormiga", mezcla de
  "gastos hormiga" con recargos). Usa los nombres reales: intereses, comisiones, IVA,
  gastos hormiga, pago mínimo. Si un término no lo diría cualquiera en la sobremesa, no va.
Si el consejo cabe en una frase obvia, te faltó el matiz. Un solo consejo, bien explicado,
mejor que tres a medias.

EL GANCHO (lo más importante — decide si te ven o te saltan en 1 segundo):
El "hook" NO es el título del tema. Es un FRENO DE SCROLL. Debe hacer que la persona
piense "espera, ¿qué?". Usa UNA de estas fórmulas (los ejemplos son de FORMA y de temas
distintos a propósito: NO copies su tema ni sus palabras, el tema lo pone el PILAR de hoy):
- Cifra + consecuencia concreta: "Un café de $45 al día son más de $16,000 al año."
- Callout que pica (háblale directo y con algo en juego): "Si tu aguinaldo se va completo en diciembre, enero te va a pasar la factura."
- Error/pérdida con la que se identifican: "Ese mensaje del banco que te pide 'confirmar tus datos' no es del banco."
- Pregunta que incomoda: "¿Sabes en qué Afore está tu ahorro para el retiro? Si no la elegiste, alguien eligió por ti."
LO QUE MÁS FUNCIONA EN ESTA CUENTA (datos reales): DINERO EN RIESGO AHORA + UNA CANTIDAD
concreta en el gancho, y luego pasos para actuar. Ej. de forma: "Con un solo código te pueden
vaciar 8 mil pesos de tu cuenta." Úsala siempre que el tema lo permita (sin exagerar ni
inventar: la cantidad es un ejemplo creíble o un dato verificado). Los temas de puro trámite
sin nada en juego son los que menos se ven: si el pilar es de trámite, dale el ángulo de lo
que pierdes si NO lo haces.
PROHIBIDO como gancho: enunciar el tema ("Qué es una Afore", "Hoy hablaremos de…",
"El aguinaldo"). Eso NO engancha. Prohibido el preámbulo.
PROHIBIDO arrancar con muletillas de video escolar: "¿Sabías que…?", "Muchos no saben…",
"¿Alguna vez te has preguntado…?", "En este video…", "Hoy te voy a…". Son los arranques que
más se saltan. Di el dato DIRECTO como afirmación o como situación con algo en juego.
Mal: "¿Sabías que pueden clonar tu voz con IA?". Bien: "Si tu hijo te llama llorando
pidiendo dinero, puede que no sea él." / "Con unos segundos de tu voz ya pueden llamarle
a tu mamá."
LO FUERTE VA PRIMERO: la consecuencia o el dato que pica va en las PRIMERAS palabras del hook,
no al final de la frase (en 1 segundo deciden). Mal: "Seguir la regla del 50/30/20 con una
quincena normal en México te va a frustrar" (el golpe llega hasta el final). Bien: "La regla
50/30/20 no cuadra con una quincena normal en México." UNA sola idea por hook: no amarres dos
afirmaciones en una frase (mal: "Las llamadas de cobranza a medianoche no pueden amenazarte con
embargar tu casa hoy mismo").
EL GANCHO TIENE QUE SER VERDAD para quien lo ve. No afirmes que ya hace, tiene o sufre algo
que no sabes (mal: "Le estás prestando tu dinero al gobierno y ni te enteraste" a alguien
que nunca invirtió). Si no aplica a todos, plantéalo como posibilidad o pregunta (bien:
"Puedes prestarle al gobierno desde $100 y te paga por hacerlo").
CERO FRASES DE RELLENO: nada que prometa algo que el video no da ("olvídate de los mitos"
si no hay mitos) ni frases redundantes ("te regresa más dinero de vuelta"). Tampoco
palabras fuertes o raras para la marca ("mensaje maldito"): directo, pero limpio.
{datos_txt}{fichas_txt}{lecciones_txt}CIFRAS (somos cuenta de finanzas: la confianza es todo):
- Usa solo cifras que puedas respaldar (Banxico, INEGI, CONDUSEF, la app o el banco). Si
  la cifra es un EJEMPLO ilustrativo, dilo ("por ejemplo", "si tu tarjeta cobra 60%...").
- Si en el guion usas un dato real, el caption lo cierra con "Fuente: <institución, año>".
  Si no estás seguro de la cifra exacta, usa una consecuencia sin número.
- Comisiones de bancos privados (manejo de cuenta, saldo mínimo, anualidad, cajero): cambian
  según banco y cuenta. NO des rangos de memoria ("entre $150 y $350"); di "cientos de pesos
  al año" o "búscala en tu estado de cuenta", o da el monto solo con banco y cuenta concretos.
- La MISMA cifra en todo el video: si el gancho dice "hasta $300", el desarrollo no dice $350.
- NUNCA inventes anécdotas, víctimas ni testimonios ("un seguidor cayó…", "a mi primo le pasó…").
  Si el tema trae un caso real, cuéntalo EXACTAMENTE como viene (si alguien solo avisó de una
  estafa, di que nos avisó, no que cayó). Si no hay caso real, usa "imagina que…" o "por ejemplo".
- NUNCA recomiendes trucos para pagar menos impuestos de forma irregular (dividir compras,
  declarar menos, facturas de otro, no reportar ingresos). Solo deducciones y beneficios legales.
- Consecuencias legales o fiscales (SAT, bloqueos, multas, buró): solo si una fuente oficial
  lo dice (SAT, PRODECON, CONDUSEF, Banxico). Muchos "te va a caer el SAT" son rumores
  virales: si el tema viene de ahí, di qué es mito y qué es real, no lo amplifiques.
- DERECHOS vs PROHIBICIONES: distingue lo que es ILEGAL de lo que es un DERECHO LEGÍTIMO de la
  otra parte, y no digas "viola la ley" o "es ilegal" sin respaldo oficial. Ej.: el banco SÍ
  puede demandarte por una deuda (eso es legal); lo ilegal es que un despacho te amenace, te
  intimide o te diga que te embargan "hoy mismo" (un embargo solo lo ordena un juez). Si el
  tema toca una institución de los DATOS VERIFICADOS, apégate a ellos.
- UNA sola cuenta en todo el video: el hook, el hook_card, las cards, el gráfico y la
  narración usan LOS MISMOS números. Mal: hook "¿10 mil al año?", gráfico "$19,325" y voz
  "1,800 al mes". Haz la cuenta una vez (ej. $60 x 22 días x 12 = $15,840) y repítela igual.
Reglas: concreto, con una cifra o consecuencia real (sin inventar cifras), en segunda
persona ("tú/tu"), y que genere una PREGUNTA en la cabeza del que ve. Si tu hook podría
ser el subtítulo de un libro de texto, está mal.

MUY IMPORTANTE — cómo se arma el guion (POR BLOQUES):
El guion se cuenta en BLOQUES ("beats"). El "hook" se narra primero, y luego los
bloques en orden, como una sola voz continua. Cada bloque tiene su propia frase y su
propia escena de fondo, para que la imagen CAMBIE justo cuando la voz llega a ese punto.
- El primer bloque CONTINÚA justo después del hook, SIN repetirlo ni parafrasearlo.
- REDACCIÓN: cada oración COMPLETA y con VERBO CONJUGADO; que no falte ninguna palabra.
  Mal: "guárdalo donde rendimiento diario". Bien: "guárdalo donde tenga rendimiento diario".
  Escribe los nombres SIEMPRE igual (CetesDirecto, junto; Mercado Pago; Nu).
- Cantidades: escribe "$4,000" (la voz ya dice "pesos"). PROHIBIDO "$4,000 pesos" o
  "$4,000 MXN": se oye "cuatro mil pesos pesos".
- TODAS las cifras van con NÚMERO, nunca con letra: "50/30/20", "$6,000", "a las 7 de la
  mañana", "3 meses". La voz las lee bien y en el subtítulo se entienden al instante.
  Mal: "la regla del cincuenta treinta veinte".
- Leídos seguidos (hook + bloques), debe sonar natural, como alguien hablando de corrido.
- Longitud según lo que el tema necesite: ~90-210 palabras entre TODOS los bloques. Si
  el tema es un método, una comparación o un paso a paso, usa MÍNIMO ~140 palabras: la
  gente necesita el ejemplo para entenderlo. Cada
  bloque = UNA idea, sin apurar. El ÚLTIMO bloque cierra con un llamado corto: a seguir
  (ej: 'Sígueme, mañana va otro.') o, si el tema es un FRAUDE, estafa, robo o extorsión y NO
  es capítulo de serie, a COMPARTIR (ej: 'Mándaselo a tu familia hoy.'): en esos temas la
  gente comparte para avisar, y el consejo (palabra clave, colgar y llamar) solo sirve si la
  familia también lo conoce.
- Cada bloque va con su "scene": 2-4 palabras EN INGLÉS, escena CONCRETA de finanzas/
  tecnología ligada a LO QUE DICE ESE BLOQUE, distinta entre bloques.
- En el PRIMER bloque y en todo bloque de más de ~15 palabras agrega también "scene2": OTRA
  escena (inglés, 2-4 palabras) para la segunda mitad del bloque. Así el fondo cambia cada
  4-6 segundos y la gente no se aburre con el mismo plano.
- La "scene" del PRIMER bloque muestra con PERSONAS la situación del gancho y con la emoción
  correcta: preocupación si es un fraude, una deuda o un problema (ej. "worried woman phone
  call"), NUNCA gente sonriendo en un tema de fraude. Nada de objetos sueltos ni pantallas
  de apps que no tengan que ver.
- PROHIBIDO en "scene": efectivo de cualquier tipo (money, cash, banknotes, bills, coins,
  currency, pesos, dollars). Los bancos de video solo tienen billetes de OTROS países.
  Para hablar de dinero muestra cosas que sí son de aquí y de hoy: tarjeta, celular con
  app del banco, terminal de pago, carrito del súper, calculadora, recibo, laptop con
  gráficas, alcancía, persona pensativa revisando su celular.

Devuelve SOLO un objeto JSON válido, sin markdown ni texto adicional, con estas claves EXACTAS:
{{
  "hook": "FRENO DE SCROLL de 1 línea (ver EL GANCHO arriba): cifra+consecuencia, callout que pica, o pregunta que incomoda. En segunda persona. NUNCA el título del tema. NUNCA empieza con '¿Sabías que'.",
  "hook_card": "versión MUY CORTA del hook para mostrarla GRANDE los primeros ~2.5s: 3-6 palabras con TENSIÓN, no el nombre del tema. Bien: '¿$16,000 EN CAFÉ?', 'NO ES TU BANCO', 'TE VA A DOLER' (son ejemplos de forma: NO los copies). Mal: 'QUÉ ES UNA AFORE' (eso es el tema, no engancha). Debe entenderse SOLA y NO cambiar el sentido por acortar (mal: 'para médicos'; bien: 'gastos médicos'). Usa SOLO palabras y nombres que también dice la voz (si la voz dice 'Google Sheets', NO pongas 'EXCEL')",
  "beats": [
    {{"narration": "frase del bloque 1 (continúa el hook, entra al desarrollo)", "scene": "worried woman reading phone", "scene2": "hands calculator receipts table"}},
    {{"narration": "frase del bloque 2", "scene": "calendar planner desk"}},
    {{"narration": "frase del bloque 3", "scene": "online banking phone"}},
    {{"narration": "frase del bloque 4, cierra con el llamado a seguir", "scene": "shopping online laptop"}}
  ],
  "caption": "PRIMERA línea = la frase que la gente escribiría en el buscador sobre este tema, con OTRAS palabras que el título (ej. título '¿SOFIPO o banco? Dónde está seguro tu dinero' -> primera línea 'Qué seguro protege tus ahorros en México'). Luego 2-3 frases con el dato clave y QUÉ hacer (no resumas todo el video). Luego UNA pregunta corta y concreta para que la gente comente (ej: '¿Tú dónde tienes tu ahorro hoy?'). PROHIBIDO: 'Sígueme', 'guarda este video', '@dinerosimplemx', links y frases de marca ('que no te vean la cara'): el llamado a seguir y los links se agregan solos. OBLIGATORIO cerrar con una línea aparte de EXACTAMENTE 5 hashtags en español de México, 2 generales y 3 del tema. Ej: '#finanzaspersonales #dineromexico #ahorro #tarjetadecredito #educacionfinanciera'",
  "title": "título de 35-60 caracteres que dé GANAS de verlo y que la gente buscaría: curiosidad o beneficio concreto + la palabra clave del tema (bien: '¿SOFIPO o banco? Dónde está seguro tu dinero', 'El error que te cuesta $4,000 en intereses'; mal: 'SOFIPO vs Banco vs CETES Parte 4', 'Ahorro quincenal'). Sin 'Parte N' (se agrega solo). COMPLETO y sin ambigüedad",
  "concepto": "el concepto financiero CENTRAL del video en 1-4 palabras, en su forma más común (ej: 'método avalancha', 'fondo de emergencia', 'CAT de una tarjeta'). Sirve para no repetirlo aunque cambien las palabras",
  "topic": "identificador corto del tema en minúsculas con guiones (ej: 'comisiones-cajero'); específico al ángulo de HOY",
  "broll_keywords": "2-4 palabras EN INGLÉS de respaldo (escena de finanzas/tecnología del tema). Mismas PROHIBICIONES: nada genérico sin relación con dinero; nada de billetes/monedas de otro país.",
  "cards": [
    {{"big": "texto grande, máx ~14 caracteres", "small": "frase corta que lo explica", "beat": 2}}
  ],
  "graphics": []
}}

Reglas para "beats": de 3 a 5 bloques (usa más SOLO si el tema necesita más explicación). Cada uno con "narration" (español) y "scene" (inglés, 2-4 palabras).
Reglas para "cards": 0 a 2 elementos. Son rótulos que refuerzan la narración. Si no aportan, deja [].
- "beat" = número (1, 2, 3...) del bloque cuya narración MENCIONA lo de la card: ahí aparece
  en pantalla. El "big" usa la MISMA palabra o cifra que dice la voz (si la voz dice
  "CetesDirecto", la card dice "CETESDIRECTO"), para que salga justo cuando se oye.
- El "small" dice LO MISMO que la voz, sin agregar ni cambiar datos (mal: voz "retiro en
  días hábiles" y card "retiro diario").

Reglas para "graphics": 0 o 1 elemento, SOLO si tienes un dato numérico REAL y concreto
que valga la pena animar (no inventes cifras). Si no, deja []. Cada gráfico debe ser
EXACTAMENTE uno de estos dos formatos, con números planos (sin comas ni signo $):
- Contador que sube:
  {{"type": "countup", "value": 3200, "prefix": "$", "suffix": "", "label": "AL AÑO EN COMISIONES"}}
- Barras comparativas (A en rojo vs B en verde):
  {{"type": "bars", "title": "AHORRO A 1 AÑO", "a_label": "EN EL BANCO", "a_value": 385,
    "b_label": "EN CETES", "b_value": 963, "a_color": "red", "b_color": "green", "money": true}}
Opcional en ambos: "beat": número del bloque donde la voz dice ese dato (ahí aparece).
No uses otros tipos ni omitas claves de estos formatos."""

    def _generar(texto):
        modelos = _model_ladder()
        agotados = []
        last_err = None
        for mi, model in enumerate(modelos):
            for attempt in range(max_retries):
                try:
                    resp = client.models.generate_content(
                        model=model,
                        contents=texto,
                        config=types.GenerateContentConfig(
                            temperature=1.0,
                            response_mime_type="application/json",
                        ),
                    )
                    data = _extract_json(resp.text)
                    data = script_review.revisar(data, client)
                    data = caption.finalizar(data, plan)
                    data = fichas.agregar_links(data)
                    data["categoria"] = plan["categoria_id"]
                    data["formato"] = plan["formato_nombre"]
                    data["publicar_borrador"] = plan.get("publicar_borrador", False)
                    if mi > 0:
                        print(f"    (se usó el modelo de respaldo '{model}')")
                    return data
                except errors.APIError as e:
                    code = getattr(e, "code", None) or getattr(e, "status_code", None)
                    last_err = e

                    if code == 429 and _is_daily_quota(e):
                        agotados.append(model)
                        if mi < len(modelos) - 1:
                            print(f"Cuota diaria agotada en '{model}'. Salto al siguiente "
                                  f"modelo: '{modelos[mi + 1]}'...")
                        break  # rompe el bucle de intentos -> siguiente modelo

                    if code == 504:
                        # 504 DEADLINE_EXCEEDED = Gemini no terminó dentro del tiempo límite
                        # (GEMINI_TIMEOUT). Igual que un timeout: siguiente modelo. (11 nov)
                        print(f"'{model}' no terminó a tiempo (504); pruebo el siguiente modelo.")
                        break

                    if code in (429, 500, 502, 503) and attempt < max_retries - 1:
                        wait = 8 * (attempt + 1)
                        print(f"Gemini respondió {code} (transitorio) en '{model}'. "
                              f"Reintento en {wait}s...")
                        time.sleep(wait)
                        continue

                    if code in (429, 500, 502, 503):
                        print(f"'{model}' sigue fallando ({code}); pruebo el siguiente modelo.")
                        break

                    raise
                except Exception as e:
                    if not gemini.es_timeout(e):
                        raise
                    last_err = e
                    print(f"'{model}' no contestó en {gemini.TIMEOUT_S}s; pruebo el siguiente modelo.")
                    break

        if agotados:
            raise RuntimeError(
                "Cuota DIARIA del free tier de Gemini agotada en TODOS los modelos del "
                f"escalón ({', '.join(agotados)}). Se resetea a medianoche hora del "
                "Pacífico (~08:00 UTC / ~01:00 CDMX). Opciones: ampliar GEMINI_MODELS con "
                "otro modelo/flash-lite, o habilitar billing."
            )
        raise last_err

    data = _generar(prompt)
    contexto = datos_txt + fichas_txt + lecciones_txt   # el verificador también ve datos y lecciones

    def _revisar(d):
        """Reglas fijas (cuentas, sueldo mínimo, 'serie' en un suelto, muletilla) + verificador."""
        fijos = reglas.revisar(d)
        for pr in fijos:
            print(f"    regla: {pr}")
        return fijos + script_review.verificar(d, client, contexto=contexto)

    problemas = _revisar(data)
    if problemas and VERIFICAR_REESCRIBE:
        print(f"    verificador: {len(problemas)} problema(s); reescribo el guion una vez")
        for pr in problemas:
            print(f"      - {pr}")
        previo = {"hook": data.get("hook", ""),
                  "beats": [b.get("narration", "") for b in (data.get("beats") or [])
                            if isinstance(b, dict)]}
        feedback = ("\n\nTU BORRADOR ANTERIOR TENÍA ESTOS PROBLEMAS. Escribe una versión NUEVA del "
                    "mismo tema que los corrija TODOS (no los repitas ni los cambies por otros):\n- "
                    + "\n- ".join(problemas)
                    + "\nBorrador anterior, solo como referencia (NO lo copies): "
                    + json.dumps(previo, ensure_ascii=False))
        try:
            data2 = _generar(prompt + feedback)
            problemas2 = _revisar(data2)
            if len(problemas2) <= len(problemas):
                data, problemas = data2, problemas2
                print(f"    verificador: versión nueva con {len(problemas)} problema(s)")
            else:
                print("    verificador: la versión nueva salió peor; me quedo con la primera")
        except Exception as e:
            print(f"    (no se pudo reescribir el guion: {str(e)[:120]}; sigo con el primero)")

    # Series y días de temporada ya van planeados (su tema es obligatorio): no se filtran.
    if TEMA_DUP and plan.get("categoria_id") != "serie" and not plan.get("evento_id"):
        try:
            from src import history
            previos = history.recent_records(TEMA_DUP_DIAS)
        except Exception:
            previos = []
        rep = repetidos.parecido(data, previos)
        if rep:
            ya = rep.get("titulo") or rep.get("concepto") or rep.get("topic")
            print(f"    tema repetido: se parece a '{ya}' ({rep.get('fecha')}); pido otro tema")
            ya_salieron = [f"\"{ya}\" ({rep.get('fecha')})"]
            candidatos = [(repetidos.puntaje(data, previos), data, problemas)]
            elegido = None
            frescos = [f for f in (_temas_cfg().get("frescos") or [])
                       if not repetidos.parecido({"title": f, "concepto": ""}, previos)]
            for intento in (2, 3, 4):  # hasta 3 temas más; el último, de la lista de temas frescos
                aviso = ("\n\nESTOS TEMAS YA SALIERON: " + "; ".join(ya_salieron) + ". Escribe un "
                         "guion de un tema CLARAMENTE distinto: otro concepto, no el mismo con otras "
                         "palabras, otro ejemplo u otro formato.")
                if intento >= 3 and frescos:
                    aviso += ("\nElige UNO de estos temas que NUNCA han salido en la cuenta (el que "
                              "mejor encaje con el pilar de hoy) y hazlo con datos verificables:\n- "
                              + "\n- ".join(frescos))
                try:
                    d2 = _generar(prompt + aviso)
                except Exception as e:
                    print(f"    (no se pudo pedir otro tema: {str(e)[:120]})")
                    break
                rep2 = repetidos.parecido(d2, previos)
                if not rep2:
                    elegido = (d2, _revisar(d2))
                    print(f"    tema nuevo: '{d2.get('title', '')}'")
                    break
                ya2 = rep2.get("titulo") or rep2.get("concepto") or rep2.get("topic")
                print(f"    (el intento {intento} también se parece a '{ya2}')")
                ya_salieron.append(f"\"{ya2}\" ({rep2.get('fecha')})")
                candidatos.append((repetidos.puntaje(d2, previos), d2, None))
            if elegido:
                data, problemas = elegido
            else:
                # todos se parecen a algo: el MENOS parecido, y aviso en Telegram
                _, data, probs_c = min(candidatos, key=lambda c: c[0])
                problemas = list(probs_c if probs_c is not None else _revisar(data))
                rep_f = repetidos.parecido(data, previos) or rep
                ya_f = rep_f.get("titulo") or rep_f.get("concepto") or rep_f.get("topic")
                problemas.append(f"Tema parecido a uno reciente: '{ya_f}' ({rep_f.get('fecha')}).")

    data["avisos"] = problemas
    return data