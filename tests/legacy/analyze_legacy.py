import sys, json, numpy as np, librosa
d = sys.argv[1]; sr=22050; hop=512
import os
L=lambda n: librosa.load(f'{d}/{n}.wav', sr=sr)[0] if os.path.exists(f'{d}/{n}.wav') else None
voc, bas, drm, oth = L('vocals'), L('bass'), L('drums'), L('other')
gtr, pno = L('guitar'), L('piano')
n = min(len(a) for a in (voc, bas, drm, oth))
oth = oth[:n] + (gtr[:n] if gtr is not None else 0) + (pno[:n] if pno is not None else 0)
voc, bas, drm = voc[:n], bas[:n], drm[:n]
mix = voc + bas + drm + oth
dur = len(mix)/sr
tempo, beats = librosa.beat.beat_track(y=mix, sr=sr, hop_length=hop, start_bpm=125)
beat_t = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
chroma = librosa.feature.chroma_cqt(y=oth+bas*0.5, sr=sr, hop_length=hop, bins_per_octave=36)
bchroma = librosa.feature.chroma_cqt(y=bas, sr=sr, hop_length=hop, fmin=librosa.note_to_hz('E1'), n_octaves=3, bins_per_octave=36)
bounds = np.concatenate([[0], beats, [chroma.shape[1]]])
C = librosa.util.sync(chroma, bounds, aggregate=np.median)
B = librosa.util.sync(bchroma, bounds, aggregate=np.median)
times = np.concatenate([[0], beat_t, [dur]])
names = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
labels=[]; T=[]
for r in range(12):
    for q,iv in [('',[0,4,7]),('m',[0,3,7]),('7',[0,4,7,10])]:
        t=np.zeros(12); t[[(r+i)%12 for i in iv]]=1; t[r]+=0.5
        T.append(t/np.linalg.norm(t)); labels.append((names[r]+q, r))
T=np.array(T)
Cn = C/ (np.linalg.norm(C,axis=0,keepdims=True)+1e-9)
Bn = B/(B.max(axis=0,keepdims=True)+1e-9)
score = T@Cn  # (K, frames)
roots = np.array([l[1] for l in labels])
score = score + 0.25*Bn[roots,:]
score[2::3] -= 0.04  # slight penalty for 7ths
energy = np.linalg.norm(C,axis=0)
# HMM
K=len(labels); prob = np.exp(score*12); prob/=prob.sum(0,keepdims=True)
trans = np.full((K,K),(1-0.85)/(K-1)); np.fill_diagonal(trans,0.85)
path = librosa.sequence.viterbi(prob, trans)
segs=[]
for i,k in enumerate(path):
    s,e=times[i],times[i+1]; lab=labels[k][0]
    if energy[i] < 0.05*energy.max(): lab='N'
    if segs and segs[-1]['c']==lab: segs[-1]['e']=e
    else: segs.append({'c':lab,'s':s,'e':e})
# key (Krumhansl)
maj=np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]); mn=np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
prof=chroma.mean(1); best=max([(np.corrcoef(prof,np.roll(p,i))[0,1],names[i]+m) for i in range(12) for p,m in [(maj,''),(mn,'m')]])
# melody
f0, vflag, vprob = librosa.pyin(voc, fmin=110, fmax=900, sr=sr, hop_length=hop, frame_length=2048)
ft = librosa.times_like(f0, sr=sr, hop_length=hop)
midi = librosa.hz_to_midi(f0)
notes=[]; cur=None
for t,m,v,p in zip(ft,midi,vflag,vprob):
    if v and p>0.25 and not np.isnan(m):
        mr=int(round(m))
        if cur and abs(m-cur['f'])<0.6 and t-cur['e']<0.06:
            cur['e']=t; cur['acc'].append(m); cur['f']=np.median(cur['acc'])
            continue
        if cur and cur['e']-cur['s']>=0.08: notes.append(cur)
        cur={'s':t,'e':t,'f':m,'acc':[m]}
    else:
        if cur and t-cur['e']>0.06:
            if cur['e']-cur['s']>=0.08: notes.append(cur)
            cur=None
if cur and cur['e']-cur['s']>=0.08: notes.append(cur)
notes=[{'s':round(n['s'],3),'e':round(n['e']+hop/sr,3),'p':int(round(float(np.median(n['acc']))))} for n in notes]
contour=[[round(float(t),3), (round(float(m),2) if (v and p>0.25 and not np.isnan(m)) else None)] for t,m,v,p in zip(ft[::2],midi[::2],vflag[::2],vprob[::2])]
segs=[{'c':s['c'],'s':round(float(s['s']),3),'e':round(float(s['e']),3)} for s in segs]
json.dump({'tempo':float(np.atleast_1d(tempo)[0]),'key':best[1],'duration':dur,'beats':[round(float(b),3) for b in beat_t],'chords':segs,'notes':notes,'contour':contour}, open(f'{d}/../analysis.json','w'))
print('tempo',tempo,'key',best, 'segs',len(segs),'notes',len(notes))
from collections import Counter
cnt=Counter(); [cnt.update({s['c']:s['e']-s['s']}) for s in segs]; print(cnt.most_common(12))
for s in segs[:60]: print(f"{s['s']:6.1f}-{s['e']:6.1f} {s['c']}")
