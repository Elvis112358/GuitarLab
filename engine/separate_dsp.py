import sys, numpy as np, librosa, soundfile as sf, scipy.signal as ss
src, out = sys.argv[1], sys.argv[2]
y, sr = librosa.load(src, sr=44100, mono=False)
L, R = y
mid, side = (L+R)/2, (L-R)/2
def stft(x): return librosa.stft(x, n_fft=4096, hop_length=1024)
def istft(X, n): return librosa.istft(X, hop_length=1024, length=n)
n = len(mid)
M = stft(mid); S = stft(side)
H, P = librosa.decompose.hpss(M, margin=(1.0, 2.0))
Hs, Ps = librosa.decompose.hpss(S, margin=(1.0, 2.0))
freqs = librosa.fft_frequencies(sr=sr, n_fft=4096)
# drums: percussive mid+side
drums = istft(P, n) + 0*istft(Ps, n)
drums_st = np.stack([istft(P,n)+istft(Ps,n), istft(P,n)-istft(Ps,n)])
# bass: harmonic mid below 220 Hz
lowmask = (freqs < 220)[:, None].astype(float)
bass = istft(H*lowmask, n)
# vocals: centre harmonic content 220-6000 Hz minus repeating background (REPET-SIM)
Hm = H*((freqs>=220)&(freqs<6000))[:,None]
mag, ph = np.abs(Hm), np.angle(Hm)
filt = librosa.decompose.nn_filter(mag, aggregate=np.median, metric='cosine', width=int(librosa.time_to_frames(2, sr=sr, hop_length=1024)))
filt = np.minimum(mag, filt)
mask_v = librosa.util.softmask(mag-filt, 4*filt, power=2)
voc = istft(mask_v*Hm, n)
# other: everything harmonic not vocal/bass, plus side
other_mid = istft(H*(1-lowmask) - mask_v*Hm, n)
other_st = np.stack([other_mid+istft(Hs,n), other_mid-istft(Hs,n)])
import os; os.makedirs(out, exist_ok=True)
for name, sig in [('vokal', voc), ('bas', bass), ('bubnjevi', drums_st.T), ('ostalo', other_st.T)]:
    sf.write(f'{out}/{name}.wav', sig, sr)
print('done', n/sr)
