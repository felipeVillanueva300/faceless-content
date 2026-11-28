# Música de fondo

`src/video.py` rota todas las pistas de esta carpeta (.mp3/.m4a/.wav/.ogg). Este README no se usa.
Un guion puede fijar una pista con `"musica": "bg10.mp3"` (o quitarla con `"sin_musica": true`).

| Pista | Origen | Nota |
|---|---|---|
| bg5, bg7, bg8 | agregadas el 24-25 sep 2026; el archivo dice `encoder=Google` (probablemente Biblioteca de audio de YouTube) | confirmar |
| bg9 | ORIGINAL, generada por código (`tools/musica_original.py`, semilla 7, 92 BPM, lo-fi tranquilo) | sin riesgo de Content ID |
| bg10 | ORIGINAL, alegre (`tools/musica_alegre.py`, semilla 11, 112 BPM, Re mayor, cuerdas punteadas) | sin riesgo de Content ID |
| bg11 | ORIGINAL, alegre (`tools/musica_alegre.py`, semilla 23, 104 BPM, Do mayor, marimba) | sin riesgo de Content ID |
| bg12 | ORIGINAL, alegre (`tools/musica_alegre.py`, semilla 37, 118 BPM, La mayor, cuerdas punteadas) | sin riesgo de Content ID |

Retiradas:
- **bg3** (26 nov 2026): YouTube la identificó como "Finance Music - Birthday PAPA" (Elite Alliance Music) y bloqueó en todo el mundo el Short de Afore 4/4.
- **bg1** (28 nov 2026): YouTube la identificó como "Corporate Finance - Artur Aravidi" (HAAWK) y bloqueó en todo el mundo el Short de "Que no te roben el aguinaldo (3/3)".
- **bg2, bg4, bg6** (28 nov 2026): retiradas por precaución. Son del mismo lote que bg1 y bg3 (mismo formato: 256 kbps, sin etiquetas, origen sin anotar).

Para una pista nueva original:
- tranquila: `python tools/musica_original.py salida.wav <semilla>`
- alegre: `python tools/musica_alegre.py salida.wav <semilla> <bpm> <tónica_midi> [pluck|marimba]`

y luego
`ffmpeg -i salida.wav -af "acompressor=threshold=-18dB:ratio=3:attack=10:release=200,loudnorm=I=-11:TP=-1.0:LRA=7" -b:a 256k bgN.mp3`.
Antes de agregar música de internet, anota aquí de dónde salió y su licencia. Ojo: mucha música "libre" de bancos
gratuitos está registrada en Content ID por terceros (HAAWK, Elite Alliance, etc.) y bloquea Shorts.
