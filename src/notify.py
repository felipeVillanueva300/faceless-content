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
    # Atajo de un solo campo (publicar.yml) para hacerlo desde el celular.
    link = f"https://github.com/{repo}/actions/workflows/publicar.yml" if repo else ""

    import html
    estado = "PUBLICADO" if publicado else "BORRADOR (falta tu OK)"
    bloque_avisos = ""
    if avisos and not publicado:
        lineas = "\n".join(f"• {html.escape(str(a))}" for a in avisos[:5])
        bloque_avisos = f"⚠️ <b>Revisa antes de publicar:</b>\n{lineas}\n\n"
    titulo_h = html.escape(str(titulo or ""))
    caption_h = html.escape(str(caption or ""))
    # El ID y el link van ARRIBA: en el celular no hay que bajar toda la descripción.
    bloque_publicar = ""
    if not publicado and publish_id:
        bloque_publicar = (f"👉 <b>Para publicar {art} {sust}:</b>\n"
                           f"1) Toca el ID para copiarlo: <code>{html.escape(publish_id)}</code>\n")
        if link:
            bloque_publicar += (f'2) Abre <a href="{link}">✅ Publicar (pega el ID)</a> → '
                                f"Run workflow → pégalo → Run workflow\n\n")
        else:
            bloque_publicar += f"2) GitHub → Actions → «✅ Publicar (pega el ID)» → Run workflow\n\n"
    if encabezado:          # ej. "HOY TOCA PUBLICAR (ya revisado)" para episodios pre-renderizados
        estado = html.escape(str(encabezado))
    texto = (
        f"{emoji} <b>{estado}</b>\n\n"
        f"{bloque_publicar}"
        f"{bloque_avisos}"
        f"<b>Título:</b> {titulo_h}\n\n"
        f"<b>Ver {sust}:</b>\n{url}\n\n"
        f"<b>Caption:</b>\n{caption_h}"
    )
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