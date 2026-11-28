import os
import asyncio
import edge_tts
from edge_tts import communicate as _ec
from edge_tts import constants as _ek

VOICE = os.environ.get("TTS_VOICE", "es-MX-JorgeNeural")
RATE = os.environ.get("TTS_RATE", "+0%")
PITCH = os.environ.get("TTS_PITCH", "+0Hz")


_PRONUNCIA_BASE = {"SPEI": "spéi", "CoDi": "códi", "CODI": "códi", "CLABE": "clábe"}

PRONUNCIA_JSON = os.environ.get("PRONUNCIA_JSON", "pronunciacion.json")


def tabla_pronunciacion(incluir_json: bool = True) -> dict:
    """Base + pronunciacion.json ("terminos") + variable TTS_PRONUNCIA ("A=b;C=d").
    Lo de más abajo gana si una palabra se repite."""
    import json
    tabla = dict(_PRONUNCIA_BASE)
    if incluir_json:
        try:
            with open(PRONUNCIA_JSON, encoding="utf-8") as f:
                data = json.load(f) or {}
            for k, v in (data.get("terminos") or {}).items():
                if k and not k.startswith("_") and isinstance(v, str) and v.strip():
                    tabla[k.strip()] = v.strip()
        except FileNotFoundError:
            pass
        except Exception as e:
            print(f"    ({PRONUNCIA_JSON} no se pudo leer: {e}; sigo con la tabla base)")
    for par in os.environ.get("TTS_PRONUNCIA", "").split(";"):
        if "=" in par:
            k, v = par.split("=", 1)
            if k.strip():
                tabla[k.strip()] = v.strip()
    return tabla


def _pronunciar(text: str, tabla: dict = None) -> str:
    """Cambia cada palabra del diccionario por cómo se debe DECIR. Palabra completa y
    respetando mayúsculas ("app" no toca "apple" ni "happy"). Una sola pasada: lo que ya se
    reemplazó no se vuelve a reemplazar."""
    import re
    tabla = tabla_pronunciacion() if tabla is None else tabla
    if tabla:
        claves = sorted(tabla, key=len, reverse=True)      # "apps" antes que "app"
        patron = re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in claves) + r")(?!\w)")
        text = patron.sub(lambda m: tabla[m.group(1)], text)
    text = re.sub(r"(\$\s?\d[\d,\.]*)\s*(?:pesos|mxn|m\.n\.)(?![a-záéíóú])", r"\1", text,
                  flags=re.IGNORECASE)
    text = _reglas_habladas(text)
    return text


def _reglas_habladas(text: str) -> str:
    """Cifras con diagonal que la voz leería mal ("barra" o como fecha):
      '50/30/20' -> 'cincuenta, treinta, veinte'   (porcentajes que suman 100)
      '80/20'    -> 'ochenta, veinte'
      '24/7'     -> 'veinticuatro siete'
    Solo cambia lo que oye la voz: el subtítulo y las cards siguen diciendo 50/30/20."""
    import re
    from src.subtitles import _num_a_palabras
    text = re.sub(r"(?<![\d/])24\s*/\s*7(?![\d/])", "veinticuatro siete", text)

    def _regla(m):
        nums = [int(g) for g in m.groups() if g]
        if sum(nums) != 100:
            return m.group(0)
        return ", ".join(_num_a_palabras(n) for n in nums)

    return re.sub(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{1,2}))?(?![\d/])", _regla, text)


_DEFAULT_LIB = getattr(_ec, "WSS_URL", "")
_ENDPOINT_OK = None
TTS_REINTENTOS = int(os.environ.get("TTS_REINTENTOS", "3"))


def _endpoints() -> list:
    tok = getattr(_ek, "TRUSTED_CLIENT_TOKEN", "6A5AA1D4EAFF4E9FB37E23D68491D6F4")
    nuevo = ("wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
             f"?Ocp-Apim-Subscription-Key={tok}")
    viejo = ("wss://speech.platform.bing.com/consumer/speech/synthesize/readaloud/edge/v1"
             f"?TrustedClientToken={tok}")
    de_la_lib = _DEFAULT_LIB if _DEFAULT_LIB not in (nuevo, viejo) else ""
    out = []
    for u in (os.environ.get("TTS_WSS_URL", "").strip(), _ENDPOINT_OK, de_la_lib, nuevo, viejo):
        if u and u not in out:
            out.append(u)
    return out


def _host(url: str) -> str:
    return url.split("/")[2] if url.count("/") >= 2 else url


async def _synth_una(text: str, audio_path: str, url: str, voz: str = None):
    _ec.WSS_URL = url          # edge-tts arma la conexión con esta variable del módulo
    boundaries = []
    communicate = edge_tts.Communicate(text, voz or VOICE, rate=RATE, pitch=PITCH)
    with open(audio_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                boundaries.append((chunk["offset"], chunk["duration"], chunk["text"]))
    return boundaries


async def _synth(text: str, audio_path: str, voz: str = None):
    """Sintetiza con reintentos: 401/403/404 -> siguiente servidor; otros errores
    (503, sin audio, red) -> reintenta el mismo con espera de 5s, 10s, 20s."""
    global _ENDPOINT_OK
    text = _pronunciar(text)
    ultimo = None
    for url in _endpoints():
        for intento in range(max(1, TTS_REINTENTOS)):
            try:
                boundaries = await _synth_una(text, audio_path, url, voz)
            except Exception as e:
                ultimo = e
                status = getattr(e, "status", None)
                if status in (401, 403, 404):
                    print(f"    voz: {_host(url)} respondió {status}; pruebo otro servidor")
                    break
                if intento + 1 < max(1, TTS_REINTENTOS):
                    espera = 5 * (2 ** intento)
                    print(f"    voz: falló en {_host(url)} ({type(e).__name__}: "
                          f"{str(e)[:120]}); reintento en {espera}s")
                    await asyncio.sleep(espera)
                continue
            if _ENDPOINT_OK != url:
                print(f"    voz: servidor {_host(url)}")
                _ENDPOINT_OK = url
            print(f"    voz OK — {len(boundaries)} tiempos de palabra capturados "
                  f"(voz={voz or VOICE}, rate={RATE})")
            return boundaries
    raise RuntimeError(f"La voz (edge-tts) no respondió en ningún servidor. "
                       f"Último error: {type(ultimo).__name__}: {ultimo}") from ultimo


def synthesize(text: str, audio_path: str):
    """Genera el mp3 y devuelve la lista de (offset_100ns, duracion_100ns, palabra)."""
    return asyncio.run(_synth(text, audio_path))

def _duracion(path: str) -> float:
    """Duración real del audio en segundos (via ffprobe)."""
    import subprocess
    ff = os.environ.get("FFMPEG_BIN", "")
    probe = "ffprobe"
    if ff and os.path.isfile(ff):
        cand = os.path.join(os.path.dirname(ff), "ffprobe.exe")
        if os.path.isfile(cand):
            probe = cand
    try:
        out = subprocess.run(
            [probe, "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", path],
            capture_output=True, text=True, check=True,
        )
        return float(out.stdout.strip())
    except Exception:
        return 0.0


ULTIMO_LEAD = 0.0

# --- Diálogo: segunda voz para las frases «entre comillas» (ej. el estafador al teléfono) ---
# Solo si el guion trae "dialogo": true (main.py pone TTS_DIALOGO=1). La segunda voz suena
# "como por teléfono" (filtro de 300-3400 Hz). El subtítulo muestra el texto tal cual, con «».
VOZ2 = os.environ.get("TTS_VOZ2", "es-MX-DaliaNeural")
FILTRO_TEL = os.environ.get("TTS_VOZ2_FILTRO", "highpass=f=300,lowpass=f=3400,volume=1.15")


def DIALOGO_ON() -> bool:
    return os.environ.get("TTS_DIALOGO", "0").strip().lower() in ("1", "true", "yes")


def partes_dialogo(texto: str):
    """'Narra «dice otro» narra' -> [(narrador, 'Narra'), (voz2, 'dice otro'), (narrador, 'narra')]."""
    import re
    partes = []
    for m in re.finditer(r"«([^»]+)»|([^«]+)", texto or ""):
        if m.group(1) and m.group(1).strip():
            partes.append(("voz2", m.group(1).strip()))
        elif m.group(2) and m.group(2).strip(" ,;:"):
            partes.append(("narrador", m.group(2).strip()))
    return partes


def _synth_dialogo(texto: str, salida: str, out_dir: str, i: int):
    import subprocess
    ff = os.environ.get("FFMPEG_BIN", "ffmpeg")
    fmt = ["-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "48k"]
    sil = os.path.join(out_dir, f"dlg_{i}_sil.mp3")
    subprocess.run([ff, "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.18"] + fmt
                   + [sil], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    archivos = []
    for j, (quien, frase) in enumerate(partes_dialogo(texto)):
        crudo = os.path.join(out_dir, f"dlg_{i}_{j}_crudo.mp3")
        listo = os.path.join(out_dir, f"dlg_{i}_{j}.mp3")
        asyncio.run(_synth(frase, crudo, VOZ2 if quien == "voz2" else None))
        filtro = ["-af", FILTRO_TEL] if quien == "voz2" else []
        subprocess.run([ff, "-y", "-i", crudo] + filtro + fmt + [listo], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if archivos:
            archivos.append(sil)
        archivos.append(listo)
    lista = os.path.join(out_dir, f"dlg_{i}.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for a in archivos:
            f.write(f"file '{os.path.abspath(a)}'\n")
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista] + fmt + [salida],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"    diálogo en el bloque {i + 1}: {(len(archivos) + 1) // 2} partes "
          f"(segunda voz: {VOZ2}, con filtro de teléfono)")


def synthesize_segments(textos, out_dir):
    """Sintetiza CADA bloque de narración por separado, mide su duración REAL, y los
    une en un solo audio.mp3. Devuelve (ruta_audio_combinado, [duraciones_por_bloque]).

    Esto es lo que permite que el fondo cambie EXACTO cuando la voz pasa a ese bloque:
    no estimamos, medimos. Best-effort: si un bloque queda vacío, se omite.
    """
    import subprocess
    partes, duraciones = [], []
    for i, txt in enumerate(textos):
        txt = (txt or "").strip()
        if not txt:
            continue
        seg = os.path.join(out_dir, f"seg_{i}.mp3")
        if DIALOGO_ON() and "«" in txt:
            _synth_dialogo(txt, seg, out_dir, i)
        else:
            asyncio.run(_synth(txt, seg))
        d = _duracion(seg)
        if d <= 0:
            continue
        partes.append(seg)
        duraciones.append(d)

    if not partes:
        return None, []

    global ULTIMO_LEAD
    ULTIMO_LEAD = 0.0
    lead = float(os.environ.get("TTS_LEAD", "0.1"))
    if lead > 0:
        sil = os.path.join(out_dir, "seg_lead.mp3")
        ffb = os.environ.get("FFMPEG_BIN", "ffmpeg")
        try:
            subprocess.run([ffb, "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                            "-t", f"{lead:.2f}", "-c:a", "libmp3lame", "-b:a", "48k", sil],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            partes.insert(0, sil)
            ULTIMO_LEAD = _duracion(sil) or lead
            duraciones[0] += ULTIMO_LEAD
        except Exception:
            pass

    combinado = os.path.join(out_dir, "audio.mp3")
    if len(partes) == 1:
        # un solo bloque: cópialo tal cual
        import shutil
        shutil.copyfile(partes[0], combinado)
        return combinado, duraciones

    # concatenar los mp3 con el demuxer concat (sin recomprimir)
    lista = os.path.join(out_dir, "seglist.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for p in partes:
            f.write(f"file '{os.path.abspath(p)}'\n")
    ff = os.environ.get("FFMPEG_BIN", "ffmpeg")
    try:
        subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista,
                        "-c", "copy", combinado],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError:
        # respaldo: recomprimir si el copy falla (mp3 con params distintos)
        subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", lista,
                        "-c:a", "libmp3lame", "-q:a", "3", combinado],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    print(f"    voz por bloques: {len(partes)} bloques, "
          f"{sum(duraciones):.1f}s total")
    return combinado, duraciones