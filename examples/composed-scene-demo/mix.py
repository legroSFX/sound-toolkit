import os
import wave,glob,os,sys,math,re
import numpy as np
sys.argv=[sys.argv[0]]
import importlib.util
spec=importlib.util.spec_from_file_location("scene",os.path.join(os.path.dirname(os.path.abspath(__file__)),"scene.py")); sc=importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
SR=44100; D=int(sc.DUR*SR)+SR
def rd(p):
    w=wave.open(p); x=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float64)/32768; return x.reshape(-1,w.getnchannels())
def stereo(x): return np.repeat(x,2,1) if x.shape[1]==1 else x
mix=np.zeros((D,2))
def place(x,t,db=0.0,pan=0.0):
    x=stereo(x)*10**(db/20); a=(pan+1)*math.pi/4; l,r=math.cos(a)*1.4142,math.sin(a)*1.4142
    s=int(t*SR); n=min(len(x),D-s)
    if n>0: mix[s:s+n,0]+=x[:n,0]*l; mix[s:s+n,1]+=x[:n,1]*r
# ambience loop with crossfade
amb=stereo(rd(os.path.join(sc.AUD,"ambience_night_forest_loop_01.wav"))); cf=SR
pos=0; period=len(amb)-cf
while pos<D:
    seg=amb.copy(); seg[:cf]*=np.linspace(0,1,cf)[:,None]; seg[-cf:]*=np.linspace(1,0,cf)[:,None]
    n=min(len(seg),D-pos); mix[pos:pos+n]+=seg[:n]*10**(-34/20)/ (10**(-61.6/20)); pos+=period
fade=np.ones(D); fade[:SR]=np.linspace(0,1,SR); fade[-4*SR:]=np.linspace(1,0,4*SR)
cnt={}
GAIN={"monster_hurt":-5,"land":-6,"jump":-5,"dash":-4,"sword_swing":-5,"ui_confirm":-4,"coin_pickup":-3,"buff_apply":-3,"potion_drink":-3,"monster_death":-3}
for t,e in sc.EV:
    fs=sorted(glob.glob(os.path.join(sc.AUD,e+"_0?.wav"))); k=cnt.get(e,0); cnt[e]=k+1
    place(rd(fs[k%len(fs)]),t,GAIN.get(e,-1.5),sc.PAN.get(e,0.0))
steps=sorted(glob.glob(os.path.join(sc.AUD,"footsteps_forest_0?.wav")))
tt=3.0;k=0
while tt<5.5: place(rd(steps[k%len(steps)])[:int(0.35*SR)],tt,-12,-0.1); tt+=0.42; k+=1
mix*=fade[:,None]
pk=np.abs(mix).max(); print("peak before",round(20*math.log10(pk),1),"dB")
mix*=10**(-1.0/20)/pk
with wave.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"mix.wav"),"wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix,-1,1)*32767).astype("<i2").tobytes())
print("events",len(sc.EV),{k:v for k,v in cnt.items()})
