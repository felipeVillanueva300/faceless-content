import os
import re
import requests

PEXELS_KEY = os.environ.get("PEXELS_API_KEY", "").strip()
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
SOURCES = [s.strip().lower() for s in
           os.environ.get("BROLL_SOURCES", "pexels,pixabay").split(",") if s.strip()]


def _download(url: str, out_path: str) -> str | None:
    dl = requests.get(url, timeout=120, stream=True)
    dl.raise_for_status()
    with open(out_path, "wb") as f:
        for chunk in dl.iter_content(chunk_size=1 << 16):
            f.write(chunk)
    return out_path


_DINERO_FISICO = {
    "money", "cash", "banknote", "banknotes", "bill", "bills",
    "currency", "currencies", "peso", "pesos", "dollar", "dollars", "euro", "euros",
    "coin", "coins", "wad", "argentina", "argentine", "argentinian", "usd",
}
_BLOQUEO_RESULTADOS = {
    "money", "cash", "banknote", "banknotes", "bill", "bills", "currency", "coin", "coins",
    "dollar", "dollars", "usd", "euro", "euros", "peso", "pesos", "argentina", "argentine",
    "argentinian", "rupee", "rupees", "yen", "yuan", "ruble", "rubles", "pound", "pounds",
    "sterling", "reais", "lira", "franc", "flag",
} | {w.strip().lower() for w in os.environ.get("BROLL_BLOCK", "").split(",") if w.strip()}


def limpiar_escena(desc: str) -> str:
    """Quita de la escena las palabras de dinero físico. Si quitó alguna, añade
    'savings' una vez para no perder el sentido. Ej:
      'money under mattress'  -> 'savings under mattress'
      'counting cash hands'   -> 'savings counting hands'
      'credit card hand'      -> 'credit card hand' (sin cambios)"""
    import re
    pals = (desc or "").split()
    limpias, quito = [], False
    for p in pals:
        base = re.sub(r"[^a-z]", "", p.lower())
        if base in _DINERO_FISICO:
            quito = True
            continue
        limpias.append(p)
    if quito:
        limpias = ["savings"] + limpias
    out = " ".join(limpias).strip()
    return out or "personal finance planning"


# IDs concretos que nunca queremos (ej. el carrito con notas en alemán). Separados por coma.
_IDS_BLOQUEADOS = {x.strip() for x in os.environ.get("BROLL_BLOCK_IDS", "").split(",") if x.strip()}
# Entre cuántos resultados buenos se elige al azar (1 = siempre el primero, como antes).
TOP_N = max(1, int(os.environ.get("BROLL_TOP_N", "5")))


def _bloqueado(texto: str) -> bool:
    import re
    palabras = set(re.split(r"[^a-z]+", (texto or "").lower()))
    return bool(palabras & _BLOQUEO_RESULTADOS)


def _best_vertical(candidatos):
    """De una lista de dicts {link,width,height}, elige el archivo que se verá NÍTIDO
    en 1080x1920. El fondo se escala hasta cubrir 1920 de alto, así que:
      - prefiere verticales (alto >= ancho);
      - dentro de ellos, el MÁS CHICO que ya tenga >= 1920 de alto (nítido y ligero);
      - si ninguno llega a 1920, el más grande que haya (se estira lo menos posible).
    Antes se tomaba 'el más cercano a 1920', y un horizontal 1920x1080 salía estirado
    1.8x (borroso)."""
    if not candidatos:
        return None
    verticales = [c for c in candidatos if (c.get("height") or 0) >= (c.get("width") or 0)]
    pool = verticales or candidatos
    suficientes = [c for c in pool if (c.get("height") or 0) >= 1920]
    if suficientes:
        suficientes.sort(key=lambda c: c.get("height") or 0)
        return suficientes[0]["link"]
    pool.sort(key=lambda c: c.get("height") or 0, reverse=True)
    return pool[0]["link"] if pool else None


VISION_ON = os.environ.get("BROLL_VISION", "1").strip().lower() in ("1", "true", "yes")
VISION_MODEL = os.environ.get("BROLL_VISION_MODEL", "gemini-3.5-flash-lite").strip()
VISION_TRIES = max(1, int(os.environ.get("BROLL_VISION_TRIES", "3")))
VISION_FALLBACK = os.environ.get("BROLL_VISION_FALLBACK", "gemini-3.6-flash").strip()
VISION_TIMEOUT = int(os.environ.get("BROLL_VISION_TIMEOUT", "60"))   # segundos por revisión
MIN_LUMA = float(os.environ.get("BROLL_MIN_LUMA", "60"))


def _luma_cuadros(cuadros):
    """Brillo promedio (0-255) de los cuadros JPG. None si no se puede medir."""
    try:
        import io
        from PIL import Image, ImageStat
        vals = [ImageStat.Stat(Image.open(io.BytesIO(c)).convert("L")).mean[0] for c in cuadros]
        return sum(vals) / len(vals) if vals else None
    except Exception:
        return None
_FFMPEG = os.environ.get("FFMPEG_BIN", "ffmpeg")
# Tema del video (título): main.py lo pone antes de buscar clips, para que la revisión con
# visión sepa el TONO correcto aunque la escena pedida sea neutra ("incoming call phone").
TEMA_VIDEO = ""

_VISION_PROMPT = """Eres revisor de fondos de video para una cuenta de finanzas de MÉXICO.
Te doy 2 cuadros del MISMO clip. Marca "rechazar": true si en CUALQUIERA se ve:
- billetes, monedas o efectivo (de cualquier país);
- letreros, carteles, notas o texto legible en un idioma que NO sea español
  (ej. alemán, tailandés, chino, ruso, francés). Texto CHICO en inglés dentro de una app o
  pantalla sí se permite; letreros de tienda o calle en inglés NO; un TÍTULO o una frase en
  inglés que se alcance a leer en una pantalla (ej. el encabezado de una página web en una
  laptop) tampoco;
- una palabra o frase en inglés GRANDE que domine el cuadro (ej. "BUDGET" o "SAVINGS"
  a pantalla completa en un celular);
- documentos oficiales o formularios de otro país (ej. formularios de impuestos de EE.UU.);
- banderas de otro país;
- personas haciendo algo claramente AJENO a dinero, compras, trabajo, casa o tecnología
  (maquillarse, parches o mascarillas faciales, hacer ejercicio, bailar);
- criptomonedas (Bitcoin, logos cripto) o apps de trading con velas y botones BUY/SELL,
  SALVO que la escena pedida hable de inversión, bolsa o cripto;
- el TONO contradice la escena pedida o el TEMA del video: gente riendo, celebrando o muy
  sonriente cuando la escena o el tema son de preocupación, fraude, estafa, robo, deuda,
  multa o un problema; y si la escena pedida es de preocupación (worried, stressed,
  anxious, sad, upset), también una persona que sonríe aunque sea poco o se ve relajada;
- cigarros, alcohol (botellas, latas de cerveza, gente brindando o tomando) o anuncios y
  marcas de tabaco, alcohol o apuestas, aunque estén al fondo (ej. un letrero de Marlboro);
- gente con la cara tapada (pasamontañas, capucha y cubrebocas negro): parece un asalto;
- pantallas verdes de edición (chroma key: pantalla o fondo verde liso, a veces con marcas de
  seguimiento o cruces): es material para editar, no una escena terminada.
- gente sin camisa o con el torso descubierto, en ropa interior, traje de baño, bata o ropa
  de dormir (camisón, pijama), o acostada en la cama con poca ropa: no va con una cuenta de
  finanzas;
- caricaturas, personajes animados o 3D, o ilustraciones (se ven baratos y no son reales);
- la pantalla o el logo de un servicio que NO tiene que ver con el tema ocupa buena parte
  del cuadro (Netflix, apps de comida a domicilio, redes sociales, videojuegos);
- el clip no se parece EN NADA a la escena pedida (ej. se pidió "worried woman phone call"
  y se ve una app de edición de video en un celular sobre un soporte).
Si no ves nada de eso, "rechazar": false.
Responde SOLO JSON: {"rechazar": true|false, "motivo": "máx 8 palabras"}"""


def _frames(path: str):
    """Saca 2 cuadros JPG chicos (20% y 60% del clip). Devuelve lista de bytes."""
    import subprocess
    import tempfile
    base, ext = os.path.splitext(_FFMPEG)
    probe = (os.path.join(os.path.dirname(_FFMPEG), "ffprobe" + ext)
             if os.path.dirname(_FFMPEG) else "ffprobe")
    try:
        out = subprocess.run([probe, "-v", "quiet", "-show_entries", "format=duration",
                              "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=30)
        dur = float(out.stdout.strip() or 0) or 5.0
    except Exception:
        dur = 5.0
    cuadros = []
    for frac in (0.2, 0.6):
        tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
        try:
            subprocess.run([_FFMPEG, "-v", "error", "-y", "-ss", f"{dur * frac:.2f}", "-i", path,
                            "-frames:v", "1", "-vf", "scale=512:-2", tmp],
                           check=True, timeout=60)
            with open(tmp, "rb") as f:
                cuadros.append(f.read())
        except Exception:
            pass
        finally:
            try:
                os.remove(tmp)
            except Exception:
                pass
    return cuadros


def _transitorio(e) -> bool:
    msg = str(e)
    return any(m in msg for m in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED",
                                   "500", "INTERNAL", "overloaded", "high demand"))


def _vision_ok(path: str, etiqueta: str, escena: str = "") -> bool:
    """True si el clip se puede usar. Reintenta ante 503/429 y prueba el modelo de
    respaldo; solo si todo falla devuelve True (no bloquea el video)."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not (VISION_ON and key):
        return True
    cuadros = _frames(path)
    if not cuadros:
        return True
    import json
    import time
    from google import genai
    from google.genai import types
    from src import gemini
    client = gemini.cliente(key, timeout_s=VISION_TIMEOUT)   # un clip no puede colgar el video
    partes = [types.Part.from_bytes(data=c, mime_type="image/jpeg") for c in cuadros]
    prompt = _VISION_PROMPT + (f"\nLa escena pedida era: \"{escena}\"." if escena else "")
    if TEMA_VIDEO:
        prompt += f"\nEl tema del video es: \"{TEMA_VIDEO}\"."
    modelos = [m for m in (VISION_MODEL, VISION_FALLBACK) if m]
    modelos = list(dict.fromkeys(modelos))          # sin duplicados
    ultimo = None
    for mi, modelo in enumerate(modelos):
        for intento in range(2):                    # 2 intentos por modelo
            try:
                resp = client.models.generate_content(
                    model=modelo,
                    contents=partes + [prompt],
                    config=types.GenerateContentConfig(temperature=0,
                                                       response_mime_type="application/json"),
                )
                txt = (resp.text or "").strip()
                data = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
                extra = f" [{modelo}]" if mi > 0 else ""
                if data.get("rechazar"):
                    print(f"    visión RECHAZA {etiqueta}{extra}: {data.get('motivo', '')}")
                    return False
                print(f"    visión OK {etiqueta}{extra}")
                return True
            except Exception as e:
                ultimo = e
                if not _transitorio(e):
                    break                           # error no transitorio: siguiente modelo
                if intento == 0:
                    time.sleep(5)
        if mi + 1 < len(modelos):
            print(f"    (visión: '{modelo}' saturado, pruebo '{modelos[mi + 1]}')")
    print(f"    (visión no disponible tras reintentos, se acepta {etiqueta}: {str(ultimo)[:120]})")
    return True


OCR_ON = os.environ.get("BROLL_OCR", "1").strip().lower() in ("1", "true", "yes")
OCR_MIN_CONF = float(os.environ.get("BROLL_OCR_MIN_CONF", "60"))
OCR_FRASE = int(os.environ.get("BROLL_OCR_FRASE", "2"))
OCR_TOTAL = int(os.environ.get("BROLL_OCR_TOTAL", "3"))
_TESSERACT = os.environ.get("TESSERACT_BIN", "tesseract")
_OCR_FALTA = False

_INGLES = frozenset("""
the and for you your yours with this that these those from what how why when where who whom
whose which will would could should shall might must have had having are was were been being
our ours their theirs they them his her hers she him its not but all any more most some such
than then there here into onto over under about after before between through during without
within because just also very each every other another both either neither only same too off
out upon again ever never always often still yet while until since though although whether
already almost enough quite rather really soon today tonight tomorrow yesterday now
work works working worked get gets got make makes made take takes took know knows see look
looks want wants need needs find give tell call try ask feel become leave put mean keep let
begin seem help hear play run move live believe bring happen write sit stand lose pay meet
include continue learn change lead understand watch follow stop create speak read spend grow
open walk win offer remember love consider appear buy wait serve send expect build stay fall
reach remain suggest raise pass sell require report decide pull choose save check click sign
join start share shop order book apply submit download upload subscribe search contact news
people time year years way day days thing things man woman women men child children world
life hand part place case week company system program question government number night point
water room mother area money story fact month lot right study eye job word business issue side
kind head house service friend father power hour game line member law car city community name
team minute idea kid body information back parent face others level office door health person
art war history party result morning reason research girl guy moment air teacher force
education welcome thank thanks please coming best good great first last long little old big
high different small large next early young important few public bad able free new better easy
hard sure true full special closed available budget tax taxes income savings saving bank loan
loans debt card cards cash payment bills invoice balance account deposit withdraw transfer
price prices cost costs deal deals discount shipping delivery store street market insurance
retirement mortgage rent salary wage wages financial finance invest investing investment stock
stocks profit growth wealth rich poor spending expenses monthly weekly yearly daily adoption
adoptions family families school happy birthday coffee exit danger warning caution parking
entrance push sales accounting summary statement overview revenue expense quarterly
analysis chart dashboard
""".split())


def _dur_clip(path: str) -> float:
    base, ext = os.path.splitext(_FFMPEG)
    probe = (os.path.join(os.path.dirname(_FFMPEG), "ffprobe" + ext)
             if os.path.dirname(_FFMPEG) else "ffprobe")
    import subprocess
    try:
        out = subprocess.run([probe, "-v", "quiet", "-show_entries", "format=duration",
                              "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip() or 0) or 5.0
    except Exception:
        return 5.0


def _ingles_en_tsv(tsv: str) -> list:
    """Salida TSV de Tesseract -> palabras en inglés que delatan texto extranjero, o []."""
    import re
    por_renglon, todas = {}, set()
    for ln in (tsv or "").splitlines()[1:]:
        c = ln.split("\t")
        if len(c) < 12 or not c[11].strip():
            continue
        try:
            conf = float(c[10])
        except ValueError:
            continue
        w = re.sub(r"[^a-z]", "", c[11].lower())
        if conf < OCR_MIN_CONF or len(w) < 3 or w not in _INGLES:
            continue
        por_renglon.setdefault((c[2], c[3], c[4]), set()).add(w)
        todas.add(w)
    frase = max((len(v) for v in por_renglon.values()), default=0)
    if frase >= OCR_FRASE or len(todas) >= OCR_TOTAL:
        return sorted(todas)
    return []


def texto_en_ingles(path: str) -> list:
    """Lee 2 cuadros de los primeros segundos (es la parte del clip que se usa) a 2160 px de
    ancho y devuelve las palabras en inglés si hay texto extranjero; [] si está limpio, si el
    OCR está apagado o si Tesseract no está instalado."""
    global _OCR_FALTA
    if not OCR_ON or _OCR_FALTA:
        return []
    import shutil
    import subprocess
    import tempfile
    if shutil.which(_TESSERACT) is None and not os.path.isfile(_TESSERACT):
        _OCR_FALTA = True
        print("    (OCR de texto en inglés no disponible: falta tesseract-ocr; sigo sin ese filtro)")
        return []
    dur = _dur_clip(path)
    tiempos = sorted({round(min(t, max(0.0, dur - 0.2)), 2) for t in (1.0, 4.0)})
    for t in tiempos:
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False).name
        try:
            subprocess.run([_FFMPEG, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path,
                            "-frames:v", "1", "-vf", "scale=2160:-2:flags=lanczos,format=gray",
                            tmp], check=True, timeout=60)
            p = subprocess.run([_TESSERACT, tmp, "stdout", "-l", "eng", "--psm", "6", "tsv"],
                               capture_output=True, timeout=90)
            hallado = _ingles_en_tsv(p.stdout.decode("utf-8", "ignore"))
            if hallado:
                return hallado
        except Exception as e:
            print(f"    (OCR falló en un cuadro: {str(e)[:100]})")
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    return []


_USADOS = set()
_RECHAZADOS = set()     # clips ya descartados en esta corrida: no se vuelven a bajar


def _clave(fuente: str, cid) -> str:
    return f"{fuente.lower()}:{cid}" if cid is not None else ""


def _probar_candidatos(candidatos, out_path: str, fuente: str, keywords: str):
    """candidatos: lista de (id, link). Prueba en orden: descarga, revisa brillo, texto en
    inglés (OCR) y visión, y devuelve el primero que pase. Máximo VISION_TRIES descargas."""
    candidatos = [(cid, link) for cid, link in candidatos
                  if _clave(fuente, cid) not in _USADOS and _clave(fuente, cid) not in _RECHAZADOS]
    for cid, link in candidatos[:VISION_TRIES]:
        etiqueta = f"{fuente} #{cid}" if cid is not None else fuente
        try:
            _download(link, out_path)
        except Exception as e:
            print(f"    (descarga falló {etiqueta}: {e})")
            continue
        luma = _luma_cuadros(_frames(out_path))
        if luma is not None and luma < MIN_LUMA:
            print(f"    clip muy oscuro, se descarta {etiqueta} (brillo {luma:.0f} < {MIN_LUMA:.0f})")
            continue
        ingles = texto_en_ingles(out_path)
        if ingles:
            print(f"    texto en inglés, se descarta {etiqueta}: {' '.join(ingles[:5])}")
            if cid is not None:
                _RECHAZADOS.add(_clave(fuente, cid))
            continue
        if _vision_ok(out_path, etiqueta, keywords):
            print(f"    b-roll ({etiqueta}) para '{keywords}'")
            if cid is not None:
                _USADOS.add(_clave(fuente, cid))
            return out_path
        if cid is not None:
            _RECHAZADOS.add(_clave(fuente, cid))
    return None


def _orden_aleatorio(buenos):
    """Los TOP_N primeros en orden aleatorio, luego el resto (respaldo si la visión
    rechaza varios)."""
    import random
    top = list(buenos[:TOP_N])
    random.shuffle(top)
    return top + list(buenos[TOP_N:])


def _from_pexels(keywords: str, out_path: str) -> str | None:
    if not PEXELS_KEY:
        return None
    r = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": PEXELS_KEY},
        params={"query": keywords, "orientation": "portrait",
                "size": "medium", "per_page": 15},
        timeout=30,
    )
    r.raise_for_status()
    buenos = []
    for v in r.json().get("videos", []):
        firma = " ".join([v.get("url") or ""] + [str(t) for t in (v.get("tags") or [])])
        if _bloqueado(firma) or str(v.get("id")) in _IDS_BLOQUEADOS:
            continue
        files = [{"link": f["link"], "width": f.get("width"), "height": f.get("height")}
                 for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"]
        best = _best_vertical(files)
        if best:
            buenos.append((v.get("id"), best))
    if not buenos:
        return None
    # Al azar entre los TOP_N primeros, y cada uno pasa por la revisión con visión.
    return _probar_candidatos(_orden_aleatorio(buenos), out_path, "Pexels", keywords)


def _from_pixabay(keywords: str, out_path: str) -> str | None:
    if not PIXABAY_KEY:
        return None
    r = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": PIXABAY_KEY, "q": keywords, "per_page": 10, "safesearch": "true"},
        timeout=30,
    )
    r.raise_for_status()
    hits = []
    for hit in r.json().get("hits", []):
        if _bloqueado(f"{hit.get('tags', '')} {hit.get('pageURL', '')}"):
            continue
        vids = hit.get("videos", {})
        cands = [{"link": v.get("url"), "width": v.get("width"), "height": v.get("height")}
                 for v in vids.values() if v.get("url")]
        if cands:
            hits.append((hit.get("id"), cands))
    # Pixabay no filtra por orientación: primero los hits que tengan versión vertical
    hits.sort(key=lambda h: 0 if any((c.get("height") or 0) >= (c.get("width") or 0)
                                     for c in h[1]) else 1)
    buenos = [(hid, b) for hid, b in ((hid, _best_vertical(c)) for hid, c in hits) if b]
    if not buenos:
        return None
    return _probar_candidatos(_orden_aleatorio(buenos), out_path, "Pixabay", keywords)


_FETCHERS = {"pexels": _from_pexels, "pixabay": _from_pixabay}

# Clip fijo en la escena: "pexels:8553604" o "pixabay:3627". Sirve para rehacer un video
# (por ejemplo, solo para corregir la voz) con los MISMOS fondos que ya se revisaron: se baja
# ese clip directo, sin búsqueda ni revisión con visión, y sin importar si ya se usó otro día.
_FIJO_RE = re.compile(r"^\s*(pexels|pixabay)\s*[:#]\s*(\d+)\s*$", re.IGNORECASE)
_FIJOS_BAJADOS = set()   # cada clip fijo se baja una vez por video; repetirlo = acercamiento


def _fetch_fijo(fuente: str, cid: str, out_path: str) -> str | None:
    clave = _clave(fuente, cid)
    if clave in _FIJOS_BAJADOS:
        return None
    if fuente == "pexels":
        if not PEXELS_KEY:
            return None
        r = requests.get(f"https://api.pexels.com/videos/videos/{cid}",
                         headers={"Authorization": PEXELS_KEY}, timeout=30)
        r.raise_for_status()
        files = [{"link": f["link"], "width": f.get("width"), "height": f.get("height")}
                 for f in r.json().get("video_files", []) if f.get("file_type") == "video/mp4"]
    else:
        if not PIXABAY_KEY:
            return None
        r = requests.get("https://pixabay.com/api/videos/",
                         params={"key": PIXABAY_KEY, "id": cid}, timeout=30)
        r.raise_for_status()
        hits = r.json().get("hits", [])
        vids = (hits[0].get("videos") or {}) if hits else {}
        files = [{"link": v.get("url"), "width": v.get("width"), "height": v.get("height")}
                 for v in vids.values() if v.get("url")]
    link = _best_vertical(files)
    if not link:
        return None
    _download(link, out_path)
    _FIJOS_BAJADOS.add(clave)
    _USADOS.add(clave)
    print(f"    b-roll fijo ({fuente} #{cid})")
    return out_path


def fetch_broll(keywords: str, out_path: str) -> str | None:
    fijo = _FIJO_RE.match(keywords or "")
    if fijo:
        try:
            return _fetch_fijo(fijo.group(1).lower(), fijo.group(2), out_path)
        except Exception as e:
            print(f"    (clip fijo {keywords} falló: {e})")
            return None

    fuentes = [s for s in SOURCES if s in _FETCHERS] or list(_FETCHERS)
    algun_key = PEXELS_KEY or PIXABAY_KEY
    if not algun_key:
        print("    (sin PEXELS_API_KEY ni PIXABAY_API_KEY: uso fondo degradado)")
        return None

    for fuente in fuentes:
        try:
            res = _FETCHERS[fuente](keywords, out_path)
            if res:
                return res
        except Exception as e:
            print(f"    ({fuente} falló: {e})")

    print(f"    (sin b-roll para '{keywords}' en {fuentes}: fondo degradado)")
    return None


def fetch_broll_scenes(scenes, out_dir: str, max_scenes: int = 4):
    import os
    escenas = [s.strip() for s in (scenes or []) if s and s.strip()][:max_scenes]
    if not escenas:
        return []
    if not (PEXELS_KEY or PIXABAY_KEY):
        print("    (sin API keys de b-roll: fondo degradado)")
        return []

    fuentes = [s for s in SOURCES if s in _FETCHERS] or list(_FETCHERS)
    rutas, vistos = [], set()
    for i, kw in enumerate(escenas):
        destino = os.path.join(out_dir, f"broll_{i}.mp4")
        bajado = None
        for fuente in fuentes:
            try:
                res = _FETCHERS[fuente](kw, destino)
            except Exception as e:
                print(f"    ({fuente} falló en escena '{kw}': {e})")
                res = None
            if res and os.path.isfile(res):
                firma = os.path.getsize(res)
                if firma in vistos:
                    continue
                vistos.add(firma)
                bajado = res
                break
        if bajado:
            rutas.append(bajado)
        else:
            print(f"    (escena '{kw}' sin clip usable; se salta)")
    print(f"    b-roll multi-escena: {len(rutas)}/{len(escenas)} clips")
    return rutas