import sys, json, numpy as np, librosa
work=sys.argv[1]; sr=22050; hop=256
A=json.load(open(f'{work}/analysis.json'))
bas,_=librosa.load(f'{work}/stems/bass.wav',sr=sr)
f0,v,p=librosa.pyin(bas,fmin=35,fmax=260,sr=sr,hop_length=hop,frame_length=4096)
t=librosa.times_like(f0,sr=sr,hop_length=hop); m=librosa.hz_to_midi(f0)
on=librosa.onset.onset_detect(y=bas,sr=sr,hop_length=hop,units='time',backtrack=True)
notes=[];cur=None
for ti,mi,vi,pi in zip(t,m,v,p):
    ok=vi and pi>0.2 and not np.isnan(mi)
    if ok:
        if cur and abs(mi-cur['f'])<0.7 and ti-cur['e']<0.05: cur['e']=ti;cur['a'].append(mi);continue
        if cur and cur['e']-cur['s']>=0.07: notes.append(cur)
        cur={'s':ti,'e':ti,'f':mi,'a':[mi]}
    elif cur and ti-cur['e']>0.05:
        if cur['e']-cur['s']>=0.07: notes.append(cur)
        cur=None
if cur and cur['e']-cur['s']>=0.07: notes.append(cur)
bass=[{'s':round(float(n['s']),3),'e':round(float(n['e']+hop/sr),3),'p':int(round(float(np.median(n['a']))))} for n in notes]
# fold bass to playable bass range E1..G3
for n in bass:
    while n['p']<28: n['p']+=12
# map onto guitar: bass notes -> low strings (octave up if below E2)
TUNE=[40,45,50,55,59,64]  # E2 A2 D3 G3 B3 E4 (string 6..1)
def positions(pm,maxf=17):
    return [(s,pm-o) for s,o in enumerate(TUNE) if 0<=pm-o<=maxf]
def assign(seq,pref=7):
    prev=pref; out=[]
    for n in seq:
        pm=n['p']
        while pm<40: pm+=12
        while pm>TUNE[-1]+17: pm-=12
        pos=positions(pm)
        if not pos: out.append(None); continue
        best=min(pos,key=lambda sf:abs(sf[1]-prev)+(0.6 if sf[1]==0 and prev>4 else 0)+0.5*abs(sf[1]-pref))
        prev=best[1] if best[1]>0 else prev
        out.append({'str':best[0],'fret':best[1],'gp':pm})
    return out
mel=[n for n in A['notes']]
ma=assign(mel,pref=7)
for n,a in zip(mel,ma):
    if a: n.update(a)
ba=assign([{'p':n['p']+12 if n['p']<40 else n['p']} for n in bass],pref=2)
for n,a in zip(bass,ba):
    if a: n.update(a)
A['bass']=bass; A['notes']=mel
json.dump(A,open(f'{work}/analysis_g.json','w'),separators=(',',':'))
names=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
print('bass notes',len(bass))
from collections import Counter
print(Counter(names[n['p']%12] for n in bass).most_common(8))
for n in bass[40:70]: print(f"{n['s']:.1f} {names[n['p']%12]}{n['p']//12-1} s{6-n.get('str',0)} f{n.get('fret')}")
