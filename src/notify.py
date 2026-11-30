import json
import os
import requests


def notify_telegram(titulo, caption, url, publicado, publish_id=None,
                    tipo="video", workflow=None, avisos=None, encabezado=None):
    """avisos: lista de posibles problemas que encontró el verificador del guion; salen
    arriba del borrador para que los revises ANTES de aprobar."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return 

    tipo = (tipo or "video").strip().lower()
    es_imagen = tipo == "imagen"
    sust = "imagen" if es_imagen else "video"
    art = "esta" if es_imagen else "este"
    emoji = "🖼️" if es_imagen else "🎬"
    if not workflow:
        workflow = "Publicar Imagen diaria" if es_imagen else "Publicar Reel diario"

    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    wf_file = "publish_image.yml" if es_imagen else "publish.yml"
    link = f"https://github.com/{repo}/actions/workflows/{wf_file}" if repo else ""

    import html
    estado = "PUBLICADO" if publicado else "BORRADOR (falta tu OK)"
    if encabezado:          # ej. "HOY TOCA PUBLICAR (ya revisado)" para episodios pre-renderizados
        estado = html.escape(str(encabezado))
    bloque_avisos = ""
    if avisos and not publicado:
        lineas = "\n".join(f"• {html.escape(str(a))}" for a in avisos[:5])
        bloque_avisos = f"⚠️ <b>Revisa antes de publicar:</b>\n{lineas}\n\n"
    # Mismo acomodo de siempre: título, caption, link del video y al final cómo publicarlo.
    # (Título y caption se escapan para que un "<" o "&" no haga que Telegram rechace el aviso.)
    texto = (
        f"{emoji} <b>{estado}</b>\n\n"
        f"{bloque_avisos}"
        f"<b>Título:</b> {html.escape(str(titulo or ''))}\n\n"
        f"<b>Caption:</b>\n{html.escape(str(caption or ''))}\n\n"
        f"<b>Ver {sust}:</b>\n{url}"
    )
    if not publicado and publish_id:
        texto += f"\n\n👉 <b>Para publicar {art} {sust}:</b>\n"
        if link:
            texto += f'1) Abre el workflow: <a href="{link}">{workflow}</a>\n'
            texto += "2) Run workflow → pega este ID en «publicar_id»:\n"
        else:
            texto += f"GitHub → Actions → «{workflow}» → Run workflow → publicar_id:\n"
        texto += f"<code>{html.escape(publish_id)}</code>"  # tócalo para copiarlo
    if len(texto) > 4000:          # límite de Telegram: 4096
        texto = texto[:3990] + "…"

    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={
                "chat_id": chat_id,
                "text": texto,
                "parse_mode": "HTML",
                "link_preview_options": json.dumps({"is_disabled": True}),
            },
            timeout=30,
        )
    except Exception as e:
        print(f"    (aviso de Telegram falló, no crítico: {e})")