# Herramientas de revisión (se corren a mano, no las usa ningún workflow)

Todas necesitan `gh` con sesión iniciada (cuenta con acceso al repo) y se corren desde la raíz del repo.

| Herramienta | Para qué |
|---|---|
| `render_guion.sh guiones/x.json [sin-aviso]` | Lanza "Publicar Reel diario" con `rehacer_id`, espera y muestra qué clip salió en cada bloque, cuándo aparece cada tarjeta y el **ID para publicar**. `sin-aviso` = no manda el borrador a Telegram. |
| `hoja_cuadros.sh ID [carpeta]` | Baja el reel de un borrador y arma una hoja de cuadros (cada 2.5 s, con el tiempo) para revisar la imagen de un vistazo. |
| `revisar_voz.sh ID [ID...]` | Transcribe la voz con Whisper en la rama `prueba-voz-wifi` y devuelve líneas `VOZ` / `DUDA`. Sirve para cazar palabras mal pronunciadas. |
| `fijar_clips.py guiones/x.json RUN_ID [--musica bgN.mp3] [--cambiar B:scene="..."]` | Fija en el guion los clips que salieron en un render (`pexels:ID`), para rehacer con la misma imagen o cambiar solo un clip. |
| `historial_publicaciones.py [desde]` | Lista lo publicado en IG y YouTube por ID (desde los logs). FB y TikTok no quedan registrados. |
| `musica_original.py`, `musica_alegre.py` | Generadores de pistas sintetizadas (descartadas por Felipe; hoy solo se usan bg5, bg7 y bg8). |

## Flujo de revisión de un video nuevo
1. Escribir el guion en `guiones/` (palabras de las tarjetas = palabras que dice la voz; tarjeta grande < ~950 px a 70 pt).
2. `tools/render_guion.sh guiones/x.json sin-aviso`
3. `tools/hoja_cuadros.sh <ID>` y revisar la imagen. Si un bloque salió mal: `fijar_clips.py` + cambiar las palabras de ese bloque y volver a renderizar.
4. `tools/revisar_voz.sh <ID>` y revisar las `DUDA`.
5. Mandar el video y el texto a Felipe. Publicar en IG/YouTube **solo con su OK**: workflow con `publicar_id`.
