"""Offline production tools: 64-track WAV arrangement, beat and mastering export."""
import json, os, wave
import numpy as np
from audio import decode_pcm
from common import SAMPLE_RATE


def write_wav(path, data):
    with wave.open(path,'wb') as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SAMPLE_RATE)
        f.writeframes(np.clip(data*32767,-32768,32767).astype('<i2').tobytes())


def master(x, drive=1.0):
    x=np.asarray(x,dtype=np.float32)
    peak=float(np.max(np.abs(x))) if x.size else 0
    if peak>0: x=x/peak*.9
    return np.tanh(x*drive)/max(1.,np.tanh(drive))


def beat(bpm, pattern, bars=4, seed=13):
    bpm=float(bpm)
    if not 40<=bpm<=250 or not 1<=bars<=64: raise ValueError('Invalid tempo or bars')
    if len(pattern)!=4 or any(len(row) not in (128,256) for row in pattern): raise ValueError('Expected four 256-step rows')
    step=SAMPLE_RATE*60/bpm/4; n=int(bars*16*step); out=np.zeros(n,np.float32)
    t=np.arange(int(.3*SAMPLE_RATE))/SAMPLE_RATE; rng=np.random.default_rng(seed)
    noise=rng.uniform(-1,1,len(t)); sounds=[np.sin(2*np.pi*(48*t+5*(1-np.exp(-25*t))))*np.exp(-15*t),noise*np.exp(-25*t),np.diff(noise,prepend=0)*np.exp(-65*t)*.4,noise*np.exp(-30*t)*(.6+.4*np.cos(2*np.pi*90*t))]
    for i in range(bars*16):
        start=int(i*step)
        for row,s in zip(pattern,sounds):
            if row[i%len(row)]:
                k=min(len(s),n-start);out[start:start+k]+=s[:k]*.45
    return np.repeat(np.tanh(out)[:,None],2,axis=1)


def render(tracks, seconds):
    seconds=float(seconds)
    if not 1<=seconds<=600 or len(tracks)>128: raise ValueError('Maximum 128 tracks / 600 seconds')
    n=int(seconds*SAMPLE_RATE); mix=np.zeros((n,2),np.float32)
    for track in tracks:
        if track.get('mute'): continue
        start=max(0,int(float(track['start'])*SAMPLE_RATE)); gain=float(track['gain'])
        if start>=n: continue
        pcm=decode_pcm(track['path']); length=min(len(pcm),n-start)
        mix[start:start+length]+=pcm[:length].astype(np.float32)*(gain/32768)
    return master(mix)
