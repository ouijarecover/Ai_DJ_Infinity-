from common import *

class LiveChannel:
    def __init__(self):
        self.voice = None
        self.gain = (1., 1.)
        self.settings = {}
        self.cue = False
        self.rate = 1.
        self.reverse = False
        self.history = np.zeros((44100,2),np.float32)
        self.clock = 0
    def play(self, sound, loops=0):
        self.voice = [np.asarray(sound, dtype=np.int16), 0., loops, False]
        self.clock = 0
        self.history = np.zeros((44100,2),np.float32)
    def stop(self): self.voice = None
    def pause(self):
        if self.voice: self.voice[3] = True
    def unpause(self):
        if self.voice: self.voice[3] = False
    def get_busy(self): return self.voice is not None
    def set_volume(self, left, right=None): self.gain = (left,left if right is None else right)
    def render(self,n):
        v=self.voice
        if v is None or v[3]: return np.zeros((n,2),np.float32)
        data,pos,loops,_=v
        if not len(data):
            if self.voice is v: self.voice=None
            return np.zeros((n,2),np.float32)
        idx=pos+np.arange(n)*self.rate
        valid=idx<len(data) if loops==0 else np.ones(n,dtype=bool)
        ix=idx%len(data); ix=(len(data)-1-ix) if self.reverse else ix; lo=ix.astype(int); hi=np.minimum(lo+1,len(data)-1)
        x=((data[lo]*(1-(ix-lo)[:,None])+data[hi]*(ix-lo)[:,None])*valid[:,None]/32768.0).astype(np.float32)
        v[1]=float((pos+n*self.rate)%len(data) if loops==-1 else pos+n*self.rate)
        if loops==0 and v[1]>=len(data) and self.voice is v: self.voice=None
        s=self.settings; t=(self.clock+np.arange(n))/SAMPLE_RATE; self.clock+=n
        hist=np.concatenate((self.history,x)); self.history=hist[-44100:]
        def delay(sec):
            return hist[44100+np.arange(n)-np.clip(np.asarray(sec*SAMPLE_RATE,dtype=int),1,44099)]
        if s:
            low=np.column_stack([np.convolve(hist[-n-64:,i],np.ones(45)/45,'same')[-n:] for i in range(2)])
            smooth=np.column_stack([np.convolve(hist[-n-64:,i],np.ones(8)/8,'same')[-n:] for i in range(2)])
            x=(low*s['low']+(smooth-low)*s['mid']+(x-smooth)*s['high']).astype(np.float32)
            f=s['filter']; x=(x*(1-abs(f))+abs(f)*(low if f<0 else x-low))
            if s['echo']: x=x+delay(30/max(40,s['bpm']))*.45
            if s['reverb']: x=x+delay(.037)*.25+delay(.079)*.15
            if s['flange']: x=x+delay(.002+.0015*np.sin(t*2))* .4
            if s['gate']: x*=np.where((t*s['bpm']/30)%1<.55,1,.08)[:,None]
            if s['crush']: x=np.round(x*16)/16
            for name,a in s['fx'].items():
                if name in ('Pingpong','Tape delay','Vocal doubler','Chorus','Phaser','Granular'):
                    sec={'Pingpong':30/max(40,s['bpm']),'Tape delay':.35,'Vocal doubler':.025,'Chorus':.012,'Phaser':.002,'Granular':.045}[name]
                    wet=delay(sec+.001*np.sin(t*4))
                    if name=='Pingpong': wet=wet[:,::-1]
                    x=x*(1-a*.4)+wet*a*.55*(-1 if name=='Phaser' else 1)
                elif name in ('Distortion','Overdrive'): x=np.tanh(x*(1+a*6))
                elif name=='Compressor': x*=np.minimum(1,(1-.65*a)/np.maximum(np.max(abs(x),axis=1,keepdims=True),1e-6))
                elif name in ('Sidechain','Tremolo','Glitch'):
                    p=(t*s['bpm']/60)%1; env=p**.5 if name=='Sidechain' else (.5+.5*np.sin(t*25) if name=='Tremolo' else (p*8%1<.55)); x*= (1-a+a*env[:,None])
                elif name=='Auto pan': x*=np.column_stack((1-a*.5*np.sin(t*3),1+a*.5*np.sin(t*3)))
                elif name=='Resonance': x+=a*(x-low)*.6
        return x.astype(np.float32)


class LiveEngine:
    def __init__(self,device=None,channels=2):
        import sounddevice as sd
        self.channels=[LiveChannel() for _ in range(40)]
        self.master=(True,False,False); self.record=None; self.dropped=0; self.output_channels=channels
        self.stream=sd.OutputStream(device=device,samplerate=SAMPLE_RATE,channels=channels,dtype='float32',blocksize=512,callback=self.callback)
        self.stream.start()
    def callback(self,out,frames,timing,status):
        master=np.zeros((frames,2),np.float32); cue=master.copy()
        for c in self.channels:
            if not c.get_busy(): continue
            x=c.render(frames)
            master+=x*np.asarray(c.gain,dtype=np.float32)
            if c.cue: cue+=x*.7
        limiter,wide,sub=self.master
        if wide:
            m=master.mean(axis=1); master=m[:,None]+(master-m[:,None])*1.5
        if sub:
            m=master.mean(axis=1); master+=np.convolve(np.pad(m,(22,22)),np.ones(45)/45,'valid')[:,None]*.25
        master=np.tanh(master) if limiter else np.clip(master,-1,1)
        self.meter_block=master.copy()
        out[:,:2]=master
        if self.output_channels==4: out[:,2:]=np.clip(cue,-1,1)
        q=self.record
        if q is not None:
            try: q.put_nowait((np.clip(master,-1,1)*32767).astype('<i2').tobytes())
            except queue.Full: self.dropped+=1
    def stop(self):
        for c in self.channels:c.stop()
    def close(self): self.stream.stop(); self.stream.close()


def decode_pcm(path):
    errors = []
    try:
        import soundfile as sf
        data, sr = sf.read(path, dtype="float32", always_2d=True)
    except Exception as exc:
        errors.append(str(exc))
        try:
            with wave.open(path, 'rb') as f:
                sr=f.getframerate(); channels=f.getnchannels(); width=f.getsampwidth()
                raw=f.readframes(f.getnframes())
            if width==1: data=(np.frombuffer(raw,np.uint8).astype(np.float32)-128)/128
            elif width==2: data=np.frombuffer(raw,'<i2').astype(np.float32)/32768
            elif width==3:
                b=np.frombuffer(raw,np.uint8).reshape(-1,3).astype(np.int32)
                v=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16); data=((v^0x800000)-0x800000).astype(np.float32)/8388608
            elif width==4: data=np.frombuffer(raw,'<i4').astype(np.float32)/2147483648
            else: raise ValueError('Niet-ondersteund WAV-formaat')
            data=data.reshape(-1,channels)
        except Exception as exc2:
            errors.append(str(exc2))
            try:
                import shutil
                exe=shutil.which('ffmpeg')
                if not exe: raise RuntimeError('FFmpeg is missing')
                proc=subprocess.run([exe,'-v','error','-i',str(path),'-f','s16le','-ac','2','-ar',str(SAMPLE_RATE),'-'],capture_output=True,check=True)
                return np.frombuffer(proc.stdout,'<i2').reshape(-1,2).copy()
            except Exception as exc3:
                raise RuntimeError('Cannot read audio. Use PCM WAV or install soundfile for MP3/FLAC/OGG. '+str(exc3)) from exc2
    if not len(data): raise ValueError('Empty audio file')
    if data.shape[1]==1: data=np.repeat(data,2,axis=1)
    data=data[:,:2]
    if sr!=SAMPLE_RATE:
        pos=np.arange(max(1,round(len(data)*SAMPLE_RATE/sr)),dtype=np.float64)*sr/SAMPLE_RATE
        data=np.column_stack([np.interp(pos,np.arange(len(data)),data[:,i]) for i in range(2)])
    return np.ascontiguousarray(np.clip(data*32768,-32768,32767).astype(np.int16))


def attach_sounddevice_backend(engine):
    global pygame, MIDI_AVAILABLE
    # Keep the existing DJ UI and replace only its audio API.
    MIDI_AVAILABLE=False
    pygame.__dict__.update(SimpleNamespace(mixer=SimpleNamespace(Channel=lambda i:engine.channels[i],Sound=decode_pcm,stop=engine.stop),sndarray=SimpleNamespace(make_sound=lambda a:np.ascontiguousarray(a,dtype=np.int16),array=lambda a:np.asarray(a)),quit=lambda:None).__dict__)


class AndroidEngine(LiveEngine):
    def __init__(self):
        self.channels=[LiveChannel() for _ in range(40)]
        self.master=(True,False,False); self.record=None; self.dropped=0; self.output_channels=2
        self.stream=None; self.backend_name=''; self.error=''; self.callback_error=''; self.output_rate=SAMPLE_RATE; self._fraction=0.0
    def callback(self,out,frames,timing,status):
        try:
            if self.output_rate == SAMPLE_RATE:
                super().callback(out,frames,timing,status)
            else:
                exact=frames*SAMPLE_RATE/self.output_rate+self._fraction
                count=max(1,int(exact)); self._fraction=exact-count
                buf=np.zeros((count,2),np.float32)
                super().callback(buf,count,timing,status)
                pos=np.linspace(0,count-1,frames)
                for i in range(2): out[:,i]=np.interp(pos,np.arange(count),buf[:,i])
        except Exception as exc:
            self.callback_error=str(exc); out.fill(0)
    def start(self,device=None):
        errors=[]
        if self.stream is not None:
            self.close()
        if hasattr(sys, 'getandroidapilevel') or os.environ.get('ANDROID_ROOT'):
            try:
                from android_audio import AndroidOutput
                native=AndroidOutput(self)
                native.start()
                self.stream=native; self.backend_name='Android AAudio'; self.error=''
                return
            except Exception as exc:
                errors.append(str(exc))
        try:
            import sounddevice as sd
        except Exception as exc:
            raise RuntimeError(' | '.join(errors+[str(exc)])) from exc
        devices=[device]
        if device is None:
            try:
                devices.extend(i for i,d in enumerate(sd.query_devices()) if d['max_output_channels']>=2)
            except Exception as exc: errors.append(str(exc))
        for dev in devices:
            rates=[SAMPLE_RATE,48000]
            try:
                rate=int(sd.query_devices(dev,'output')['default_samplerate'])
                if rate not in rates: rates.append(rate)
            except Exception: pass
            for rate in rates:
                for block in (1024,2048,0):
                    stream=None
                    try:
                        self.output_rate=rate; self._fraction=0.
                        stream=sd.OutputStream(device=dev,samplerate=rate,channels=2,dtype='float32',blocksize=block,callback=self.callback)
                        stream.start(); self.stream=stream; self.backend_name='SoundDevice'; self.error=''; return
                    except Exception as exc:
                        errors.append(f'{dev}/{rate}/{block}: {exc}')
                        if stream is not None:
                            try: stream.close()
                            except Exception: pass
        self.error=' | '.join(errors); raise RuntimeError(self.error)
    def close(self):
        if self.stream is not None:
            try: self.stream.stop()
            finally: self.stream.close(); self.stream=None

