"""Pipeline diario: guion -> voz -> subtítulos -> b-roll -> video -> subir -> publicar."""
import os
import sys

from src import script_gen, tts, subtitles, video, uploader, publisher, broll, notify, history, graphics

BUILD = "build"

CARD_DUR = float(os.environ.get("CARD_DUR", "4.5"))
GRAPHIC_DUR = float(os.environ.get("GRAPHIC_DUR", "4.0"))


def _palabras(texto) -> list:
    """Palabras normalizadas: minúsculas, sin acentos, '$24,000' -> '24000'."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    t = re.sub(r"(?<=\d)[,.](?=\d{3}\b)", "", t)
    return re.findall(r"[a-z0-9]+", t)


def _coincide(tok: str, pal: str) -> bool:
    """Palabra COMPLETA; las de 3+ letras también como inicio de palabra
    ('art' -> 'artículo', 'cuenta' -> 'cuentas'), pero nunca a media palabra
    ('art' NO es 'parte'). Números y palabras cortas: solo iguales."""
    if tok.isdigit() or len(tok) < 3:
        return pal == tok
    return pal.startswith(tok)


def _pos_tokens(tokens, texto, minimo):
    """Fracción (0-1) del bloque donde empiezan 'minimo' palabras de la card juntas
    (en una ventana corta), o None si no aparecen."""
    pals = _palabras(texto)
    total = sum(len(p) for p in pals)
    if not pals or not tokens or not total:
        return None
    unicos = list(dict.fromkeys(tokens))
    ventana = len(unicos) + 2 
    for i, p in enumerate(pals):
        if not any(_coincide(t, p) for t in unicos):
            continue
        tramo = pals[i:i + ventana]
        n = sum(1 for t in unicos if any(_coincide(t, q) for q in tramo))
        if n >= minimo:
            return sum(len(q) for q in pals[:i]) / total
    return None


_VACIAS_CARD = {"que", "por", "para", "con", "los", "las", "del", "una", "uno", "sin",
                "tus", "mas", "hoy", "cada", "como", "este", "esta", "pero"}


def _distintivas(tokens) -> list:
    """Palabras de la card que sirven solas: números de 2+ dígitos y palabras de 4+ letras."""
    out = [t for t in dict.fromkeys(tokens)
           if (t.isdigit() and len(t) >= 2) or (not t.isdigit() and len(t) >= 4
                                                 and t not in _VACIAS_CARD)]
    return sorted(out, key=lambda t: (not t.isdigit(), -len(t)))


def _momento_mencion(claves, segmentos, beat=None):
    """Segundo en que la voz dice alguna de 'claves' (card o dato del gráfico).
    segmentos: [(texto, inicio, duración)] de cada bloque de voz.
    Busca por PALABRAS completas (antes buscaba letras sueltas y 'ART 48 BIS 2' se
    encontraba dentro de "parte" y la card salía en el gancho). Orden:
    1) todas las palabras de la card juntas (primero en el bloque del 'beat');
    2) al menos 2 de ellas juntas;
    3) una sola palabra distintiva, solo dentro del bloque del 'beat' si lo hay;
    4) el inicio del bloque del 'beat';  5) None (el que llama usa la posición fija)."""
    try:
        b = int(beat)
    except (TypeError, ValueError):
        b = 0
    tiene_beat = 1 <= b <= len(segmentos)
    orden = list(range(len(segmentos)))
    if tiene_beat:
        orden.remove(b - 1)
        orden.insert(0, b - 1)
    tok_claves = [t for t in (_palabras(c) for c in claves) if t]

    for nivel in ("todas", "dos"):
        for toks in tok_claves:
            minimo = len(set(toks)) if nivel == "todas" else 2
            if nivel == "dos" and len(set(toks)) <= 2:
                continue                  # con 1-2 palabras "dos" == "todas"
            for si in orden:
                texto, t0, d = segmentos[si]
                frac = _pos_tokens(toks, texto, minimo)
                if frac is not None:
                    return t0 + d * frac

    donde = [b - 1] if tiene_beat else orden
    for toks in tok_claves:
        for t in _distintivas(toks):
            for si in donde:
                texto, t0, d = segmentos[si]
                frac = _pos_tokens([t], texto, 1)
                if frac is not None:
                    return t0 + d * frac

    if tiene_beat and len(segmentos) > 1:
        return segmentos[b - 1][1] + 0.3
    return None


def _ventanas(items, dur, minimo=1.5):
    """items: [(inicio, dict)] -> ajusta inicio/fin: sin tapar el hook ni el cierre
    'SÍGUEME', sin encimarse entre sí y con una duración mínima legible."""
    from src.video import HOOK_DUR, OUTRO_DUR
    limite = dur - OUTRO_DUR - 0.1
    out, prev_fin = [], 0.0
    for st, largo, it in sorted(items, key=lambda x: x[0]):
        st = max(st - 0.6, HOOK_DUR + 0.1, prev_fin + 0.05)   # entra un poquito antes de oírse
        en = min(st + largo, limite)
        if en - st < minimo:
            continue
        it["start"], it["end"] = round(st, 2), round(en, 2)
        out.append(it)
        prev_fin = en
    return out

MAX_TOMA_SEG = float(os.environ.get("MAX_TOMA_SEG", "6"))
MAX_TOMAS_BLOQUE = int(os.environ.get("MAX_TOMAS_BLOQUE", "3"))
PUNCH_ZOOM = float(os.environ.get("PUNCH_ZOOM", "1.22"))

def _n_tomas(d: float) -> int:
    import math
    if MAX_TOMA_SEG <= 0:
        return 1
    return max(1, min(MAX_TOMAS_BLOQUE, math.ceil((d - 1.0) / MAX_TOMA_SEG)))


def _armar_tomas(escenas, escenas2, durs_bloque, respaldo_kw="personal finance"):
    """Devuelve [(toma, segundos)] para el fondo. Cada bloque de voz conserva su duración
    EXACTA (la imagen sigue cambiando justo cuando cambia la idea), pero si el bloque es largo
    se reparte en varias tomas:
      - toma 1: el clip del bloque (como antes);
      - toma 2: un clip DISTINTO ('scene2' del guion, o la misma escena sin repetir clip);
      - toma 3 / respaldo: 'punch-in' del clip 1 (acercamiento + otro momento del clip).
    Si un bloque se queda sin clip, usa un punch-in del anterior para no romper la sincronía."""
    from src import ai_image
    modo_ia = os.environ.get("AI_IMAGE_MODE", "off").strip().lower()
    ia_on = ai_image.ENABLED and modo_ia in ("mix", "always", "fallback")

    def _stock(esc, tag):
        return broll.fetch_broll(esc, os.path.join(BUILD, f"broll_{tag}.mp4"))

    def _ia(esc, tag):
        if not ai_image.ENABLED:
            return None
        img = ai_image.generate_image(esc, os.path.join(BUILD, f"ia_{tag}.png"))
        clip = video.image_to_clip(img, os.path.join(BUILD, f"ia_{tag}.mp4")) if img else None
        # La IA también se equivoca (un coche futurista para "queja en CONDUSEF"): misma
        # revisión con visión que los clips de Pexels/Pixabay.
        if clip and not broll._vision_ok(clip, f"IA {tag}", esc):
            return None
        return clip

    def _principal(esc, i):
        if modo_ia == "mix" and ai_image.ENABLED:
            # bloque par -> video real primero; impar -> IA primero. Respaldo cruzado.
            return (_stock(esc, i) or _ia(esc, i)) if i % 2 == 0 else (_ia(esc, i) or _stock(esc, i))
        if modo_ia == "always" and ai_image.ENABLED:
            return _ia(esc, i) or _stock(esc, i)
        return _stock(esc, i) or (_ia(esc, i) if ia_on else None)

    def _punch(ruta, ss):
        return {"path": ruta, "zoom": PUNCH_ZOOM, "ss": ss}

    tomas, banco = [], []          # banco = clips ya conseguidos (para bloques sin clip)
    for i, (esc, d) in enumerate(zip(escenas, durs_bloque)):
        k = _n_tomas(d)
        sub = d / k
        clip = _principal(esc, i)
        if not clip:
            if banco:
                # reusa clips ya bajados con acercamiento, sin repetir el de la toma anterior
                ultimo = tomas[-1][0] if tomas else None
                ultimo = ultimo["path"] if isinstance(ultimo, dict) else ultimo
                otros = [c for c in banco if c != ultimo] or banco
                print(f"    (bloque {i + 1} sin clip: {k} acercamiento(s) de clips anteriores)")
                for j in range(k):
                    tomas.append((_punch(otros[j % len(otros)], 2.0 + sub * j), sub))
            else:
                tomas.append((None, d))           # se rellena abajo con los que sí hay
            continue
        lista = [clip]
        es_ia = os.path.basename(clip).startswith("ia_")
        for j in range(1, k):
            extra = None
            if j == 1:
                esc2 = (escenas2[i] if i < len(escenas2) else "") or esc
                extra = _ia(esc2, f"{i}_{j}") if es_ia else _stock(esc2, f"{i}_{j}")
            lista.append(extra or _punch(clip, sub * j + 1.0))
        for t in lista:
            tomas.append((t, sub))
            if isinstance(t, str) and t not in banco:
                banco.append(t)
        if k > 1:
            print(f"    bloque {i + 1}: {d:.1f}s en {k} tomas de {sub:.1f}s")

    # Bloques iniciales sin clip: acercamientos de los clips que sí se consiguieron.
    if not banco:
        uno = broll.fetch_broll(broll.limpiar_escena(respaldo_kw), os.path.join(BUILD, "broll.mp4"))
        return [(uno, sum(durs_bloque))] if uno else []
    final = []
    for t, d in tomas:
        if t:
            final.append((t, d))
            continue
        k = _n_tomas(d)
        for j in range(k):
            final.append((_punch(banco[j % len(banco)], 3.0 + (d / k) * j), d / k))
    return final


def _write_summary(url, titulo, caption, publicado, errores=None):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    estado = "PUBLICADO" if publicado else "BORRADOR (no publicado)"
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"## {estado}\n\n")
            f.write(f"**Título:** {titulo}\n\n")
            f.write(f"**Video:** [ver/descargar]({url})\n\n")
            f.write(f"**Caption:**\n\n> {caption}\n\n")
            if errores:
                f.write("### ⚠️ Errores al publicar (revisa aquí PRIMERO)\n\n")
                for red, det in errores.items():
                    f.write(f"- **{red}**: {det}\n")
                f.write("\n")
    except Exception:
        pass


def _publicar_ig_youtube(url, caption, titulo):
    results, errores = {}, {}

    solo = os.environ.get("PUBLICAR_EN", "").strip().lower()   # "", "youtube" o "instagram"
    ig = os.environ.get("IG_USER_ID") if solo in ("", "instagram") else None
    if solo:
        print(f"    (solo se publica en: {solo})")
    if ig:
        try:
            results["instagram"] = publisher.publish_instagram(ig, url, caption)
            print("    Instagram OK:", results["instagram"])
        except Exception as e:
            errores["instagram"] = str(e)
            print("    Instagram FALLÓ:", e)

    if os.environ.get("YT_REFRESH_TOKEN") and solo in ("", "youtube"):
        try:
            from src import youtube_upload
            vid = youtube_upload.upload_short_from_url(url, titulo, description=caption)
            results["youtube"] = vid
            print("    YouTube OK:", vid)
        except Exception as e:
            errores["youtube"] = str(e)
            print("    YouTube FALLÓ:", e)

    print("Publicados:", results)
    if errores:
        print("Con errores:", errores)
    return results, errores


def _leer_publish_id(texto: str):
    """El campo 'publicar_id' a veces llega con algo pegado (ej. 'daily-20261126-185432 🎬'
    copiado de Telegram) y el release no se encuentra. Saca solo el ID y, si además dice
    'youtube'/'yt' o 'instagram'/'ig', publica solo en esa red (ej. para volver a subir a
    YouTube un video que bloquearon por la música)."""
    import re
    t = (texto or "").strip()
    m = re.search(r"\b((?:daily|img)-\d{8}-\d{6})\b", t)
    pid = m.group(1) if m else t
    resto = (t.replace(pid, " ") if m else "").lower()
    solo = ""
    if re.search(r"\b(youtube|yt)\b", resto):
        solo = "youtube"
    elif re.search(r"\b(instagram|ig)\b", resto):
        solo = "instagram"
    return pid, solo


def publicar_por_id(publish_id: str):
    publish_id, solo = _leer_publish_id(publish_id)
    if solo:
        os.environ["PUBLICAR_EN"] = solo
    repo = os.environ["GITHUB_REPOSITORY"]
    print(f"[Publicar por ID] Buscando video del release: {publish_id}")
    url, caption, titulo = uploader.get_release_info(repo, publish_id)

    override = os.environ.get("PUBLISH_CAPTION", "").strip()
    if override:
        caption = override
    if not titulo:
        titulo = f"(publicación manual de {publish_id})"

    print("    URL:", url)
    print("    Caption:", (caption[:80] + "…") if len(caption) > 80 else caption or "(vacío)")
    donde = {"youtube": "YouTube", "instagram": "Instagram"}.get(solo, "Instagram y YouTube")
    print(f"[Publicar por ID] Publicando en {donde} (Facebook es manual)")
    results, errores = _publicar_ig_youtube(url, caption, titulo)
    _write_summary(url, titulo, caption, publicado=bool(results), errores=errores)
    notify.notify_telegram(titulo, caption or "(sin caption)", url, publicado=bool(results))
    algo_configurado = os.environ.get("IG_USER_ID") or os.environ.get("YT_REFRESH_TOKEN")
    if algo_configurado and not results:
        sys.exit(1)


GUION_INTENTO = os.path.join(BUILD, "guion_intento.json")


def _guion_intento_previo():
    """Si un intento anterior de ESTE MISMO run ya hizo el guion y falló después (voz,
    b-roll, subida...), lo reúsa: el reintento no vuelve a gastar cuota de Gemini ni cambia
    de tema. Solo en GitHub Actions (mismo GITHUB_RUN_ID). REUSAR_GUION=0 lo apaga."""
    import json
    rid = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not rid or os.environ.get("REUSAR_GUION", "1").strip() == "0":
        return None
    try:
        with open(GUION_INTENTO, encoding="utf-8") as f:
            guardado = json.load(f)
    except (OSError, ValueError):
        return None
    if guardado.get("run_id") == rid and isinstance(guardado.get("data"), dict):
        print("[1/7] Reúso el guion del intento anterior (falló un paso posterior)")
        return guardado["data"]
    return None


def _guardar_guion_intento(data):
    import json
    rid = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not rid:
        return
    try:
        with open(GUION_INTENTO, "w", encoding="utf-8") as f:
            json.dump({"run_id": rid, "data": data}, f, ensure_ascii=False)
    except OSError:
        pass


def _cargar_guion_archivo(ruta: str) -> dict:
    import json
    from src import script_review, fichas
    with open(ruta, encoding="utf-8") as f:
        data = json.load(f)
    data = {k: v for k, v in data.items() if not str(k).startswith("_")}   # quita notas "_..."
    beats = [b for b in (data.get("beats") or [])
             if isinstance(b, dict) and (b.get("narration") or "").strip()]
    if not (data.get("hook") or "").strip() or len(beats) < 2:
        raise ValueError(f"{ruta}: el guion necesita 'hook' y al menos 2 'beats' con 'narration'.")
    data = script_review._aplicar_marcas(data)
    data = fichas.agregar_links(data)
    data.setdefault("graphics", [])
    data.setdefault("cards", [])
    # Los guiones fijos también pasan por las reglas fijas: si algo se coló, sale en Telegram.
    from src import reglas
    avisos = reglas.revisar(data)
    for a in avisos:
        print(f"    regla: {a}")
    data["avisos"] = avisos
    return data


def generar_borrador():
    os.makedirs(BUILD, exist_ok=True)
    niche = os.environ.get("NICHE", "tecnología y finanzas")

    rehacer = os.environ.get("REHACER_ID", "").strip()
    # "guiones/x.json sin-aviso": pre-render de un episodio (se revisa antes y el día que toca
    # llega el recordatorio de recordar_listo.py), así que NO se manda el aviso de borrador.
    sin_aviso = False
    if rehacer.lower().endswith("sin-aviso"):
        sin_aviso = True
        rehacer = rehacer[: -len("sin-aviso")].strip()
    serie_guion = os.environ.get("SERIE_GUION", "").strip()
    if not rehacer and serie_guion:
        # El capítulo de la miniserie trae un guion FIJO ya verificado (serie.json ->
        # episodio -> "guion"): se usa tal cual, sin pedirle el guion a Gemini.
        if os.path.isfile(serie_guion):
            print(f"[1/7] Capítulo de la serie con guion fijo verificado: {serie_guion}")
            rehacer = serie_guion
        else:
            print(f"    (SERIE_GUION={serie_guion} no existe; genero el guion con Gemini)")
    guion_archivo = rehacer.lower().endswith(".json")
    if guion_archivo:
        print(f"[1/7] Usando el guion fijo del archivo: {rehacer}")
        data = _cargar_guion_archivo(rehacer)
    elif rehacer:
        print(f"[1/7] Rehaciendo con el guion guardado en: {rehacer}")
        data = uploader.leer_guion(os.environ["GITHUB_REPOSITORY"], rehacer)
    else:
        data = _guion_intento_previo()
        if data is None:
            print(f"[1/7] Generando guion sobre: {niche}")
            recientes = history.load_recent(60)
            if recientes:
                print(f"    ({len(recientes)} temas recientes a evitar)")
            data = script_gen.generate_script(niche, avoid=recientes)
            _guardar_guion_intento(data)
    import json
    with open(os.path.join(BUILD, "script.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    caption = data.get("caption") or data.get("title", "")
    title = data.get("title", "")
    topic = data.get("topic") or title
    hook_card = (data.get("hook_card") or title or "").strip()

    # --- Guion por BLOQUES (beats): sincronía exacta voz <-> fondo ---
    beats = [b for b in (data.get("beats") or [])
             if isinstance(b, dict) and (b.get("narration") or "").strip()]
    seg_on = os.environ.get("SEGMENTED_BG", "1").strip().lower() in ("1", "true", "yes")
    usar_bloques = seg_on and len(beats) >= 2

    audio = os.path.join(BUILD, "audio.mp3")
    ass = os.path.join(BUILD, "subs.ass")
    seg_dur = None
    escenas = []
    dur = 40.0
    segmentos = [] 

    if usar_bloques:
        textos = []
        for i, b in enumerate(beats):
            n = (b.get("narration") or "").strip()
            if i == 0:
                hook_txt = data.get('hook', '').strip()
                if hook_txt and hook_txt[-1] not in ".?!…":
                    hook_txt += "."
                n = f"{hook_txt} {n}".strip()
            textos.append(n)
        escenas = [(b.get("scene") or "").strip() for b in beats]

        if data.get("dialogo"):
            os.environ["TTS_DIALOGO"] = "1"   # frases «entre comillas» con segunda voz
        print("[2/7] Sintetizando voz (por bloques)")
        audio_seg, seg_dur = tts.synthesize_segments(textos, BUILD)
        if audio_seg and seg_dur:
            audio = audio_seg
            dur = sum(seg_dur)
            print("[3/7] Generando subtítulos (por bloque)")
            subs_seg, t = [], 0.0
            for i, (txt, d) in enumerate(zip(textos, seg_dur)):
                ini = t + (tts.ULTIMO_LEAD if i == 0 else 0.0)
                subs_seg.append((txt, ini, t + d))
                segmentos.append((txt, t, d))
                t += d
            subtitles.build_ass_segments(subs_seg, ass)
        else:
            usar_bloques = False   # síntesis por bloques falló -> camino normal

    if not usar_bloques:
        resto = data.get("script") or " ".join((b.get("narration") or "") for b in beats)
        narration = f"{data['hook']} {resto}".strip()
        print("[2/7] Sintetizando voz")
        boundaries = tts.synthesize(narration, audio)
        try:
            dur = subtitles._audio_duration(audio)
        except Exception:
            dur = 40.0
        print("[3/7] Generando subtítulos")
        subtitles.build_ass(narration, boundaries, ass, audio)
        segmentos = [(narration, 0.0, dur)]

    print("[4/7] Buscando b-roll de fondo")
    # Escenas del fondo: de los beats (si hay), o de broll_scenes/keywords (respaldo).
    escenas2 = []
    if escenas:
        respaldo = (data.get("broll_keywords") or "personal finance").strip()
        escenas = [e or respaldo for e in escenas]      # sin huecos: 1 escena por bloque
        escenas2 = [(b.get("scene2") or "").strip() for b in beats]
    else:
        bs = data.get("broll_scenes") or []
        if isinstance(bs, str):
            bs = [bs]
        escenas = [s.strip() for s in bs if s and s.strip()]
    escenas = [e for e in escenas if e] or [(data.get("broll_keywords") or "personal finance").strip()]
    # Nunca pedir efectivo al banco de video ni a la IA (billetes de otros países).
    escenas = [broll.limpiar_escena(e) for e in escenas]
    escenas2 = [broll.limpiar_escena(e) if e else "" for e in escenas2]
    escenas2 += [""] * (len(escenas) - len(escenas2))

    # Duración de cada bloque: la medida de la voz (exacta) o partes iguales.
    if usar_bloques and seg_dur and len(seg_dur) == len(escenas):
        durs_bloque = list(seg_dur)
    else:
        durs_bloque = [dur / len(escenas)] * len(escenas)

    broll.TEMA_VIDEO = (title or topic or "").strip()
    try:
        previos = history.recent_clips(int(os.environ.get("CLIPS_SIN_REPETIR_DIAS", "14")))
    except Exception:
        previos = set()
    broll._USADOS.update(previos)
    if previos:
        print(f"    ({len(previos)} clips usados en días anteriores: no se repiten)")
    tomas = _armar_tomas(escenas, escenas2, durs_bloque,
                         respaldo_kw=(data.get("broll_keywords") or "personal finance").strip())

    print("[5/7] Armando video")
    bg = None
    if tomas:
        bg = video.build_multi_background([t for t, _ in tomas], dur,
                                          os.path.join(BUILD, "bg_combined.mp4"),
                                          durations=[d for _, d in tomas])
    pendientes = []
    for ci, c in enumerate([c for c in (data.get("cards") or []) if isinstance(c, dict)][:2]):
        st = _momento_mencion([c.get("big", "")], segmentos, c.get("beat"))
        if st is None:
            st = dur * (0.25, 0.60)[ci]
        pendientes.append((st, CARD_DUR, {"big": c.get("big", ""), "small": c.get("small", "")}))
    cards = _ventanas(pendientes, dur)
    for c in cards:
        print(f"    card '{c['big']}' de {c['start']}s a {c['end']}s")

    graphic_overlays = []
    pend_g = []
    for gi, g in enumerate([g for g in (data.get("graphics") or []) if isinstance(g, dict)][:2]):
        claves = []
        for k in (g.get("value"), g.get("b_value"), g.get("a_value"), g.get("label", "")):
            if isinstance(k, float) and k.is_integer():
                k = int(k)
            claves.append(k)
        st = _momento_mencion([k for k in claves if k not in (None, "")], segmentos, g.get("beat"))
        if st is None:
            st = dur * (0.28, 0.62)[gi]
        pend_g.append((st, GRAPHIC_DUR, {"spec": g, "gi": gi}))
    for it in _ventanas(pend_g, dur):
        st, en, gi = it["start"], it["end"], it["gi"]
        gdir = os.path.join(BUILD, f"g{gi}")
        pattern, _n, fps = graphics.render_frames(it["spec"], en - st, gdir)
        graphic_overlays.append({"pattern": pattern, "start": st, "end": en, "fps": fps})
        print(f"    gráfico {gi + 1} de {st}s a {en}s")

    if graphic_overlays:
        cards = []
        n = subtitles.bajar_durante(ass, [(g["start"], g["end"]) for g in graphic_overlays])
        if n:
            print(f"    {n} subtítulo(s) bajan mientras se ve el gráfico")

    outro = None
    if data.get("tema_fraude") and not data.get("serie"):
        outro = (os.environ.get("OUTRO_CTA_FRAUDE", "COMPÁRTELO"),
                 os.environ.get("OUTRO_SUB_FRAUDE", "mándaselo a tu familia"))

    out = os.path.join(BUILD, "reel.mp4")
    if data.get("sin_musica"):
        os.environ["MUSICA"] = "0"     # guion con "sin_musica": true -> solo voz
    if data.get("musica"):
        os.environ["MUSICA_ARCHIVO"] = str(data["musica"])   # guion con "musica": "bg10.mp3" -> esa pista
    video.build_video(audio, ass, out, bg_video=bg, cards=cards,
                      graphics=graphic_overlays, duration=dur, hook=hook_card, outro=outro)

    print("[6/7] Subiendo video a URL pública")
    url, tag = uploader.upload_public(out, caption=caption, title=title)
    print("    URL:", url)
    print("    ID :", tag)
    uploader.adjuntar(os.environ["GITHUB_REPOSITORY"], tag, os.path.join(BUILD, "script.json"))

    registrar = not rehacer
    if guion_archivo:
        try:
            registrar = topic not in history.load_recent(200)
        except Exception:
            registrar = False
    if registrar:
        history.add(topic, categoria=data.get("categoria"), formato=data.get("formato"),
                    concepto=data.get("concepto"), titulo=title,
                    clips=sorted(broll._USADOS - previos))

    publicar = os.environ.get("PUBLISH", "false").strip().lower() not in ("false", "0", "no")

    if data.get("publicar_borrador"):
        # Golpe de 'reacción' post-fecha: nunca se autopublica; requiere tu OK.
        if publicar:
            print("    Día de 'reacción' post-fecha: se fuerza BORRADOR (revisión humana).")
        publicar = False

    if not publicar:
        print("=" * 60)
        print("MODO BORRADOR (no se publicó).")
        print("ID para publicar:", tag)
        print("Video:", url)
        # Para el workflow de la serie: guarda este ID como el capítulo pendiente.
        with open("ultimo_borrador.txt", "w", encoding="utf-8") as f:
            f.write(tag)
        print("=" * 60)
        _write_summary(url, title, caption, publicado=False)
        if sin_aviso:
            print("    (pre-render: sin aviso a Telegram; el recordatorio llega el día que toca)")
            return
        notify.notify_telegram(title, caption, url,
                               publicado=False, publish_id=tag,
                               avisos=data.get("avisos") or [])
        return

    print("[7/7] Publicando (cron directo)")
    results, errores = _publicar_ig_youtube(url, caption, title)
    _write_summary(url, title, caption, publicado=bool(results), errores=errores)
    notify.notify_telegram(title, caption, url, publicado=bool(results))
    if (os.environ.get("IG_USER_ID") or os.environ.get("YT_REFRESH_TOKEN")) and not results:
        sys.exit(1)


def main():
    publish_id = os.environ.get("PUBLISH_ID", "").strip()
    if publish_id:
        publicar_por_id(publish_id)
    else:
        generar_borrador()


if __name__ == "__main__":
    main()