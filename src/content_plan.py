import os
import datetime

COOLDOWN_DIAS = 5
TECH_CADA_DIAS = 2   # nov 2026: Felipe pide más tecnología (antes 3)
_TECH_SIN_FRAUDE = True  # el día de tecnología no lo ocupa el pilar de fraudes (ya sale en series)
#   

# --------------------------------------------------------------------------
# Pilares (categorias base). El dia que NO es de temporada, se usa esto.
# --------------------------------------------------------------------------

PILARES = [
    {"id": "presupuesto", "tipo": "fin", "nombre": "Presupuesto personal",
     "angulos": ["50/30/20", "base cero", "presupuesto inverso", "quincenal", "margen de error"]},
    {"id": "ahorro", "tipo": "fin", "nombre": "Ahorro",
     "angulos": ["fondo de emergencia", "retos de ahorro", "apartados/cajitas", "ahorro por metas"]},
    {"id": "deudas", "tipo": "fin", "nombre": "Manejo de deudas",
     "angulos": ["bola de nieve vs avalancha", "por qué no pagar el mínimo", "consolidar deudas",
                 "negociar una quita", "cobranza abusiva y cómo reportarla (REDECO)",
                 "préstamos gota a gota y apps montadeudas", "reestructurar una deuda"]},
    {"id": "inversion", "tipo": "fin", "nombre": "Inversión para principiantes",
     "angulos": ["CETES/CetesDirecto", "SOFIPOs", "fondos", "rendimiento real vs inflación"]},
    {"id": "bancos", "tipo": "fin", "nombre": "Bancos y comisiones",
     "angulos": ["cuenta básica sin comisiones", "comisiones ocultas", "cuentas digitales"]},
    {"id": "credito", "tipo": "fin", "nombre": "Crédito y buró",
     "angulos": ["revisar tu buró gratis", "subir tu score", "mitos del buró", "primera tarjeta"]},
    {"id": "impuestos", "tipo": "fin", "nombre": "Impuestos básicos",
     "angulos": ["RFC", "deducciones personales", "facturar", "declaración anual"]},
    {"id": "tramites", "tipo": "fin", "nombre": "Trámites y gobierno",
     "angulos": ["Afore: elegir/cambiar", "IMSS", "pensión", "INFONAVIT básico",
                 "retiro por desempleo de tu Afore", "pensión de viudez del IMSS",
                 "devolución del saldo de vivienda Infonavit al pensionarte",
                 "registrar a tu familia como beneficiaria del IMSS",
                 "ISSSTE: qué te toca como trabajador del gobierno",
                 "qué hacer si el IMSS te niega una incapacidad o un medicamento"]},
    {"id": "compras", "tipo": "fin", "nombre": "Compras inteligentes",
     "angulos": ["MSI cuándo sí/no", "Buen Fin", "comparar precios", "suscripciones fantasma"]},
    {"id": "ingresos", "tipo": "fin", "nombre": "Ingresos extra",
     "angulos": ["freelance realista", "vender en línea", "cómo cobrar", "side hustles"]},
    {"id": "servicios", "tipo": "fin", "nombre": "Servicios y hogar",
     "angulos": ["planes de celular", "CFE/luz", "internet", "renegociar servicios"]},
    {"id": "mentalidad", "tipo": "fin", "nombre": "Mentalidad y hábitos",
     "angulos": ["gastos hormiga", "FOMO financiero", "metas realistas"]},
    {"id": "trabajo", "tipo": "fin", "nombre": "Tu dinero y tu trabajo",
     "angulos": ["calcular tu aguinaldo", "finiquito vs liquidación", "prima vacacional",
                 "leer tu recibo de nómina", "reparto de utilidades (PTU)", "horas extra",
                 "seguro de gastos médicos mayores de tu empresa: qué cubre y qué pasa si te vas"]},
    {"id": "vivienda", "tipo": "fin", "nombre": "Vivienda",
     "angulos": ["rentar vs comprar", "crédito Infonavit paso a paso", "depósito de renta",
                 "predial y descuentos por pago anticipado", "gastos ocultos al comprar casa"]},
    {"id": "auto", "tipo": "fin", "nombre": "Auto y transporte",
     "angulos": ["cuánto cuesta de verdad tener coche", "seguro de auto: qué cubre",
                 "crédito automotriz y CAT", "gasolina y mantenimiento que ahorra", "auto usado sin fraude"]},
    {"id": "seguros", "tipo": "fin", "nombre": "Seguros y salud financiera",
     "angulos": ["seguro de gastos médicos vs IMSS", "seguro de vida: cuándo sí", "qué es un deducible",
                 "microseguros baratos", "qué hacer si te niegan un reembolso"]},
    {"id": "familia", "tipo": "fin", "nombre": "Dinero en familia",
     "angulos": ["hablar de dinero en pareja", "enseñar a tus hijos a ahorrar", "tandas: riesgos",
                 "prestar dinero a familiares", "remesas sin comisiones altas", "gastos de la escuela"]},
    {"id": "consumidor", "tipo": "fin", "nombre": "Tus derechos como consumidor",
     "angulos": ["PROFECO: cómo poner una queja", "garantías y devoluciones", "letras chiquitas de un contrato",
                 "cancelar un servicio que no te dejan cancelar", "precios engañosos"]},
    # --- Pilares TECH (garantizamos que salgan seguido) ---
    {"id": "fraudes", "tipo": "tech", "nombre": "Fraudes y seguridad digital",
     "angulos": ["robo de identidad y créditos a tu nombre", "clonación de tarjeta en comercios",
                 "códigos QR falsos", "apps falsas de inversión o préstamo", "revisar permisos de apps",
                 "qué hacer si te roban el celular con tus apps de banco"]},
    {"id": "fintech", "tipo": "tech", "nombre": "Fintech y apps",
     "angulos": ["Nu", "Klar", "Hey Banco", "Mercado Pago", "cómo elegir app segura",
                 "comparar apps de banco"]},
    {"id": "tecnologia", "tipo": "tech", "nombre": "Tecnología para tu dinero",
     "angulos": ["IA para organizar tu dinero", "apps de presupuesto", "automatizar pagos",
                 "cancelar suscripciones desde el cel", "hojas de cálculo simples"]},
    {"id": "privacidad", "tipo": "tech", "nombre": "Privacidad y cuentas seguras",
     "angulos": ["gestor de contraseñas gratis", "qué hacer si te hackean WhatsApp",
                 "SIM swapping y cómo protegerte", "tus datos en apps de préstamo", "respaldo del celular"]},
    {"id": "compras_linea", "tipo": "tech", "nombre": "Compras en línea",
     "angulos": ["Temu/Shein: impuestos y aduana", "Mercado Libre: compra protegida", "tarjeta digital para comprar",
                 "detectar tiendas falsas", "devoluciones en línea"]},
    {"id": "ia", "tipo": "tech", "nombre": "IA para tu dinero",
     "angulos": ["usar IA para armar tu presupuesto", "IA para comparar precios", "prompts útiles para finanzas",
                 "estafas hechas con IA (voz clonada)", "qué NO compartir con una IA"]},
    {"id": "digital", "tipo": "tech", "nombre": "Dinero digital y pagos",
     "angulos": ["SPEI y CoDi sin comisión", "qué es tu CLABE", "transferencias seguras",
                 "domiciliación (y cómo cancelarla)", "e.firma / SAT en línea", "apps de gobierno"]},
]

FORMATOS = [
    {"id": "tip", "nombre": "Tip rápido",
     "video": "Da UN consejo accionable y directo que la persona pueda aplicar hoy.",
     "imagen": "'big' = una acción corta en mayúsculas (ej: 'HAZLO HOY'). 'small' = qué hacer y para qué."},
    {"id": "howto", "nombre": "Configuración explicada (paso a paso)",
     "video": "Explica PASO A PASO cómo hacer o activar algo concreto (1, 2, 3). Usa una marca o "
              "plataforma REAL cuando aplique (CetesDirecto, SAT, Afore, apps de banco), sin inventar pasos.",
     "imagen": "'big' = 'PASO A PASO' o el resultado (ej: 'BURÓ GRATIS'). 'small' = el resultado que se logra."},
    {"id": "dato", "nombre": "El dato que sorprende",
     "video": "Arranca con una cifra o hecho concreto que sorprenda y explícalo simple. NO inventes cifras.",
     "imagen": "'big' = la cifra impactante (ej: '$3,200 AL AÑO'). 'small' = frase clara que explica qué significa."},
    {"id": "error", "nombre": "El error común",
     "video": "Nombra el error concreto que comete la gente y di cómo evitarlo.",
     "imagen": "'big' = 'EL ERROR #1'. 'small' = el error concreto en una frase clara."},
    {"id": "mito", "nombre": "Mito vs. realidad",
     "video": "Plantea una creencia falsa común y corrígela con la realidad, claro y breve.",
     "imagen": "'big' = 'MITO'. 'small' = la creencia falsa entre comillas + la verdad corta."},
    {"id": "comparativa", "nombre": "Comparativa simple",
     "video": "Compara dos opciones (A vs B) y di cuál conviene y por qué.",
     "imagen": "'big' = 'A vs B' con dos conceptos cortos. 'small' = cuál conviene y por qué."},
    # Formato extra SOLO para el golpe del día y la reacción (no entra en la rotación normal).
    {"id": "mensaje", "nombre": "Mensaje del día",
     "video": "Mensaje corto y humano para EL día de la fecha: disfruta con conciencia, sin sermón; "
              "un recordatorio ligero de que la cuenta llega después.",
     "imagen": "'big' = frase corta del día. 'small' = recordatorio ligero, sin regañar."},
]

_FORMATO_POR_ID = {f["id"]: f for f in FORMATOS}


# --------------------------------------------------------------------------
# EVENTOS FUERTES: cada uno con su fecha objetivo (mes, dia = el "mero dia").
# La cadencia se dispara alrededor de esa fecha, no toda la ventana.
# --------------------------------------------------------------------------
EVENTOS = [
    {"id": "patrio", "mes": 9, "dia": 15, "claves": ("patri", "grito"),
     "tema": "las fiestas patrias (la cena del 15, la coperacha, el Grito) sin endeudarte"},
    {"id": "muertos", "mes": 11, "dia": 2, "claves": ("muertos", "ofrenda", "cempas"),
     "tema": "Día de Muertos: ofrenda, flores y pan sin descontrol"},
    {"id": "buenfin", "mes": 11, "dia": 13,   # día en que EMPIEZA (2026: 13-17 nov); se mueve cada año
     "claves": ("buen fin",),
     "tema": "el Buen Fin: MSI cuándo sí y cuándo no, comprar sin endeudarte"},
    {"id": "aguinaldo", "mes": 12, "dia": 15, "claves": ("aguinaldo",),
     "tema": "el aguinaldo (qué te toca por ley y cómo administrarlo) y los gastos decembrinos"},
    {"id": "navidad", "mes": 12, "dia": 24, "claves": ("navidad", "regalos", "posada"),
     "tema": "Navidad: regalos y cena sin arruinar enero"},
    {"id": "reyes", "mes": 1, "dia": 6, "claves": ("reyes", "rosca"),
     "tema": "Reyes: rosca y regalos sin deuda, y arranque financiero del año"},
    {"id": "sat_anual", "mes": 4, "dia": 30, "claves": ("declaracion anual",),
     "tema": "la declaración anual del SAT (personas físicas): qué deducir y cómo, antes de que cierre"},
]

# Golpes de temporada = DÍAS PARA el evento (positivo = falta; 0 = el mero día;
# negativo = ya pasó). Solo DOS por evento: uno una semana antes (prepárate) y otro un día
# antes (último ajuste). Antes eran 6 [10, 7, 4, 1, 0, -2] y salieron 5 videos de Día de
# Muertos en 10 días: se sentía repetido. Si un día quieres más, agrega números aquí.
RAMPA_OFFSETS = [7, 1]

# Rol de cada golpe: (etiqueta, formato_id, instruccion_extra_para_el_prompt).
# El formato del golpe REEMPLAZA la rotacion normal ese dia, para que los golpes
# de un mismo evento se sientan distintos entre si (dato -> howto -> mito -> tip -> mensaje).
BEATS = {
    10:  ("arranque", "dato",
          "Presenta el impacto o el costo REAL que se viene con esta fecha (sin inventar cifras). "
          "Es el primer aviso: pon el tema sobre la mesa."),
    7:   ("prepárate", "howto",
          "Enséñale a prepararse desde YA (apartar, planear, comparar). Algo accionable, no teoría."),
    4:   ("mito/error", "mito",
          "Desmonta un mito o error MUY común de estas fechas (ej: 'pagar el mínimo de la tarjeta sale gratis')."),
    1:   ("último ajuste", "tip",
          "Checklist o último ajuste para no pasarse justo antes de la fecha."),
    0:   ("el día", "mensaje",
          "Es el día: mensaje corto y humano. Disfruta con conciencia; sin regañar."),
    -2:  ("reacción", "mensaje",
          "Reacciona a lo que se movió/viralizó en la fecha con un ángulo de dinero. REQUIERE revisión humana."),
}

# Ventana en dias para considerar que un evento 'aplica' al buscar su ocurrencia.
_VENTANA_BUSQUEDA = 40

# Si una MINISERIE ya habló del evento en estos días (ej. "Buen Fin sin deudas"), el diario
# no hace otro video de lo mismo: ese día va un pilar normal. Las "claves" de cada evento
# (arriba) son las palabras que se buscan en el título/concepto de lo que ya salió.
EVENTO_CUBIERTO_DIAS = 14


def _evento_cubierto_por_serie(evento_id):
    """El registro de una miniserie reciente que ya trató este evento, o None."""
    import unicodedata
    claves = next((e.get("claves") or () for e in EVENTOS if e["id"] == evento_id), ())
    if not claves:
        return None
    try:
        from src import history
        recs = history.recent_records(EVENTO_CUBIERTO_DIAS)
    except Exception:
        return None
    for r in recs:
        if r.get("categoria") != "serie":
            continue
        t = unicodedata.normalize("NFD", f"{r.get('titulo', '')} {r.get('concepto', '')}".lower())
        t = "".join(c for c in t if unicodedata.category(c) != "Mn")
        if any(c in t for c in claves):
            return r
    return None


def _between(today, m1, d1, m2, d2) -> bool:
    """¿(mes,día) de hoy cae en el rango [m1/d1 .. m2/d2]? Maneja cruce de año."""
    x = (today.month, today.day)
    a, b = (m1, d1), (m2, d2)
    if a <= b:
        return a <= x <= b
    return x >= a or x <= b


def _delta_a_evento(today, mes, dia):
    """Días de HOY a la fecha objetivo más cercana (maneja cruce de año).
    Positivo = la fecha aún no llega; negativo = ya pasó."""
    candidatos = []
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            f = datetime.date(y, mes, dia)
        except ValueError:
            continue
        candidatos.append((f - today).days)
    # el más cercano a 0 dentro de la ventana
    dentro = [c for c in candidatos if -_VENTANA_BUSQUEDA <= c <= _VENTANA_BUSQUEDA]
    if not dentro:
        return None
    return min(dentro, key=abs)


def evento_del_dia(today=None):
    """¿Hoy es un golpe de temporada? Devuelve dict o None.

    dict: {evento_id, tema, offset, etiqueta, formato_id, instruccion, es_borrador}
    """
    today = today or datetime.date.today()
    for ev in EVENTOS:
        delta = _delta_a_evento(today, ev["mes"], ev["dia"])
        if delta is None:
            continue
        if delta in RAMPA_OFFSETS:
            etiqueta, fmt_id, instr = BEATS[delta]
            return {
                "evento_id": ev["id"],
                "tema": ev["tema"],
                "offset": delta,
                "etiqueta": etiqueta,
                "formato_id": fmt_id,
                "instruccion": instr,
                "es_borrador": delta < 0,   # la 'reacción' post-fecha nunca se autopublica
            }
    return None


def calendario_hint(today=None):
    """Compat: devuelve (tema, peso). Fuerte solo en un golpe de temporada;
    fuera de eso, sin temporada. (Los 'nudges' suaves largos se quitaron a
    propósito: eran los que saturaban de repetición.)"""
    ev = evento_del_dia(today)
    if ev:
        return (ev["tema"], "Fuerte")
    return (None, None)


def serie_override():
    """Lee de variables de entorno una SERIE forzada (Parte N de un tema).

    Cuando quieres una 'Parte 2/3…' de un tema concreto (ej. manejo de tarjeta:
    fecha de corte, fecha de pago, cuándo comprar), disparas el workflow a mano con
    estas variables y ESE día el pipeline ignora el pilar aleatorio y hace justo esa
    parte, sin repetir lo que ya dijiste en las partes anteriores.

    Variables (todas opcionales salvo SERIE_TEMA):
      SERIE_TEMA      -> el tema de la serie (ej: "cómo manejar tu tarjeta de crédito")
      SERIE_PARTE     -> número de parte (ej: "2")
      SERIE_TOTAL     -> total de partes, si lo sabes (ej: "4")
      SERIE_SUBTEMA   -> qué toca EXACTAMENTE hoy (ej: "la fecha de pago y cuándo comprar")
      SERIE_ANTERIOR  -> qué YA se cubrió en partes previas, para NO repetirlo
                         (ej: "Parte 1 explicó qué es la fecha de corte")
      SERIE_FORMATO   -> id de formato opcional (tip, howto, dato, error, mito, comparativa)
      SERIE_SIGUIENTE -> de qué trata la SIGUIENTE parte (para adelantarla bien).
                         Vacío + parte == total -> es el último capítulo y cierra la serie.

    Devuelve dict o None."""
    tema = os.environ.get("SERIE_TEMA", "").strip()
    if not tema:
        return None
    return {
        "tema": tema,
        "parte": os.environ.get("SERIE_PARTE", "").strip(),
        "total": os.environ.get("SERIE_TOTAL", "").strip(),
        "subtema": os.environ.get("SERIE_SUBTEMA", "").strip(),
        "anterior": os.environ.get("SERIE_ANTERIOR", "").strip(),
        "formato_id": os.environ.get("SERIE_FORMATO", "").strip().lower(),
        "siguiente": os.environ.get("SERIE_SIGUIENTE", "").strip(),
        "nombre": os.environ.get("SERIE_NOMBRE", "").strip(),
        "siguiente_corto": _siguiente_corto(os.environ.get("SERIE_PARTE", "").strip(),
                                            os.environ.get("SERIE_SIGUIENTE", "").strip()),
    }


def _siguiente_corto(parte: str, siguiente: str) -> str:
    """Nombre CORTO del próximo capítulo para el adelanto final ("robo de WhatsApp").
    1) "concepto" (o "titulo") del episodio siguiente en serie.json;
    2) si no hay, las primeras palabras del subtema siguiente, sin relleno."""
    import json
    try:
        n = int(parte)
    except (TypeError, ValueError):
        n = 0
    if n > 0:
        try:
            with open(os.environ.get("SERIE_JSON", "serie.json"), encoding="utf-8") as f:
                eps = [e for e in ((json.load(f) or {}).get("episodios") or []) if isinstance(e, dict)]
            if n < len(eps):
                corto = (eps[n].get("concepto") or eps[n].get("titulo") or "").strip()
                if corto:
                    return corto
        except Exception:
            pass
    pals = _primera_clausula(siguiente).split()
    return " ".join(pals[:7])


SERIE_JSON = os.environ.get("SERIE_JSON", "serie.json")


def _primera_clausula(texto: str) -> str:
    """'la llamada falsa del banco: te dicen...; regla: ...' -> 'la llamada falsa del banco'."""
    import re
    corte = re.split(r"[;:]", (texto or "").strip(), maxsplit=1)[0]
    return " ".join(corte.split())[:160]


def serie_pendiente():
    """Capítulos de serie.json que TODAVÍA NO salen (del índice 'siguiente' en adelante).

    Para que el reel diario no se adelante a la miniserie: el 2 de octubre el diario hizo
    'voz clonada con IA' cuando ese era el tema de la Parte 5 de 'Que no te roben'.
    Devuelve [{'concepto': ..., 'resumen': ...}]. Si el episodio trae "concepto" se usa ese
    (más preciso); si no, la primera frase del subtema. [] si no hay serie o falla."""
    import json
    try:
        with open(SERIE_JSON, encoding="utf-8") as f:
            data = json.load(f) or {}
    except Exception:
        return []
    eps = [e for e in (data.get("episodios") or []) if isinstance(e, dict)]
    try:
        i = max(0, int(data.get("siguiente", 0)))
    except (TypeError, ValueError):
        i = 0
    try:
        total = int(data.get("total") or len(eps))
    except (TypeError, ValueError):
        total = len(eps)
    out = []
    pendientes = list(eps[i:total])
    try:
        import serie_queue
        prox = serie_queue.proxima_serie()
        if prox:
            pendientes += [e for e in (prox.get("episodios") or []) if isinstance(e, dict)]
        # Y TODAS las series que esperan en la cola: el 19 nov el diario sacó "costo de tener
        # auto" con "Casa o auto" ya planeada para diciembre.
        nombre_prox = (prox or {}).get("nombre")
        for s in (serie_queue._cargar(serie_queue.COLA) or {}).get("series") or []:
            if isinstance(s, dict) and (not nombre_prox or s.get("nombre") != nombre_prox):
                pendientes += [e for e in (s.get("episodios") or []) if isinstance(e, dict)]
    except Exception:
        pass
    for ep in pendientes:
        resumen = _primera_clausula(ep.get("subtema", ""))
        concepto = (ep.get("concepto") or "").strip() or _sin_genericas(resumen)
        if concepto:
            out.append({"concepto": concepto, "resumen": resumen or concepto})
    return out


_GENERICAS_SERIE = {"comprar", "vender", "seguro", "comision", "comisiones", "antes", "luego",
                    "piden", "llama", "llamar", "contactos", "primeros", "minutos"}


def _sin_genericas(frase: str) -> str:
    import unicodedata
    out = []
    for w in (frase or "").split():
        base = unicodedata.normalize("NFD", w.lower())
        base = "".join(c for c in base if unicodedata.category(c) != "Mn").strip("'\"(),.¿?¡!")
        if base not in _GENERICAS_SERIE:
            out.append(w)
    return " ".join(out)


def _pesos_pilares() -> dict:
    """{'tramites': 2, ...} desde la variable PESOS_PILARES ('id=n;id=n'). Default: los pilares
    que mejor funcionaron en nov 2026. PESOS_PILARES=0 o vacío explícito ('-') = todos iguales."""
    crudo = os.environ.get("PESOS_PILARES", "tramites=3;tecnologia=2").strip()
    out = {}
    if crudo in ("", "-", "0"):
        return out
    for par in crudo.replace(",", ";").split(";"):
        if "=" in par:
            k, v = par.split("=", 1)
            try:
                out[k.strip()] = max(1, min(4, int(v.strip())))
            except ValueError:
                pass
    return out


def plan_del_dia(today=None, offset=0):
    """Elige categoría (enfriamiento de COOLDOWN_DIAS), formato (sin repetir los
    últimos 2) y, si hoy toca golpe de temporada, sobreescribe el formato con el
    del golpe y marca el tema. Si hay una SERIE forzada (ver serie_override),
    esa manda por encima de todo. Devuelve un dict con todo lo que el prompt necesita."""
    today = today or datetime.date.today()

    # --- SERIE forzada: manda por encima del pilar y de la temporada ---
    serie = serie_override()
    if serie:
        fmt = _FORMATO_POR_ID.get(serie["formato_id"])
        if not fmt:
            # sin formato explícito: how-to encaja para "parte N paso a paso"
            fmt = _FORMATO_POR_ID.get("howto", FORMATOS[0])
        etiqueta_parte = ""
        if serie["parte"]:
            etiqueta_parte = f"Parte {serie['parte']}"
            if serie["total"]:
                etiqueta_parte += f" de {serie['total']}"
        return {
            "categoria_id": "serie",
            "categoria_nombre": serie["tema"],
            "angulos": serie["subtema"] or "continúa la serie con el siguiente punto lógico",
            "formato_nombre": fmt["nombre"],
            "formato_video": fmt["video"],
            "formato_imagen": fmt["imagen"],
            "cal_tema": None,
            "cal_peso": None,
            "evento_id": None,
            "evento_beat": None,
            "evento_instruccion": "",
            "publicar_borrador": False,
            # datos de la serie para el prompt y el historial:
            "serie_tema": serie["tema"],
            "serie_parte": serie["parte"],
            "serie_etiqueta": etiqueta_parte,
            "serie_subtema": serie["subtema"],
            "serie_anterior": serie["anterior"],
            "serie_total": serie["total"],
            "serie_siguiente": serie["siguiente"],
            "serie_siguiente_corto": serie["siguiente_corto"],
            "serie_nombre": serie["nombre"] or _nombre_corto(serie["tema"]),
        }

    recientes_pilares, recientes_formatos, recientes_tech = [], [], []
    try:
        from src import history
        recientes_pilares = history.recent_pilares(COOLDOWN_DIAS)     # ids (enfriamiento)
        recientes_formatos = history.recent_formatos(2)              # nombres
        recientes_tech = history.recent_pilares(TECH_CADA_DIAS)      # ids ventana corta
    except Exception:
        pass

    tech_ids = {p["id"] for p in PILARES if p.get("tipo") == "tech"}
    disponibles = [p for p in PILARES if p["id"] not in recientes_pilares] or PILARES

    if not any(pid in tech_ids for pid in recientes_tech):
        tech_disp = [p for p in disponibles if p["id"] in tech_ids
                     and not (_TECH_SIN_FRAUDE and p["id"] == "fraudes")]
        if tech_disp:
            disponibles = tech_disp

    # Pesos por pilar (PESOS_PILARES="tramites=3"): un pilar con peso 3 entra 3 veces a la
    # ruleta cuando está disponible (el enfriamiento sigue igual). Así lo que mejor funciona
    # (nov 2026: pensión Ley 73, 4,778 vistas en TikTok y +2.2x en Facebook) sale más seguido,
    # sin dejar de rotar los demás. "trabajo" no se sube: sus temas ya salieron en la serie.
    pesos = _pesos_pilares()
    ruleta = [p for p in disponibles for _ in range(max(1, pesos.get(p["id"], 1)))]
    cat = ruleta[(today.toordinal() + offset) % len(ruleta)]

    usados = []
    try:
        from src import history
        usados = history.recent_conceptos(120)
    except Exception:
        pass
    pendientes = serie_pendiente()
    usados = list(usados) + [p["concepto"] for p in pendientes]
    angulos_frescos = [a for a in cat["angulos"] if not _ya_usado(a, usados)]
    angulos_txt = ", ".join(angulos_frescos) if angulos_frescos else (
        "los ángulos típicos ya se usaron: propone uno NUEVO y concreto de este pilar")

    fmts = [f for f in FORMATOS if f["nombre"] not in recientes_formatos and f["id"] != "mensaje"] or FORMATOS
    fmt = fmts[today.toordinal() % len(fmts)]

    ev = evento_del_dia(today)
    if ev:
        cubierto = _evento_cubierto_por_serie(ev["evento_id"])
        if cubierto:
            print(f"    temporada '{ev['evento_id']}': ya la cubre la miniserie "
                  f"('{(cubierto.get('titulo') or '')[:60]}'); hoy va un pilar normal")
            ev = None
    beat_instr = ""
    es_borrador = False
    if ev:
        # El golpe manda: usa SU formato para que la cuenta regresiva no se repita.
        fmt = _FORMATO_POR_ID.get(ev["formato_id"], fmt)
        beat_instr = ev["instruccion"]
        es_borrador = ev["es_borrador"]

    tema, peso = (ev["tema"], "Fuerte") if ev else (None, None)
    return {
        "categoria_id": cat["id"],
        "categoria_nombre": cat["nombre"],
        "angulos": angulos_txt,
        "formato_nombre": fmt["nombre"],
        "formato_video": fmt["video"],
        "formato_imagen": fmt["imagen"],
        "cal_tema": tema,
        "cal_peso": peso,
        # nuevos (los consumidores viejos los ignoran sin romperse):
        "evento_id": ev["evento_id"] if ev else None,
        "evento_beat": ev["etiqueta"] if ev else None,
        "evento_instruccion": beat_instr,
        "publicar_borrador": es_borrador,
        "serie_pendiente": [p["resumen"] for p in pendientes],
    }


def _nombre_corto(tema: str) -> str:
    """Nombre de respaldo si serie.json no trae "nombre": el tema sin "cómo" ni "en México",
    hasta ~36 letras SIN cortar a media frase (antes salía "Empezar a invertir desde")."""
    import re
    t = (tema or "").strip()
    for quita in ("cómo ", "como "):
        if t.lower().startswith(quita):
            t = t[len(quita):]
    t = re.sub(r"\s+(en|de)\s+m[eé]xico\s*$", "", t, flags=re.IGNORECASE).strip()
    out = ""
    for w in t.split():
        if len(out) + len(w) + 1 > 36:
            break
        out = (out + " " + w).strip()
    # no terminar en palabra "colgada" (desde, de, para, en, a, y, con, sin)
    while out and out.split()[-1].lower() in {"desde", "de", "para", "en", "a", "y", "con", "sin", "tu", "tus", "te", "el", "la", "que", "nadie", "lo", "los", "las"}:
        out = " ".join(out.split()[:-1])
    return (out[:1].upper() + out[1:]) if out else "Serie"


def _cierre_serie(plan) -> str:
    """Instrucción para el FINAL de un capítulo: adelantar EXACTAMENTE la siguiente parte,
    o cerrar la serie si es la última. Nunca dejar que Gemini adivine el siguiente tema."""
    parte, total = plan.get("serie_parte") or "", plan.get("serie_total") or ""
    siguiente = plan.get("serie_siguiente") or ""
    try:
        ultima = bool(total) and int(parte) >= int(total)
    except ValueError:
        ultima = False
    if ultima:
        return ("Es el ÚLTIMO capítulo: al final CIERRA la serie (resume en 1 frase lo que ya "
                "sabe hacer quien la vio completa). PROHIBIDO decir que viene otra parte; el "
                "llamado es a seguir la cuenta para la próxima serie.\n")
    if siguiente:
        try:
            num = f"Parte {int(parte) + 1}"
        except ValueError:
            num = "siguiente parte"
        return (f"Al final adelanta la {num} con EXACTAMENTE este tema, resumido en máximo 8 "
                f"palabras (PROHIBIDO prometer otro tema): {siguiente}.\n")
    return ("Al final di que viene la siguiente parte SIN decir de qué trata (no lo sabes; "
            "PROHIBIDO inventarlo).\n")


def calendario_linea(plan) -> str:
    """Línea lista para el prompt. Si hay SERIE forzada, emite la directiva de la
    serie (Parte N, qué toca hoy, qué NO repetir). Si no, y hay golpe de temporada,
    pasa el tema + el ROL del golpe para que cada golpe sea distinto."""
    # --- SERIE forzada ---
    if plan.get("serie_tema"):
        if not plan.get("serie_parte"):
            linea = (f"TEMA FORZADO DE HOY (ignora el pilar normal): \"{plan['serie_tema']}\". "
                     f"Es un video SUELTO: PROHIBIDO decir 'parte', 'capítulo', 'serie' o "
                     f"número de parte, y PROHIBIDO decir que 'viene la siguiente parte'.\n"
                     f"Si toca un concepto, explica el PORQUÉ con un mecanismo causa → efecto y un "
                     f"ejemplo cotidiano de México, no solo QUÉ es.\n")
        else:
            etiqueta = plan.get("serie_etiqueta") or f"Parte {plan['serie_parte']}"
            linea = (f"SERIE (hoy IGNORA el pilar normal): esto es la {etiqueta} de una serie "
                     f"sobre \"{plan['serie_tema']}\". Debe sentirse CONTINUACIÓN, no un video suelto: "
                     f"di que es la {etiqueta} en el PRIMER bloque, DESPUÉS del gancho (el hook "
                     f"NUNCA empieza con 'Parte N': los primeros segundos son para enganchar).\n"
                     f"{_cierre_serie(plan)}"
                     f"La mención de la parte va en MÁXIMO 6 palabras, pegada al valor y con el número "
                     f"CORRECTO ({etiqueta}). PROHIBIDO el preámbulo de serie ('conceptos que "
                     f"nadie te explicó', 'empecemos por lo básico'): cada segundo cuenta.\n"
                     f"Si toca un concepto, explica el PORQUÉ con un mecanismo causa → efecto y un "
                     f"ejemplo cotidiano de México, no solo QUÉ es.\n")
        if plan.get("serie_subtema"):
            linea += f"Lo que toca EXACTAMENTE hoy (no te desvíes): {plan['serie_subtema']}.\n"
        if plan.get("serie_anterior"):
            linea += (f"Ya se cubrió en partes anteriores (PROHIBIDO repetirlo, solo puedes "
                      f"referirlo en 1 frase): {plan['serie_anterior']}.\n")
        return linea

    tema, peso = plan.get("cal_tema"), plan.get("cal_peso")
    if not tema:
        return ""
    instr = plan.get("evento_instruccion", "")
    beat = plan.get("evento_beat", "")
    linea = f"TEMA DE TEMPORADA (hoy PRIORÍZALO por encima del pilar): {tema}.\n"
    if beat:
        linea += f"Rol de hoy en la cuenta regresiva ({beat}): {instr}\n"
    return linea


def pilar_del_dia(today=None, offset=0):
    return plan_del_dia(today, offset)["categoria_nombre"]


_VACIAS = {"de", "la", "el", "los", "las", "y", "en", "tu", "tus", "para", "con", "por", "que",
           "como", "vs", "del", "al", "un", "una", "sin", "mas", "metodo", "dinero", "pesos",
           "cuenta", "cuando", "tips", "truco", "error", "mito", "guia", "paso", "sobre", "hacer",
           # palabras de PILAR (demasiado generales para bloquear un ángulo):
           "ahorro", "ahorrar", "deuda", "deudas", "banco", "bancos", "tarjeta", "credito",
           "invertir", "inversion", "pagar", "gastos", "interes", "intereses", "mexico", "apps"}


def _palabras(t: str):
    import re
    import unicodedata
    t = unicodedata.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {w for w in re.findall(r"[a-z0-9]+", t) if len(w) >= 5 and w not in _VACIAS}


def _ya_usado(angulo: str, usados) -> bool:
    """True si el ángulo comparte una palabra clave con un concepto reciente
    ('bola de nieve vs avalancha' vs 'metodo avalancha deudas' -> 'avalancha')."""
    pa = _palabras(angulo)
    return any(pa & _palabras(u) for u in usados)


def avoid_text(recientes, limite=60, conceptos=None, serie=None):
    """Bloque de texto para el prompt con los temas y CONCEPTOS a NO repetir.
    serie: capítulos de la miniserie que aún no salen (el diario NO se les adelanta)."""
    out = ""
    if serie:
        out += ("\nTEMAS QUE YA VIENEN EN LAS MINISERIES PROGRAMADAS (PROHIBIDO tocarlos hoy, "
                "ni con otro ángulo, otras palabras u otro formato; elige un tema claramente "
                "distinto):\n- " + "\n- ".join(serie) + "\n")
    if recientes:
        lista = "; ".join(recientes[-limite:])
        out += ("\nTEMAS YA PUBLICADOS RECIENTEMENTE (está PROHIBIDO repetirlos; "
                f"elige un ángulo o subtema claramente distinto):\n{lista}\n")
    if conceptos:
        out += ("CONCEPTOS YA EXPLICADOS (PROHIBIDO volver a explicarlos aunque cambies las palabras, "
                "el ejemplo o el formato; ej.: si ya salió 'método avalancha', no hagas 'paga primero "
                f"la deuda más cara'):\n{'; '.join(conceptos[-80:])}\n")
    return out