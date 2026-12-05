"""Rezervno razdvajanje traka obradom signala (HPSS, sredina/strane, opsezi), bez neuronskog modela."""
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

N_FFT, HOP = 4096, 1024


def separate_dsp(src: Path, out: Path) -> dict[str, Path]:
    y, sr = librosa.load(str(src), sr=44100, mono=False)
    if y.ndim == 1:  # mono snimak: obje strane iste
        y = np.stack([y, y])
    left, right = y[0], y[1]
    mid, side = (left + right) / 2, (left - right) / 2
    n = len(mid)
    stft = lambda x: librosa.stft(x, n_fft=N_FFT, hop_length=HOP)
    istft = lambda X: librosa.istft(X, hop_length=HOP, length=n)
    M, S = stft(mid), stft(side)
    H, P = librosa.decompose.hpss(M, margin=(1.0, 2.0))
    Hs, Ps = librosa.decompose.hpss(S, margin=(1.0, 2.0))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    # bubnjevi: perkusivni dio sredine i strana
    drums = np.stack([istft(P) + istft(Ps), istft(P) - istft(Ps)])
    # bas: harmonska sredina ispod 220 Hz
    lowmask = (freqs < 220)[:, None].astype(float)
    bass = istft(H * lowmask)
    # vokal: harmonska sredina 220–6000 Hz bez pozadine koja se ponavlja (REPET-SIM)
    Hm = H * ((freqs >= 220) & (freqs < 6000))[:, None]
    mag = np.abs(Hm)
    filt = librosa.decompose.nn_filter(mag, aggregate=np.median, metric="cosine",
                                       width=int(librosa.time_to_frames(2, sr=sr, hop_length=HOP)))
    filt = np.minimum(mag, filt)
    mask_v = librosa.util.softmask(mag - filt, 4 * filt, power=2)
    voc = istft(mask_v * Hm)
    # ostalo: harmonsko što nije vokal ni bas, plus strane
    other_mid = istft(H * (1 - lowmask) - mask_v * Hm)
    other = np.stack([other_mid + istft(Hs), other_mid - istft(Hs)])
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    for name, sig in [("vocals", voc), ("bass", bass), ("drums", drums.T), ("other", other.T)]:
        res[name] = out / f"{name}.wav"
        sf.write(str(res[name]), sig, sr)
    return res


if __name__ == "__main__":
    for k, v in separate_dsp(Path(sys.argv[1]), Path(sys.argv[2])).items():
        print(k, v)
