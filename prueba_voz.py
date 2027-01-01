"""Prueba temporal: transcribe con Whisper (sin Gemini) el reel.mp4 de un borrador (ID en env ID).
Imprime cada frase y marca las palabras con baja probabilidad (posible mala pronunciación)."""
import os, subprocess, wave, requests
import numpy as np
from faster_whisper import WhisperModel

pid = os.environ["ID"].strip()
URL = f"https://github.com/felipeVillanueva300/faceless-content/releases/download/{pid}/reel.mp4"
open("reel.mp4", "wb").write(requests.get(URL, timeout=180).content)
subprocess.run(["ffmpeg", "-y", "-v", "quiet", "-i", "reel.mp4", "-vn", "-ac", "1", "-ar", "16000", "voz.wav"], check=True)
model = WhisperModel("medium", device="cpu", compute_type="int8")
# Se pasa el audio ya decodificado: las versiones nuevas de PyAV rompen la lectura de archivos de faster-whisper.
with wave.open("voz.wav") as w:
    audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
segs, _ = model.transcribe(audio, language="es", beam_size=5, word_timestamps=True)
for s in segs:
    print(f"VOZ {pid} [{s.start:5.1f}-{s.end:5.1f}] {s.text.strip()}", flush=True)
    dudosas = [f"{w.word.strip()}({w.probability:.2f}@{w.start:.1f})" for w in s.words if w.probability < 0.55]
    if dudosas:
        print(f"DUDA {pid} " + " ".join(dudosas), flush=True)
