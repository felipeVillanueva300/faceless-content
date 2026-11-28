"""Episodio de miniserie YA renderizado y revisado (campo "id_listo" en la cola).
La corrida de la tarde no lo vuelve a generar: manda a Telegram el aviso de que hoy toca
publicarlo, con su ID, título, video y caption (lo saca del release del borrador)."""
import os
import sys

import requests

from src import notify


def main():
    pid = os.environ.get("SERIE_ID_LISTO", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    h = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
         "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{pid}", headers=h, timeout=30)
    if r.status_code == 404:
        notify.notify_telegram(f"No encontré el borrador {pid}", "Ya no existe el release (¿pasaron más de 30 días?).",
                               "", publicado=False, encabezado="⚠️ EPISODIO NO ENCONTRADO")
        sys.exit(1)
    r.raise_for_status()
    assets = {a["name"]: a for a in r.json().get("assets", [])}
    video = assets.get("reel.mp4", {}).get("browser_download_url", "")
    data = {}
    if "script.json" in assets:
        s = requests.get(assets["script.json"]["url"], timeout=30,
                         headers={**h, "Accept": "application/octet-stream"})
        if s.ok:
            data = s.json()
    notify.notify_telegram(data.get("title", pid), data.get("caption", ""), video, publicado=False,
                           publish_id=pid, workflow="Publicar Miniserie (tarde)",
                           encabezado="HOY TOCA PUBLICAR (ya revisado)")
    print(f"Recordatorio enviado: {pid} — {data.get('title', '')}")


if __name__ == "__main__":
    main()
