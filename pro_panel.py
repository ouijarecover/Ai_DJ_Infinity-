"""Professional tools in the existing single-window interface."""
import tkinter as tk
from tkinter import filedialog
import os, json, time, copy, shutil
from pathlib import Path
import numpy as np
from skin_panel import open_panel
from luxury_panel import worker
from luxury_studio import write_wav
from audio import decode_pcm
from common import SAMPLE_RATE as SR, load_cue_database, save_cue_database
from pro_dsp import EFFECTS, process
from pro_studio import piano, edit_sample


def entry(w,label,value):
    tk.Label(w,text=label).pack(fill='x');v=tk.StringVar(value=str(value));tk.Entry(w,textvariable=v).pack(fill='x');return v

def button(w,label,fn):return tk.Button(w,text=label,command=fn).pack(fill='x',pady=2)

def statusline(w,text='Ready'):
    s=tk.StringVar(value=text);tk.Label(w,textvariable=s,wraplength=650).pack(fill='x');return s

def audition(app,x):
    if not getattr(app.engine.stream,'active',False):raise RuntimeError('Enable AUDIO first.')
    c=app.engine.channels[30];c.set_volume(app.master_volume);c.play(np.clip(x*32767,-32768,32767).astype(np.int16))

def open_professional(app):
    w=open_panel(app,'Professional Studio Edition')
    for label,fn in [('DJ control / 64 cues',deck_tools),('Piano roll / ADSR / dual oscillator',piano_roll),('Sample editor / undo / redo',sample_editor),('Professional FX / audio mastering',fx_studio),('Live spectrum / stereo meter',visualizer),('Playlist import / preview / missing files',library_tools),('Audio / system diagnostics',system_tools),('AI / model / provider tools',ai_tools)]:button(w,label,lambda fn=fn:fn(app))

def deck_tools(app):
    w=open_panel(app,'DJ control center'); pick=tk.StringVar(value=app.left_active_layer);tk.OptionMenu(w,pick,*'ABCDEFGH').pack(fill='x');s=statusline(w)
    def d():return getattr(app,'deck_'+pick.get().lower())
    store=tk.BooleanVar();tk.Checkbutton(w,text='Store cue',variable=store).pack()
    def cue(i):
        x=d()
        if x.processed_samples is None:s.set('Load a track first');return
        x.cue_ratios=(x.cue_ratios+[None]*64)[:64]
        if store.get():
            x.cue_ratios[i]=x._current_progress_ratio(); db=load_cue_database();db[os.path.abspath(x.current_filepath)]=dict(cues=x.cue_ratios,bpm=x.base_bpm,key=x.camelot_key,energy=x.energy_level);save_cue_database(db);s.set(f'Cue {i+1} stored')
        elif x.cue_ratios[i] is not None:x.loop_active=False;x.seek_to_ratio(x.cue_ratios[i]);s.set(f'Cue {i+1} recalled')
        else:s.set('Empty cue')
    grid=tk.Frame(w);grid.pack(fill='x')
    for i in range(64):tk.Button(grid,text=str(i+1),command=lambda i=i:cue(i)).grid(row=i//8,column=i%8,sticky='ew')
    for i in range(8):grid.columnconfigure(i,weight=1)
    bpm=entry(w,'Correct BPM',128);offset=entry(w,'Beat-grid offset in seconds',0);fade=entry(w,'Transition duration (seconds)',8)
    def apply():
        try:
            b,o,f=float(bpm.get()),float(offset.get()),float(fade.get())
            if not 30<=b<=300 or not -5<=o<=5 or not .5<=f<=60:raise ValueError('Out of range')
            d().base_bpm=b;d().beat_offset=o;d()._update_bpm_display();app._fade_seconds=f;s.set('Settings saved for current session')
        except Exception as e:s.set(str(e))
    button(w,'Apply BPM / grid offset / fade',apply)
    def align():
        x=d();others=[z for z in app.all_decks() if z is not x and z.is_playing and not z.is_paused and z.processed_samples is not None]
        if not others or x.processed_samples is None:s.set('Play another deck first');return
        r=others[0];p=60/x.effective_bpm;rp=60/r.effective_bpm;cur=x._current_sample_index()/SR;ref=r._current_sample_index()/SR
        delta=(( (ref-r.beat_offset)/rp-(cur-x.beat_offset)/p+.5)%1-.5)*p
        x.seek_to_ratio(max(0,min(.999,(cur+delta)*SR/len(x.processed_samples))));s.set('Estimated beat phase aligned')
    button(w,'Align estimated beat phase',align);button(w,'Sync tempo',lambda:app.sync_decks(d()));button(w,'Auto mix',app.trigger_smart_ai_mix)
    for n in (1,2,4,8,16,32):button(w,f'Loop {n} beats',lambda n=n:d().start_beat_loop(n))
    button(w,'Exit loop',lambda:d().exit_loop())
    for n in (16,32,64,128):
        button(w,f'Jump +{n} beats',lambda n=n:d().beat_jump(n))
        button(w,f'Jump -{n} beats',lambda n=n:d().beat_jump(-n))
    for z in app.all_decks():
        tk.Label(w,text=z.title+' volume').pack();slider=tk.Scale(w,from_=0,to=100,orient='horizontal');slider.set(z.vol_slider.get());slider.configure(command=lambda v,z=z:z.vol_slider.set(float(v)));slider.pack(fill='x')

def piano_roll(app):
    w=open_panel(app,'Piano roll / synthesizer');notes=set();page=[0];s=statusline(w,'Tap cells to add sixteenth notes. Eight pages of 16 steps.')
    bpm=entry(w,'BPM',128);attack=entry(w,'Attack seconds',.01);decay=entry(w,'Decay seconds',.08);sustain=entry(w,'Sustain 0–1',.65);release=entry(w,'Release seconds',.12)
    shape=tk.StringVar(value='Dual');tk.OptionMenu(w,shape,'Sine','Saw','Square','Dual').pack(fill='x');grid=tk.Frame(w);grid.pack(fill='x');history=[];future=[]
    def redraw():
        for c in grid.winfo_children():c.destroy()
        for row,p in enumerate(range(72,59,-1)):
            tk.Label(grid,text=('C C# D D# E F F# G G# A A# B'.split()[p%12])+str(p//12-1)).grid(row=row,column=0)
            for i in range(16):
                k=(p,page[0]*16+i,1)
                tk.Button(grid,text='●' if k in notes else '·',width=1,bg='#087b51' if k in notes else '#333344',fg='white',command=lambda k=k:toggle(k)).grid(row=row,column=i+1,sticky='ew')
        for i in range(1,17):grid.columnconfigure(i,weight=1)
    def toggle(k):history.append(set(notes));future.clear();notes.symmetric_difference_update({k});redraw()
    def undo(src,dst):
        if src:dst.append(set(notes));notes.clear();notes.update(src.pop());redraw()
    def select(i):page[0]=i;redraw()
    bar=tk.Frame(w);bar.pack(fill='x')
    for i in range(8):tk.Button(bar,text=str(i+1),command=lambda i=i:select(i)).pack(side='left',expand=True,fill='x')
    def data():
        vals=list(map(float,[attack.get(),decay.get(),sustain.get(),release.get()]))
        if not all(0<=v<=2 for v in vals) or vals[2]>1:raise ValueError('Invalid ADSR')
        return piano(sorted(notes),float(bpm.get()),8,*vals,shape.get())
    def play():
        try:audition(app,data());s.set('Preview playing')
        except Exception as e:s.set(str(e))
    def export():
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:
            try:write_wav(p,data());s.set('Saved '+p)
            except Exception as e:s.set(str(e))
    button(w,'Undo',lambda:undo(history,future));button(w,'Redo',lambda:undo(future,history));button(w,'Preview',play);button(w,'Stop preview',app.engine.channels[30].stop);button(w,'Export WAV',export);redraw()

def sample_editor(app):
    w=open_panel(app,'Sample editor');s=statusline(w);state=[None];history=[];future=[];clipboard=[None];start=entry(w,'Selection start seconds',0);end=entry(w,'Selection end seconds',1)
    def load():
        p=filedialog.askopenfilename()
        if p:
            def done(x):state[0]=x;history.clear();future.clear();end.set(str(len(x)/SR));s.set(f'Loaded {len(x)/SR:.2f} seconds')
            worker(w,s,lambda:decode_pcm(p).astype(np.float32)/32768,done)
    def modify(op):
        try:
            x=state[0];a,b=float(start.get()),float(end.get())
            if x is None:raise ValueError('Load a sample first')
            i,j=int(a*SR),int(b*SR)
            if op=='Copy':
                if not 0<=i<j<=len(x):raise ValueError('Invalid selection')
                clipboard[0]=x[i:j].copy();s.set('Copied');return
            if op=='Paste':
                if clipboard[0] is None or not 0<=i<=len(x):raise ValueError('No clipboard or invalid position')
                y=np.concatenate((x[:i],clipboard[0],x[i:]))
            else:y=edit_sample(x,a,b,op)
            history.append(x);del history[:-3];future.clear();state[0]=y;s.set(f'{op}: {len(y)/SR:.2f} seconds')
        except Exception as e:s.set(str(e))
    def undo(src,dst):
        if src:dst.append(state[0]);state[0]=src.pop();s.set('History restored')
    def save():
        if state[0] is None:return
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:write_wav(p,state[0]);s.set('Saved '+p)
    def play():
        try:audition(app,state[0])
        except Exception as e:s.set(str(e))
    button(w,'Load audio',load)
    for op in ('Trim','Delete','Copy','Paste','Reverse','Fade in','Fade out','Normalize'):button(w,op,lambda op=op:modify(op))
    button(w,'Undo',lambda:undo(history,future));button(w,'Redo',lambda:undo(future,history));button(w,'Preview',play);button(w,'Stop preview',app.engine.channels[30].stop);button(w,'Save WAV',save)

def fx_studio(app):
    w=open_panel(app,'Offline professional FX');s=statusline(w,'Processes audio files; does not change the live audio engine.');src=[None];fx=tk.StringVar(value=EFFECTS[0]);tk.OptionMenu(w,fx,*EFFECTS[:-3]).pack(fill='x');amount=entry(w,'Wet mix 0–1',.5);bpm=entry(w,'BPM',128);freq=entry(w,'Frequency Hz',1000);chain=[];lst=tk.Listbox(w,height=4);lst.pack(fill='x')
    def add():
        try:chain.append((fx.get(),float(amount.get()),float(bpm.get()),float(freq.get())));lst.insert('end',str(chain[-1]))
        except Exception as e:s.set(str(e))
    def choose():src[0]=filedialog.askopenfilename();s.set(src[0] or 'No file selected')
    def run():
        if not src[0] or not chain:s.set('Select audio and add effects');return
        p=filedialog.asksaveasfilename(defaultextension='.wav');source=src[0];steps=chain.copy()
        if not p:return
        if os.path.abspath(p)==os.path.abspath(source):s.set('Choose a different output file');return
        def task():
            x=decode_pcm(source).astype(np.float32)/32768
            for name,a,b,f in steps:x=process(x,name,a,b,f)
            write_wav(p,x)
        worker(w,s,task)
    button(w,'Load audio',choose);button(w,'Add effect to chain',add);button(w,'Clear chain',lambda:(chain.clear(),lst.delete(0,'end')));button(w,'Render WAV',run)
    tk.Label(w,text='Vocoder, Auto Tune and Pitch Correction require additional engines and are not implemented.',wraplength=650).pack(fill='x')

def visualizer(app):
    w=open_panel(app,'Live master visualizer');canvas=tk.Canvas(w,height=280,bg='#080b12');canvas.pack(fill='both',expand=True);s=statusline(w);bands=tk.StringVar(value='64');tk.OptionMenu(w,bands,'64','128').pack(fill='x')
    def tick():
        if not canvas.winfo_exists():return
        x=getattr(app.engine,'meter_block',None);canvas.delete('all')
        if x is not None and len(x)>1:
            mono=x.mean(axis=1);spec=np.abs(np.fft.rfft(mono*np.hanning(len(mono))))/len(mono)*2; n=int(bands.get());edges=np.geomspace(1,len(spec),n+1).astype(int);W=max(10,canvas.winfo_width());H=max(10,canvas.winfo_height());
            for i in range(n):
                m=float(np.max(spec[edges[i]:max(edges[i]+1,edges[i+1])])) if edges[i]<len(spec) else 0;v=np.clip((20*np.log10(max(1e-6,m))+70)/70,0,1);canvas.create_rectangle(i*W/n,H*.7*(1-v),(i+1)*W/n-1,H*.7,fill='#00d4ff',outline='')
            pts=[v for i,y in enumerate(mono[::max(1,len(mono)//180)]) for v in (i*W/max(1,len(mono[::max(1,len(mono)//180)])-1),H*.85-y*H*.13)];
            if len(pts)>=4:canvas.create_line(*pts,fill='#ff4d94')
            peak=20*np.log10(max(1e-8,np.max(abs(x))));rms=20*np.log10(max(1e-8,np.sqrt(np.mean(x*x))));corr=np.corrcoef(x.T)[0,1] if np.std(x[:,0]) and np.std(x[:,1]) else 0;s.set(f'Peak {peak:.1f} dBFS | RMS {rms:.1f} dBFS | stereo correlation {corr:.2f}')
        else:s.set('Enable audio and play music')
        canvas.after(100,tick)
    tick()

def library_tools(app):
    w=open_panel(app,'Library tools');s=statusline(w);box=tk.Listbox(w,height=8);box.pack(fill='both',expand=True)
    def refresh():box.delete(0,'end');[box.insert('end',p) for p in app.all_playlist_paths]
    def import_list():
        p=filedialog.askopenfilename(filetypes=[('Playlists','*.m3u *.m3u8 *.pls')]);
        if not p:return
        paths=[]
        for line in Path(p).read_text(encoding='utf-8-sig',errors='replace').splitlines():
            line=line.strip()
            if p.lower().endswith('.pls'):
                if not line.lower().startswith('file') or '=' not in line:continue
                line=line.split('=',1)[1]
            if not line or line.startswith('#') or '://' in line:continue
            v=os.path.abspath(os.path.join(os.path.dirname(p),line));paths.append(v)
        for v in paths:
            if v not in app.all_playlist_paths:app.all_playlist_paths.append(v)
        app._refresh_playlist_view();refresh();s.set(f'{len(paths)} entries imported')
    def missing():
        m=[p for p in app.all_playlist_paths if not os.path.isfile(p)];box.delete(0,'end');[box.insert('end',p) for p in m];s.set(f'{len(m)} missing files')
    def preview():
        if box.curselection():
            p=box.get(box.curselection()[0]);worker(w,s,lambda:decode_pcm(p)[:SR*20].astype(np.float32)/32768,lambda x:audition(app,x))
    button(w,'Import M3U / M3U8 / PLS',import_list);button(w,'Find missing files',missing);button(w,'Show all tracks',refresh);button(w,'Preview selected (20 seconds)',preview);button(w,'Stop preview',app.engine.channels[30].stop);refresh()

def system_tools(app):
    w=open_panel(app,'Audio and system diagnostics');s=statusline(w);info=tk.Text(w,height=12,wrap='word');info.pack(fill='both',expand=True)
    def refresh():
        e=app.engine;data={'Backend':e.backend_name,'Audio active':getattr(e.stream,'active',False),'Output rate':e.output_rate,'Dropped recording blocks':e.dropped,'Audio error':e.callback_error,'Free storage MB':shutil.disk_usage(Path(__file__).parent).free//1048576,'Python':__import__('sys').version,'NumPy':np.__version__}
        try:data['RAM (system)']=Path('/proc/meminfo').read_text().splitlines()[0]
        except OSError:pass
        info.delete('1.0','end');info.insert('end','\n'.join(f'{k}: {v}' for k,v in data.items()))
    def tone():
        try:t=np.arange(SR)/SR;audition(app,np.repeat((.15*np.sin(2*np.pi*440*t)*np.minimum(1,t*20)*np.minimum(1,(1-t)*20))[:,None],2,axis=1));s.set('One-second test tone')
        except Exception as e:s.set(str(e))
    button(w,'Refresh diagnostics',refresh);button(w,'Test audio',tone);button(w,'Start audio',app.performance_skin.start_audio);refresh()

def ai_tools(app):
    w=open_panel(app,'AI center');from luxury_panel import models
    button(w,'Local model inventory',lambda:models(app));button(w,'Offline / online AI chat and set planning',app.performance_skin.open_ai);button(w,'Demucs / MusicGen tools',app.ai_studio)
    tk.Label(w,text='Neural models require compatible installed runtimes. Model downloads, voice control and additional cloud providers are not included.',wraplength=650).pack(fill='x')
