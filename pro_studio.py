"""Piano roll, sample editing and bounded WAV production."""
import numpy as np
from common import SAMPLE_RATE as SR
from audio import decode_pcm
from luxury_studio import master, write_wav

def piano(notes,bpm=128,bars=4,attack=.01,decay=.08,sustain=.65,release=.12,waveform='Sine'):
    if not 40<=bpm<=250 or not 1<=bars<=32:raise ValueError('Invalid tempo or duration')
    step=SR*60/bpm/4; out=np.zeros(int(bars*16*step),np.float32)
    for pitch,st,length in notes:
        start=int(st*step); n=min(len(out)-start,int(length*step+release*SR))
        if n<=0:continue
        t=np.arange(n)/SR; phase=t*440*2**((pitch-69)/12); held=length*step/SR
        env=np.minimum(1,t/max(.001,attack))*(sustain+(1-sustain)*np.exp(-np.maximum(0,t-attack)/max(.001,decay)))
        env*=np.clip(1-np.maximum(0,t-held)/max(.001,release),0,1)
        waves={'Sine':lambda:np.sin(2*np.pi*phase),'Saw':lambda:2*(phase%1)-1,'Square':lambda:np.sign(np.sin(2*np.pi*phase)),'Dual':lambda:.65*np.sin(2*np.pi*phase)+.35*np.sin(4*np.pi*phase)}
        out[start:start+n]+=waves[waveform]()*env*.22
    return np.repeat(np.tanh(out)[:,None],2,axis=1)

def edit_sample(x,start,end,operation):
    a,b=int(start*SR),int(end*SR)
    if not 0<=a<b<=len(x):raise ValueError('Selection outside sample')
    if operation=='Trim':return x[a:b].copy()
    if operation=='Delete':return np.concatenate((x[:a],x[b:]))
    y=x.copy()
    if operation=='Reverse':y[a:b]=y[a:b][::-1]
    elif operation=='Fade in':y[a:b]*=np.linspace(0,1,b-a)[:,None]
    elif operation=='Fade out':y[a:b]*=np.linspace(1,0,b-a)[:,None]
    elif operation=='Normalize':y[a:b]=master(y[a:b])
    return y
