"""Offline studio processors. No additional dependencies beyond NumPy."""
import numpy as np
from common import SAMPLE_RATE as SR

EFFECTS = ('Parametric EQ','Multiband Compressor','Studio Reverb','Noise Reduction','Bass Enhancer','Tube Saturation','Transient Shaper','Stereo Imager','Beat Repeat','Harmonic Exciter','Advanced Limiter','Reverse Delay','Dynamic EQ','Tape Saturation','Multiband Distortion','Ring Modulator','Frequency Shifter','Granular Delay','Sidechain Compressor','De-Esser','Spectral Freeze','Vocoder','Pitch Correction','Auto Tune')

def process(x, name, amount=.5, bpm=128, frequency=1000):
    x=np.asarray(x,dtype=np.float32); a=float(amount)
    if not 0<=a<=1 or not 40<=bpm<=250 or not 20<=frequency<=18000: raise ValueError('Invalid effect parameters')
    if not len(x) or a==0:return x.copy()
    t=np.arange(len(x))/SR
    def band(lo,hi):
        z=np.fft.rfft(x,axis=0); f=np.fft.rfftfreq(len(x),1/SR); z[(f<lo)|(f>hi)]=0
        return np.fft.irfft(z,n=len(x),axis=0).astype(np.float32)
    def comp(y,threshold=.2):
        peak=np.max(np.abs(y),axis=1,keepdims=True);return y*np.minimum(1,(threshold/np.maximum(peak,1e-8))**.7)
    def delay(s,reverse=False):
        k=max(1,int(s*SR)); y=np.zeros_like(x)
        if k<len(x): y[k:]=x[:-k][::-1] if reverse else x[:-k]
        return y
    if name=='Parametric EQ': y=x+band(frequency/1.414,frequency*1.414)*2
    elif name=='Multiband Compressor': y=sum(comp(band(l,h)) for l,h in [(0,250),(250,4000),(4000,SR/2)])
    elif name=='Studio Reverb': y=x+sum(delay(s)*g for s,g in [(.031,.28),(.057,.2),(.089,.17),(.137,.12),(.211,.08)])
    elif name=='Noise Reduction': y=x*np.minimum(1,np.max(abs(x),axis=1,keepdims=True)/.025)
    elif name=='Bass Enhancer': y=x+band(25,160)*1.5
    elif name in ('Tube Saturation','Tape Saturation'): y=np.tanh(x*(2 if name=='Tape Saturation' else 4))
    elif name=='Transient Shaper': y=x+np.diff(x,axis=0,prepend=x[:1])*1.5
    elif name=='Stereo Imager': y=x.mean(axis=1,keepdims=True)+(x-x.mean(axis=1,keepdims=True))*1.8
    elif name=='Beat Repeat':
        k=max(1,int(SR*60/bpm/2)); y=x[np.arange(len(x))%min(k,len(x))]
    elif name=='Harmonic Exciter': y=x+np.tanh(band(2000,10000)*6)*.3
    elif name=='Advanced Limiter': y=x*np.minimum(1,.85/np.maximum(np.max(abs(x),axis=1,keepdims=True),1e-8))
    elif name=='Reverse Delay': y=x+delay(.25,True)*.5
    elif name=='Dynamic EQ': b=band(frequency/2,frequency*2); y=x-b+comp(b,.12)
    elif name=='Multiband Distortion': y=band(0,250)+np.tanh(band(250,4000)*4)+band(4000,SR/2)
    elif name=='Ring Modulator': y=x*np.sin(2*np.pi*frequency*t)[:,None]
    elif name=='Frequency Shifter':
        z=np.fft.fft(x,axis=0); h=np.zeros(len(x));h[0]=1;h[1:(len(x)+1)//2]=2
        if len(x)%2==0:h[len(x)//2]=1
        y=(np.fft.ifft(z*h[:,None],axis=0)*np.exp(2j*np.pi*frequency*t)[:,None]).real
    elif name=='Granular Delay':
        k=2048; i=np.arange(len(x));y=x[np.maximum(0,i-k-(i%k)//2)]
    elif name=='Sidechain Compressor': y=x*(((t*bpm/60)%1)**.6)[:,None]
    elif name=='De-Esser': b=band(4500,10000);y=x-b+comp(b,.035)
    elif name=='Spectral Freeze':
        k=min(2048,len(x)); w=x[:k]*np.hanning(k)[:,None];y=w[np.arange(len(x))%k]
    elif name in ('Vocoder','Pitch Correction','Auto Tune'): raise NotImplementedError('Requires a dedicated pitch tracking or vocoder engine; not included.')
    else: raise ValueError('Unknown effect')
    return np.clip(x*(1-a)+y*a,-1,1).astype(np.float32)
