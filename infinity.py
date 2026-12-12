from common import *
from mixer import DJMixerApp
from deck import DJDeck
from skin_panel import open_panel

class InfinityApp(DJMixerApp):
    def all_decks(self):
        return tuple(getattr(self, "deck_"+k) for k in "abcdefgh" if hasattr(self,"deck_"+k))

    def __init__(self, root):
        self._mix_pending = False
        self._fade_seconds = 8.0
        super().__init__(root)
        for k,ch in zip('EFGH',(4,5,18,19)):
            deck = DJDeck(root,ch,'DECK '+k,'#00d4ff' if k in 'EG' else '#ff4d94',self.update_mix,self.sync_decks,self.log_played_track,self.receive_grabbed_loop)
            setattr(self,'deck_'+k.lower(),deck)
        self.update_mix()
        root.protocol('WM_DELETE_WINDOW',self.close)


    def get_visible_left_deck(self):
        return getattr(self,"deck_"+self.left_active_layer.lower())

    def get_visible_right_deck(self):
        return getattr(self,"deck_"+self.right_active_layer.lower())

    def switch_deck_layer(self,side,layer):
        self.select_layer(layer)

    def select_layer(self, k):
        if k not in 'ABCDEFGH' or len(k)!=1: return
        if k in 'ACEG': self.left_active_layer = k
        else: self.right_active_layer = k


    def import_folder(self):
        folder = filedialog.askdirectory()
        if not folder:
            return
        known = set(self.all_playlist_paths)
        for base, _, files in os.walk(folder):
            for f in files:
                path = os.path.join(base,f)
                if f.lower().endswith((".mp3",".wav",".ogg",".flac")) and path not in known:
                    self.all_playlist_paths.append(path)
                    known.add(path)
        self._refresh_playlist_view()

    def panic(self):
        self.automix_active = self.continuous_automix = self.seq_running = False
        self._mix_pending = False
        self.lead_synth.arp_enabled = False
        for d in self.all_decks():
            d._load_generation += 1
            d._loading = False
            d.stop()
        pygame.mixer.stop()
        self.automix_btn.config(bg="#2b2b36",fg="#00d4ff")
        self.cont_btn.config(bg="#2b2b36",fg="#ffcc00")
        self.seq_btn.config(text="▶ DRUMS OFF",bg="#2b2b36",fg="#00ff88")
        self.arp_btn.config(text="ARP: OFF",bg="#2b2b36",fg="#ffcc00")

    def close(self):
        self.panic()
        if self.is_recording:
            self.toggle_recording()
        if self.midi_in:
            self.midi_in.close()
        pygame.quit()
        self.root.destroy()

    def _wait_mix_ready(self, target, source):
        self._mix_pending = True
        generation = target._load_generation
        deadline = time.monotonic()+60
        def wait(stage=0):
            if not self._mix_pending or generation != target._load_generation or time.monotonic()>deadline:
                self._mix_pending=False
                return
            if target._loading or target._busy or target._pending_dsp:
                self.root.after(100,lambda:wait(stage))
                return
            if target.raw_samples is None:
                self._mix_pending=False
                return
            if stage==0:
                target.sync_to_bpm(source.effective_bpm)
                self.root.after(100,lambda:wait(1))
                return
            self._mix_pending=False
            if not self.automix_active:
                self.toggle_automix()
        self.root.after(100,wait)

    def _ui_loop(self):
        while True:
            try:
                callback,args = UI_QUEUE.get_nowait()
            except queue.Empty:
                break
            try:
                callback(*args)
            except Exception:
                traceback.print_exc()
        for d in self.all_decks():
            if d.is_playing and not d.is_paused and not d.channel.get_busy():
                d.is_playing=False
                d.play_btn.config(text="▶ PLAY",bg="#28a745",fg="white")
                d.play_offset_samples=0
                d.seek_to_ratio(0)
        try:
            super()._ui_loop()
        except Exception:
            traceback.print_exc()
            self.root.after(100, self._ui_loop)

    def open_pro(self):
        win = open_panel(self, "PRO FX / 16 CUES")
        pick = tk.StringVar(value=self.left_active_layer)
        tk.OptionMenu(win,pick,*"ABCDEFGH").pack(fill="x")
        def deck(): return getattr(self,"deck_"+pick.get().lower())
        status = tk.Label(win,text="Select deck • live FX",fg="white",bg="#151821")
        status.pack(fill="x")
        cues = tk.Frame(win,bg="#151821"); cues.pack(fill="x")
        store = tk.BooleanVar(value=False)
        tk.Checkbutton(cues,text="Store cue",variable=store).grid(row=0,column=0,columnspan=8,sticky="w")
        def cue(i):
            d=deck()
            if d.processed_samples is None:
                status.config(text="Load a track first"); return
            if store.get():
                d.cue_ratios[i]=d._current_progress_ratio()
                db=load_cue_database(); key=os.path.abspath(d.current_filepath)
                db[key]={"cues":d.cue_ratios,"bpm":d.base_bpm,"key":d.camelot_key,"energy":d.energy_level}; save_cue_database(db)
                d.redraw_waveform(); status.config(text=f"Cue {i+1} saved")
            elif d.cue_ratios[i] is not None:
                d.loop_active=False; d.seek_to_ratio(d.cue_ratios[i]); d.redraw_waveform()
                status.config(text=f"Cue {i+1} gekozen")
            else: status.config(text="Empty cue: select Store cue")
        for i in range(16):
            tk.Button(cues,text=f"CUE {i+1}",bg="#6f42c1",fg="white",command=lambda i=i:cue(i)).grid(row=1+i//8,column=i%8,sticky="ew")
        for i in range(8): cues.columnconfigure(i,weight=1)
        fxbox=tk.Frame(win); fxbox.pack(fill="both",expand=True)
        names=("Chorus","Phaser","Pingpong","Tape delay","Distortion","Overdrive","Compressor","Sidechain","Tremolo","Auto pan","Vocal doubler","Granular","Resonance","Glitch")
        sliders={}
        for i,name in enumerate(names):
            cell=tk.Frame(fxbox);cell.grid(row=i//2,column=i%2,sticky="ew")
            tk.Label(cell,text=name).pack(side="left")
            scale=tk.Scale(cell,from_=0,to=100,orient="horizontal");scale.pack(side="right",fill="x",expand=True);sliders[name]=scale
        for i in range(2): fxbox.columnconfigure(i,weight=1)
        def refresh(*_):
            for name,scale in sliders.items():scale.set(deck()._extra_fx.get(name,0)*100)
        pick.trace_add("write",refresh);refresh()
        def apply():
            deck()._extra_fx={name:scale.get()/100 for name,scale in sliders.items() if scale.get()};deck().apply_dsp_async();status.config(text="FX active")
        tk.Button(win,text="APPLY EFFECTS",command=apply,bg="#008060",fg="white").pack(fill="x")
        def reverse():
            d=deck();d._reverse=not d._reverse;d.apply_dsp_async();status.config(text=f"Reverse: {d._reverse}")
        tk.Button(win,text="REVERSE",command=reverse).pack(fill="x")
        live=tk.Frame(win);live.pack(fill='x')
        def toggle_effect(method, attr, label):
            d=deck();getattr(d,method)();status.config(text=f"{label}: {'ON' if getattr(d,attr) else 'OFF'}")
        for label,method,attr in [('ECHO','toggle_echo','echo_enabled'),('REVERB','toggle_reverb','reverb_enabled'),('GATE','toggle_gate','gate_enabled'),('CRUSH','toggle_crush','crush_enabled'),('FLANGER','toggle_flange','flange_enabled'),('BASS KILL','toggle_bass_kill','bass_kill_active')]:
            tk.Button(live,text=label,command=lambda m=method,a=attr,l=label:toggle_effect(m,a,l)).pack(side='left',expand=True,fill='x')
        speed=tk.Frame(win);speed.pack(fill='x')
        tk.Label(speed,text='TEMPO %').pack(side='left')
        pitch=tk.Scale(speed,from_=-20,to=20,resolution=.1,orient='horizontal',command=lambda v:deck().pitch_slider.set(float(v)))
        pitch.set(deck().pitch_slider.get());pitch.pack(side='left',expand=True,fill='x')
        pick.trace_add('write',lambda *_:pitch.set(deck().pitch_slider.get()))
        tk.Button(speed,text='RESET DSP',command=lambda:(deck().reset_dsp(),status.config(text='DSP reset'))).pack(side='right')
        bpm=tk.Entry(win);bpm.insert(0,"128");bpm.pack(fill="x")
        def set_bpm():
            try:
                value=float(bpm.get())
                if not 30<=value<=300: raise ValueError()
                deck().base_bpm=value;deck()._update_bpm_display();status.config(text="BPM corrected")
            except ValueError:status.config(text="Enter BPM between 30 and 300")
        tk.Button(win,text="SET ANALYZED BPM",command=set_bpm).pack(fill="x")
        def phase():
            d=deck();others=[x for x in self.all_decks() if x is not d and x.is_playing and not x.is_paused and x.processed_samples is not None]
            if not others or d.processed_samples is None:return
            ref=others[0];spb=60/d.effective_bpm*SAMPLE_RATE; rpb=60/ref.effective_bpm*SAMPLE_RATE
            cur=d._current_sample_index();delta=((ref._current_sample_index()/rpb-cur/spb+0.5)%1-0.5)*spb
            d.seek_to_ratio(max(0,min(len(d.processed_samples)-1,cur+delta))/len(d.processed_samples))
        tk.Button(win,text="ALIGN ESTIMATED BEAT PHASE",command=phase).pack(fill="x")


class InfinityV12(InfinityApp):
    def __init__(self,root,engine):
        self.engine=engine; self.rec_thread=None; self.rec_queue=None; self.rec_error=None
        super().__init__(root)
        root.title('PyDJ ULTRA INFINITY v12 — Live audio & AI Studio')
        self.title_lbl.config(text='PyDJ INFINITY v12')
        for d in self.all_decks():
            d.apply_dsp_async=lambda d=d:self.live_settings(d)
            d._current_sample_index=lambda d=d:self.position(d)
            d.set_effective_volume=lambda factor,auto_gain_enabled=True,split_cue=False,d=d:self.live_gain(d,factor,auto_gain_enabled)
            d._ai_stems={}
            old=d.load_from_path
            def load(path,auto_play=False,d=d,old=old):
                d._ai_stems={}; d.channel.settings={};d.channel.rate=1.;old(path,auto_play)
            d.load_from_path=load
            self.live_settings(d)
        self.update_mix()
        self.root.after(50, self._ui_loop)
    def position(self,d):
        if d.processed_samples is None:return 0
        v=d.channel.voice
        if d.is_playing and v is not None:
            start=len(d.processed_samples)-len(v[0]) if not d.loop_active else d.loop_start_sample
            return max(0,min(len(d.processed_samples)-1,int(start+v[1])))
        return max(0,min(len(d.processed_samples)-1,d.play_offset_samples))
    def live_gain(self,d,factor,ag):
        d.effective_gain=min(1.,d.volume*factor*(d.auto_gain_mult if ag else 1.));d.channel.set_volume(d.effective_gain);d.channel.cue=d.pfl_active
    def live_settings(self,d):
        d.channel.reverse=d._reverse
        d.channel.rate=d.pitch_ratio*2**(d.semitone_shift/12)
        if d.key_lock: d.key_lock=False; d.keylock_btn.config(bg='#2b2b36',fg='#cccccc')
        d.channel.settings=dict(low=0 if d.bass_kill_active else d.low_slider.get(),mid=d.mid_slider.get(),high=d.high_slider.get(),filter=d.filter_slider.get(),echo=d.echo_enabled,reverb=d.reverb_enabled,flange=d.flange_enabled,gate=d.gate_enabled,crush=d.crush_enabled,bpm=d.effective_bpm,fx=d._extra_fx.copy())
    def _ui_loop(self):
        if hasattr(self,'master_limiter_enabled'):
            for d in self.all_decks():
                if hasattr(d,'_ai_stems'): self.live_settings(d)
            self.engine.master=(self.master_limiter_enabled,self.stereo_wide_enabled,self.sub_enhance_enabled)
        super()._ui_loop()
    def _capture_mix_slice(self,dt): pass # actual callback output is recorded instead
    def toggle_recording(self):
        if self.is_recording:
            self.engine.record=None; self.is_recording=False; self.rec_queue.put(None);self.rec_thread.join();self.rec_btn.config(text='REC');messagebox.showinfo('Recorder',self.rec_error or f'Saved: {self.rec_path}\nDropped blocks: {self.engine.dropped}');return
        path=filedialog.asksaveasfilename(defaultextension='.wav',filetypes=[('WAV','*.wav')]);
        if not path:return
        self.rec_path=path;self.rec_error=None;self.rec_queue=queue.Queue(256);self.engine.dropped=0
        def writer():
            try:
                with wave.open(path,'wb') as f:
                    f.setnchannels(2);f.setsampwidth(2);f.setframerate(SAMPLE_RATE)
                    while True:
                        chunk=self.rec_queue.get()
                        if chunk is None:break
                        f.writeframesraw(chunk)
            except Exception as e:
                self.rec_error=str(e)
                while self.rec_queue.get() is not None:pass
        self.rec_thread=threading.Thread(target=writer,daemon=True);self.rec_thread.start();self.engine.record=self.rec_queue;self.is_recording=True;self.rec_btn.config(text='STOP REC')
    def close(self):
        if self.is_recording:self.toggle_recording()
        super().close(); self.engine.close()
    def ai_studio(self):
        w=open_panel(self, 'AI Studio - local models');pick=tk.StringVar(value=self.left_active_layer);tk.OptionMenu(w,pick,*'ABCDEFGH').pack(fill='x');status=tk.Label(w,text='Demucs / MusicGen — model download required',wraplength=550);status.pack(fill='x')
        def deck():return getattr(self,'deck_'+pick.get().lower())
        def job(kind):
            d=deck();src=d.current_filepath
            if not src or not os.path.isfile(src):status.config(text='Load a track first');return
            folder=filedialog.askdirectory(title='AI output folder');
            if not folder:return
            status.config(text='AI is processing the track…');gen=d._load_generation
            def worker():
                try:
                    if kind=='stems':
                        subprocess.run([sys.executable,'-m','demucs','-n','htdemucs','-o',folder,src],check=True)
                        base=os.path.join(folder,'htdemucs',os.path.splitext(os.path.basename(src))[0]);paths={k:os.path.join(base,k+'.wav') for k in ('vocals','drums','bass','other')}
                        if not all(os.path.isfile(p) for p in paths.values()):raise RuntimeError('Missing stems')
                        def done():
                            if d._load_generation==gen:d._ai_stems=paths
                            status.config(text='Stems saved: '+base)
                        UI_QUEUE.put((done,()))
                    else:
                        # Melody-conditioned generation, a new musical variation rather than a stem remix.
                        from audiocraft.models import MusicGen
                        from audiocraft.data.audio import audio_write
                        import torchaudio
                        model=MusicGen.get_pretrained('facebook/musicgen-melody');model.set_generation_params(duration=15)
                        melody,sr=torchaudio.load(src); result=model.generate_with_chroma(['electronic dance remix, strong drums and bass'],melody[None,:,:sr*15],sr)
                        dest=os.path.join(folder,'remix_'+str(int(time.time())));audio_write(dest,result[0].cpu(),model.sample_rate,strategy='loudness');UI_QUEUE.put((status.config,({'text':'Remix saved: '+dest+'.wav'},)))
                except Exception as e:UI_QUEUE.put((status.config,({'text':'AI error: '+str(e)},)))
            threading.Thread(target=worker,daemon=True).start()
        tk.Button(w,text='AI STEMS: vocals / drums / bass / other',command=lambda:job('stems')).pack(fill='x');tk.Button(w,text='AI REMIX (15 seconds, MusicGen)',command=lambda:job('remix')).pack(fill='x')
        def load_stem(k):
            d=deck();p=d._ai_stems.get(k)
            if p:
                paths=d._ai_stems.copy();d.load_from_path(p);d._ai_stems=paths
            else:status.config(text='Separate the track first; load other stems using the file picker.')
        for k in ('vocals','drums','bass','other'):tk.Button(w,text='Load '+k,command=lambda k=k:load_stem(k)).pack(fill='x')

