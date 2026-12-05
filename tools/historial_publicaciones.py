"""Lista lo que se publicó en Instagram y YouTube por ID, leyendo los logs de las
corridas de "Publicar Reel diario" y "Publicar Miniserie (tarde)".
Facebook y TikTok se suben a mano y no aparecen aquí.

Uso (desde la raíz del repo):  python tools/historial_publicaciones.py [desde AAAA-MM-DD]
Requiere: gh con sesión iniciada. Los logs de GitHub duran ~90 días y los releases ~30.
"""
import datetime, json, re, subprocess, sys

R = "felipeVillanueva300/faceless-content"
desde = sys.argv[1] if len(sys.argv) > 1 else (datetime.date.today() - datetime.timedelta(days=30)).isoformat()


def gh(*a):
    return subprocess.run(["gh", "api", *a], capture_output=True, text=True).stdout


runs = []
for wf in ("publish.yml", "publish_serie.yml"):
    out = gh(f"repos/{R}/actions/workflows/{wf}/runs?per_page=100&created=>={desde}", "--paginate",
             "-q", ".workflow_runs[] | \"\\(.id) \\(.created_at)\"")
    runs += [l.split() for l in out.splitlines() if l.strip()]

pubs = {}
for rid, ts in runs:
    job = gh(f"repos/{R}/actions/runs/{rid}/jobs", "--jq", ".jobs[-1].id").strip()
    if not job:
        continue
    t = gh(f"repos/{R}/actions/jobs/{job}/logs")
    m = re.search(r"PUBLISH_ID:\s*(daily-\d{8}-\d{6})", t)
    if not m:
        continue
    ig, yt = "Instagram OK" in t, "YouTube OK" in t
    if ig or yt:
        e = pubs.setdefault(m.group(1), {"fecha": ts, "ig": False, "yt": False})
        e["ig"] |= ig; e["yt"] |= yt; e["fecha"] = min(e["fecha"], ts)

for pid, e in sorted(pubs.items(), key=lambda x: x[1]["fecha"]):
    titulo = "(release ya borrado)"
    aid = gh(f"repos/{R}/releases/tags/{pid}", "-q", '.assets[] | select(.name=="script.json") | .id').strip()
    if aid:
        try:
            titulo = json.loads(gh("-H", "Accept: application/octet-stream", f"repos/{R}/releases/assets/{aid}")).get("title", "")
        except Exception:
            pass
    f = (datetime.datetime.fromisoformat(e["fecha"].replace("Z", "+00:00")) - datetime.timedelta(hours=6)).date()
    redes = " ".join(x for x, ok in (("IG", e["ig"]), ("YT", e["yt"])) if ok)
    print(f"| {f} | {titulo} | {redes} | `{pid}` |")
