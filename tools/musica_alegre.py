"""Pista de fondo ORIGINAL y ALEGRE generada por código (sin samples ni material de terceros).
Estilo "corporate/upbeat": cuerdas punteadas en arpegio, marimba, campanita, bajo, palmas y
batería ligera, en tonalidad mayor. Uso libre: no hay nada que Content ID pueda reclamar.

Uso:  python tools/musica_alegre.py salida.wav <semilla> <bpm> <tonica_midi> [variante]
      variante: "pluck" (cuerdas punteadas al frente) o "marimba" (marimba al frente)
Ej.:  python tools/musica_alegre.py bg10.wav 11 112 62 pluck
"""
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR = 44100


def nota(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def env(n, a, dur, r, dec=None):
    t = np.arange(n) / SR
    e = np.minimum(t / a, 1.0)
    if dec is not None:
        e = e * np.exp(-t * dec)
    rel = np.clip((t - dur) / r, 0, 1)
    return e * (1 - rel)


class Synth:
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)
        self.hp = butter(4, 7000, 'hp', fs=SR, output='sos')
        self.bp_clap = butter(2, [900, 3200], 'bp', fs=SR, output='sos')
        self.bp_sh = butter(2, [5500, 12000], 'bp', fs=SR, output='sos')
        self.lp_pad = butter(2, 2200, 'lp', fs=SR, output='sos')

    def pluck(self, f, dur=0.6, vel=0.3):
        """Cuerda punteada: armónicos que se apagan más rápido entre más agudos."""
        n = int((dur + 0.6) * SR); t = np.arange(n) / SR
        x = np.zeros(n)
        for h in range(1, 12):
            if f * h > 9000:
                break
            x += np.sin(2 * np.pi * f * h * t * (1 + 0.0004 * h)) / h ** 1.1 * np.exp(-t * (2.2 + 1.6 * h))
        click = self.rng.standard_normal(n) * np.exp(-t * 400) * 0.08
        return vel * (x + click) * env(n, 0.002, dur, 0.15)

    def marimba(self, f, dur=0.35, vel=0.28):
        n = int((dur + 0.8) * SR); t = np.arange(n) / SR
        x = np.sin(2 * np.pi * f * t) * np.exp(-t * 5.5)
        x += 0.35 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 14)
        x += 0.12 * np.sin(2 * np.pi * f * 9.2 * t) * np.exp(-t * 30)
        return vel * x * env(n, 0.003, dur + 0.5, 0.2)

    def bell(self, f, vel=0.10):
        n = int(1.6 * SR); t = np.arange(n) / SR
        mod = np.sin(2 * np.pi * f * 3.5 * t) * 1.8 * np.exp(-t * 4)
        return vel * np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 3.2) * env(n, 0.002, 1.3, 0.2)

    def bass(self, f, dur, vel=0.42):
        n = int((dur + 0.15) * SR); t = np.arange(n) / SR
        x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6)
        x += 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 10)
        return vel * x * env(n, 0.006, dur, 0.06, dec=1.2)

    def pad(self, freqs, dur, vel=0.05):
        n = int((dur + 1.0) * SR); t = np.arange(n) / SR
        x = np.zeros(n)
        for f in freqs:
            for d in (-0.004, 0.004):
                ph = self.rng.uniform(0, 6)
                for h in range(1, 9):
                    x += np.sin(2 * np.pi * f * (1 + d) * h * t + ph * h) / h
        x = sosfilt(self.lp_pad, x)
        return vel * x / len(freqs) * env(n, 0.6, dur, 0.8)

    def kick(self, vel=0.55):
        n = int(0.3 * SR); t = np.arange(n) / SR
        f = 48 + 90 * np.exp(-t * 35)
        return vel * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)

    def clap(self, vel=0.22):
        n = int(0.25 * SR); t = np.arange(n) / SR
        x = np.zeros(n)
        for k, d in enumerate((0.0, 0.009, 0.018)):
            i = int(d * SR)
            burst = self.rng.standard_normal(n - i) * np.exp(-np.arange(n - i) / SR * (60 if k < 2 else 22))
            x[i:] += burst
        return vel * sosfilt(self.bp_clap, x)

    def hat(self, vel=0.05):
        n = int(0.06 * SR); t = np.arange(n) / SR
        return vel * sosfilt(self.hp, self.rng.standard_normal(n)) * np.exp(-t * 70)

    def shaker(self, vel=0.025):
        n = int(0.07 * SR); t = np.arange(n) / SR
        return vel * sosfilt(self.bp_sh, self.rng.standard_normal(n)) * np.sin(np.pi * np.clip(t / 0.07, 0, 1))


def main(salida, seed=11, bpm=112, tonica=62, variante="pluck"):
    s = Synth(seed); rng = s.rng
    beat = 60 / bpm; bar = 4 * beat
    # Forma (compases): intro, A, B (coro), A, B, break, B, outro
    forma = [("intro", 4), ("A", 8), ("B", 8), ("A", 8), ("B", 8), ("break", 4), ("B", 8), ("outro", 4)]
    compases = sum(c for _, c in forma)
    total = compases * bar + 3
    L = np.zeros(int(total * SR)); R = np.zeros_like(L)

    def put(x, t0, pan=0.0):
        i = int(t0 * SR); j = min(len(L), i + len(x))
        if i >= len(L):
            return
        L[i:j] += x[: j - i] * (1 - pan) ; R[i:j] += x[: j - i] * (1 + pan)

    # I - V - vi - IV (alegre), con alguna variación en el coro: I - V - vi - iii - IV - I - IV - V
    grados = {"I": [0, 4, 7], "V": [7, 11, 14], "vi": [9, 12, 16], "IV": [5, 9, 12], "iii": [4, 7, 11], "ii": [2, 5, 9]}
    prog_A = ["I", "V", "vi", "IV"]
    prog_B = ["IV", "V", "iii", "vi", "ii", "V", "I", "I"]
    escala = [0, 2, 4, 7, 9]  # pentatónica mayor

    # motivo de melodía de 2 compases (posiciones en octavos), fijo para que suene "compuesto"
    motivo = []
    for pos in (0, 2, 3, 5, 6, 8, 10, 11, 13):
        motivo.append((pos, int(rng.integers(0, 5)), int(rng.integers(0, 2))))

    c = 0
    for seccion, n_comp in forma:
        for k in range(n_comp):
            t0 = c * bar
            prog = prog_B if seccion == "B" else prog_A
            g = prog[k % len(prog)]
            raiz = tonica + grados[g][0]
            acorde = [tonica + iv for iv in grados[g]]
            # pad al inicio de cada compás (suave)
            if seccion != "outro" or k < 2:
                put(s.pad([nota(n_ - 12) for n_ in acorde] + [nota(acorde[0])], bar * 0.98,
                          0.045 if seccion in ("A", "intro", "break") else 0.06), t0)
            # arpegio en octavos: 1-3-5-8-5-3-1-5 sobre la octava media
            arp = [acorde[0], acorde[1], acorde[2], acorde[0] + 12, acorde[2], acorde[1], acorde[0] + 12, acorde[2]]
            for q in range(8):
                tt = t0 + q * beat / 2 + (0.012 if q % 2 else 0)
                vel = (0.30 if q % 2 == 0 else 0.22) * rng.uniform(0.9, 1.05)
                if variante == "marimba":
                    put(s.marimba(nota(arp[q]), beat * 0.4, vel * 0.9), tt, pan=0.25 * (1 if q % 2 else -1))
                else:
                    put(s.pluck(nota(arp[q]), beat * 0.45, vel), tt, pan=0.3 * (1 if q % 2 else -1))
            if seccion in ("intro",):
                c += 1; continue
            # bajo: 1, "y" del 2, 3 (y 4 en el coro)
            pasos = [(0, 0, 1.0), (1.5, 0, 0.45), (2, 7, 0.9)] + ([(3, 12, 0.4)] if seccion == "B" else [])
            if seccion not in ("break",):
                for pos, iv, du in pasos:
                    put(s.bass(nota(raiz - 24 + iv), beat * du), t0 + pos * beat)
            if seccion in ("break", "outro"):
                # campanitas sueltas para darle aire
                if k % 2 == 0:
                    put(s.bell(nota(acorde[2] + 12)), t0, pan=0.2)
                c += 1; continue
            # batería
            for b in range(4):
                if seccion == "B" or b in (0, 2):
                    put(s.kick(0.5 if b in (0, 2) else 0.38), t0 + b * beat)
                if b in (1, 3) and seccion == "B":
                    put(s.clap(), t0 + b * beat, pan=0.05)
                elif b in (1, 3):
                    put(s.clap(0.12), t0 + b * beat, pan=-0.05)
                put(s.hat(0.045), t0 + (b + 0.5) * beat, pan=0.3)
            if seccion == "B":
                for q in range(16):
                    put(s.shaker(0.03 if q % 2 else 0.018), t0 + q * beat / 4 + (0.02 if q % 2 else 0), pan=-0.3)
                # melodía (marimba o campanita) en compases pares/impares del motivo
                mitad = k % 2
                for pos, grado, octv in motivo:
                    if (pos >= 8) != bool(mitad):
                        continue
                    n_ = tonica + 12 + escala[grado] + 12 * octv
                    tt = t0 + (pos - 8 * mitad) * beat / 2
                    if variante == "marimba":
                        put(s.bell(nota(n_), 0.07), tt, pan=0.15)
                    else:
                        put(s.marimba(nota(n_), beat * 0.35, 0.16), tt, pan=0.15)
                if k % 4 == 0:
                    put(s.bell(nota(tonica + 24 + 7), 0.05), t0, pan=-0.2)
            c += 1

    # reverb ligera (IR sintética) + brillo suave
    ir_n = int(1.6 * SR); t = np.arange(ir_n) / SR
    ir = rng.standard_normal(ir_n) * np.exp(-t * 4.0)
    ir = sosfilt(butter(2, 6000, 'lp', fs=SR, output='sos'), ir); ir /= np.abs(ir).sum() ** 0.5 * 22
    hp = butter(2, 35, 'hp', fs=SR, output='sos'); lp = butter(2, 14000, 'lp', fs=SR, output='sos')
    out = []
    for ch in (L, R):
        wet = fftconvolve(ch, ir)[: len(ch)]
        out.append(sosfilt(lp, sosfilt(hp, ch * 0.85 + wet * 0.28)))
    st = np.stack(out, 1)
    f_in, f_out = int(1.0 * SR), int(3.5 * SR)
    st[:f_in] *= np.linspace(0, 1, f_in)[:, None]; st[-f_out:] *= np.linspace(1, 0, f_out)[:, None]
    st /= np.max(np.abs(st)) / 0.89
    wavfile.write(salida, SR, (st * 32767).astype(np.int16))
    print(f"{salida}: {compases} compases, {bpm} BPM, {total:.1f} s, variante={variante}")


if __name__ == "__main__":
    a = sys.argv
    main(a[1], int(a[2]) if len(a) > 2 else 11, int(a[3]) if len(a) > 3 else 112,
         int(a[4]) if len(a) > 4 else 62, a[5] if len(a) > 5 else "pluck")
