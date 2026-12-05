"""Fija ("pinea") en un guion los clips de b-roll que salieron en un render, para
rehacer el video con la misma imagen (por ejemplo, solo para cambiar la música o
corregir una frase) o para cambiar solo el clip de un bloque.

Uso (desde la raíz del repo):
  python tools/fijar_clips.py guiones/x.json RUN_ID [--musica bg7.mp3] [--cambiar 3:scene="nuevas palabras"]

- RUN_ID: el run de "Publicar Reel diario" que hizo el render que te gustó.
- Cada scene/scene2 del guion queda como "pexels:ID" o "pixabay:ID".
- --cambiar B:campo=valor  (B empieza en 0 = primer beat) deja ese campo con otro valor
  (palabras nuevas o un pin), para que en el siguiente render solo cambie ese clip.
- Ojo: un mismo pin no se puede usar dos veces (el 2o sale como acercamiento).
- Revisa a mano el resultado si el log no trae una línea "bloque N" por cada beat.
Requiere: gh con sesión iniciada.
"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import broll  # noqa: E402

R = os.environ.get("REPO", "felipeVillanueva300/faceless-content")


def log(rid):
    job = subprocess.run(["gh", "api", f"repos/{R}/actions/runs/{rid}/jobs", "--jq", ".jobs[-1].id"],
                         capture_output=True, text=True).stdout.strip()
    out = subprocess.run(["gh", "api", f"repos/{R}/actions/jobs/{job}/logs"], capture_output=True, text=True).stdout
    return [re.sub(r"^[0-9TZ:.-]+ ", "", l) for l in out.splitlines()]


def bloques(lines):
    try:
        i0 = next(i for i, l in enumerate(lines) if "[4/7]" in l)
        i1 = next(i for i, l in enumerate(lines) if "[5/7]" in l)
    except StopIteration:
        return []
    blks, cur = [], []
    for l in lines[i0 + 1:i1]:
        s = l.strip()
        m = re.match(r"b-roll fijo \((pexels|pixabay) #(\d+)\)", s)
        if m:
            cur.append(("fijo", f"{m.group(1)}:{m.group(2)}", None)); continue
        m = re.match(r"b-roll \((Pexels|Pixabay) #(\d+)\) para '(.*)'", s)
        if m:
            cur.append(("clip", f"{m.group(1).lower()}:{m.group(2)}", m.group(3))); continue
        m = re.match(r"\(sin b-roll para '(.*?)' en", s)
        if m:
            cur.append(("sin", None, m.group(1))); continue
        if re.match(r"\(?bloque \d+", s):
            blks.append(cur); cur = []
    return blks


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__); sys.exit(1)
    path, rid = args[0], args[1]
    musica, cambiar = None, {}
    i = 2
    while i < len(args):
        if args[i] == "--musica":
            musica = args[i + 1]; i += 2
        elif args[i] == "--cambiar":
            k, v = args[i + 1].split("=", 1); b, campo = k.split(":")
            cambiar[(int(b), campo)] = v; i += 2
        else:
            i += 1
    d = json.load(open(path))
    blks = bloques(log(rid))
    beats = d["beats"]
    if len(blks) != len(beats):
        print(f"  !! el log trae {len(blks)} bloques y el guion {len(beats)} beats: revisa a mano")
    for bi, (b, ent) in enumerate(zip(beats, blks)):
        ent = list(ent)
        for k in ("scene", "scene2"):
            v = b.get(k)
            if not v:
                continue
            if (bi, k) in cambiar:
                b[k] = cambiar[(bi, k)]
                if ent:
                    ent.pop(0)
                continue
            if v.startswith(("pexels:", "pixabay:")):
                if ent and ent[0][0] == "fijo" and ent[0][1] == v:
                    ent.pop(0)
                continue
            limpio = broll.limpiar_escena(v)
            idx = next((j for j, e in enumerate(ent) if e[0] in ("clip", "sin") and e[2] == limpio), None)
            if idx is None:
                print("  ?? sin registro en el log para", bi, k, v); continue
            e = ent.pop(idx)
            if e[0] == "clip":
                b[k] = e[1]
            else:
                print(f"  -- beat {bi} {k}: no hubo clip ('{v}'), se deja igual")
    if musica:
        d["musica"] = musica
    json.dump(d, open(path, "w"), ensure_ascii=False, indent=2)
    open(path, "a").write("\n")
    for bi, b in enumerate(beats):
        print(bi, b.get("scene"), "|", b.get("scene2"))


if __name__ == "__main__":
    main()
