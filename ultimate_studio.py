"""Bounded offline music generation, restoration and production tools."""
import numpy as np
from common import SAMPLE_RATE as SR
from audio import decode_pcm
from luxury_studio import write_wav

EFFECTS = ('DC removal','Noise gate','Stereo delay','Vinyl simulator','Analog tape','Rotary speaker','Lo-fi processor','Brickwall sample limiter','Declip interpolation','Convolution reverb','Harmonizer','Spectral filter','Bass subharmonics','Stereo chorus','Reverse reverb','Formant coloration','Vocoder (synthetic carrier)')

def effect(x,name,amount=.5):
    x=np.asarray(x,dtype=np.float32); a=float(amount)
    if not 0<=a<=1 or x.ndim!=2 or x.shape[1]!=2 or not len(x):raise ValueError('Invalid audio or amount')
    n=len(x);t=np.arange(n)/SR
    def delay(k):
        y=np.zeros_like(x)
        if k<n:y[k:]=x[:-k]
        return y
    def band(lo,hi):
        z=np.fft.rfft(x,axis=0);f=np.fft.rfftfreq(n,1/SR);z[(f<lo)|(f>hi)]=0
        return np.fft.irfft(z,n=n,axis=0)
    if name=='DC removal':y=x-x.mean(axis=0)
    elif name=='Noise gate':y=x*np.clip((np.max(abs(x),axis=1,keepdims=True)-.008)/.02,0,1)
    elif name=='Stereo delay':y=x+.45*delay(int(.28*SR))[:,::-1]
    elif name=='Vinyl simulator':y=band(100,6500)+np.random.default_rng(42).normal(0,.004,x.shape)
    elif name=='Analog tape':y=np.tanh(x*2.5)/np.tanh(2.5)
    elif name=='Rotary speaker':y=x*np.column_stack((.7+.3*np.sin(t*9),.7-.3*np.sin(t*9)))
    elif name=='Lo-fi processor':y=np.round(x[(np.arange(n)//5)*5]*32)/32
    elif name=='Brickwall sample limiter':y=np.clip(x,-.75,.75)
    elif name=='Declip interpolation':
        y=x.copy()
        for c in range(2):
            good=np.flatnonzero(abs(x[:,c])<.98)
            if len(good)>=2:y[:,c]=np.interp(np.arange(n),good,x[good,c])
    elif name=='Convolution reverb':
        k=min(SR//2,n);r=np.random.default_rng(7);ir=r.normal(0,1,k)*np.exp(-np.arange(k)/max(1,k/6));ir*=.3/max(1,np.linalg.norm(ir));size=1<<(n+k-2).bit_length();y=x+np.fft.irfft(np.fft.rfft(x,size,axis=0)*np.fft.rfft(ir,size)[:,None],size,axis=0)[:n]
    elif name=='Harmonizer':
        from common import time_stretch_ola
        shifted=time_stretch_ola(x,1,2**(7/12));y=x.copy();k=min(n,len(shifted));y[:k]+=.4*shifted[:k]
    elif name=='Spectral filter':y=band(150,4500)
    elif name=='Bass subharmonics':
        b=band(35,180);cross=np.cumsum(np.diff(np.signbit(b[:,0]),prepend=False));y=x+.25*(np.sin(np.pi*cross/2)*np.abs(b[:,0]))[:,None]
    elif name=='Stereo chorus':
        idx=np.maximum(0,np.arange(n)-(SR*(.015+.004*np.sin(t*4))).astype(int));y=x+.4*x[idx,::-1]
    elif name=='Reverse reverb':y=x+sum(delay(int(s*SR))[::-1]*g for s,g in ((.05,.2),(.1,.12),(.2,.08)))
    elif name=='Formant coloration':y=x+.7*band(500,900)-.4*band(1600,2600)
    elif name=='Vocoder (synthetic carrier)':
        y=np.zeros_like(x)
        for lo,hi in ((100,300),(300,600),(600,1200),(1200,2400),(2400,4800)):
            b=band(lo,hi);k=min(n,512);env=np.column_stack([np.convolve(abs(b[:,c]),np.ones(k)/k,'same') for c in range(2)]);y+=env*np.sin(2*np.pi*np.sqrt(lo*hi)*t)[:,None]*2
    else:raise ValueError('Unknown effect')
    return np.clip(x*(1-a)+y*a,-1,1).astype(np.float32)

def metrics(x):
    x=np.asarray(x);peak=float(np.max(abs(x)));rms=float(np.sqrt(np.mean(x*x)))
    return {'Sample peak dBFS':round(20*np.log10(max(peak,1e-10)),2),'RMS dBFS':round(20*np.log10(max(rms,1e-10)),2),'Clipped samples':int(np.sum(abs(x)>=.999)), 'DC left':float(x[:,0].mean()),'DC right':float(x[:,1].mean()),'Seconds':len(x)/SR}

def generate(bpm=128,bars=4,root=48,seed=1,bass=False):
    from pro_studio import piano
    bpm=float(bpm);bars=int(bars);root=int(root)
    if not 40<=bpm<=250 or not 1<=bars<=32 or not 24<=root<=84:raise ValueError('Invalid generator settings')
    r=np.random.default_rng(int(seed));scale=[0,2,3,5,7,8,10];notes=[]
    for i in range(0,bars*16,2 if bass else 4):
        pitch=root+int(r.choice(scale));notes.append((pitch,i,2))
    return piano(notes,bpm,bars,waveform='Dual' if bass else 'Sine')
