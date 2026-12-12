"""Additional panels, using the existing single-window DJ skin."""
import os, json, time, threading, hashlib, shutil, platform, sys, importlib.util
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
from skin_panel import open_panel
from common import UI_QUEUE, load_cue_database
from luxury_studio import beat, render, write_wav, master
from audio import decode_pcm


def open_luxury(app):
    w=open_panel(app,'Settings and studio tools')
    from extensions_panel import open_extensions
    from pro_panel import open_professional
    from ultimate_panel import open_ultimate
    def manage():
        w.close_panel()
        open_extensions(app)
    tk.Button(w,text='Extensions',command=manage).pack(fill='x',padx=12,pady=4)
    for name, launch in [("Ultimate Studio", open_ultimate), ("Professional Studio", open_professional),
                         ("Production Studio", open_luxury_studio)]:
        tk.Button(w,text=name,command=lambda fn=launch:fn(app)).pack(fill='x',padx=12,pady=4)


def open_luxury_studio(app):
    w=open_panel(app,'Production Studio')
    for name,fn in [('Production studio / 128 tracks',lambda:studio(app)),('256-step beat studio',lambda:beats(app)),('Music library / search / ratings',lambda:library(app)),('Diagnostics / backup / fullscreen',lambda:diagnostics(app)),('Custom skin designer',lambda:designer(app)),('Local AI model manager',lambda:models(app)),('AI assistant / set planning',lambda:app.performance_skin.open_ai()),('AI stems / remix',app.ai_studio)]:
        tk.Button(w,text=name,command=fn).pack(fill='x',padx=12,pady=4)


def worker(body, status, task, done=lambda r:None):
    if getattr(body,'busy',False): return
    body.busy=True; status.set('Working...')
    def finish(result,error):
        if not body.winfo_exists(): return
        body.busy=False;status.set('Error: '+error if error else 'Completed')
        if not error: done(result)
    def run():
        try: UI_QUEUE.put((finish,(task(),None)))
        except Exception as e: UI_QUEUE.put((finish,(None,str(e))))
    threading.Thread(target=run,daemon=True).start()


def studio(app):
    w=open_panel(app,'128-track arrangement / mashup / mastering')
    tracks=[]; status=tk.StringVar(value='Add audio tracks, set start times and gains, then export WAV.')
    box=tk.Listbox(w,height=7);box.pack(fill='x'); start=tk.StringVar(value='0');gain=tk.StringVar(value='0.8');duration=tk.StringVar(value='60')
    for label,var in [('Start (seconds)',start),('Gain (0–2)',gain),('Export duration (1–600 seconds)',duration)]:
        tk.Label(w,text=label).pack();tk.Entry(w,textvariable=var).pack(fill='x')
    def refresh():
        box.delete(0,'end')
        for t in tracks:box.insert('end',f"{os.path.basename(t['path'])} | {t['start']}s | gain {t['gain']} | {'MUTED' if t.get('mute') else 'ON'}")
    def add():
        for p in filedialog.askopenfilenames():
            if len(tracks)<128:tracks.append(dict(path=p,start=0,gain=.8,mute=False))
        refresh()
    def edit():
        if not box.curselection():return
        try:
            s,g=float(start.get()),float(gain.get()); assert 0<=s<=600 and 0<=g<=2
            tracks[box.curselection()[0]].update(start=s,gain=g);refresh()
        except Exception:status.set('Invalid start or gain')
    def mutate(mute):
        if box.curselection():
            i=box.curselection()[0]
            if mute:tracks[i]['mute']=not tracks[i].get('mute')
            else:tracks.pop(i)
            refresh()
    def save():
        p=filedialog.asksaveasfilename(defaultextension='.json')
        if p:Path(p).write_text(json.dumps(dict(tracks=tracks,duration=duration.get()),indent=2),encoding='utf-8')
    def load():
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')])
        if p:
            try:
                obj=json.loads(Path(p).read_text()); new=obj['tracks'];assert len(new)<=128
                for t in new: assert isinstance(t['path'],str) and 0<=float(t['start'])<=600 and 0<=float(t['gain'])<=2
                tracks[:]=new;duration.set(obj['duration']);refresh()
            except Exception as e:status.set(str(e))
    def export():
        if not tracks:status.set('Add tracks first');return
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:
            snapshot=[dict(t) for t in tracks]; seconds=duration.get()
            worker(w,status,lambda:write_wav(p,render(snapshot,seconds)),lambda _:status.set('WAV saved: '+p))
    def master_file():
        src=filedialog.askopenfilename(); dst=filedialog.asksaveasfilename(defaultextension='.wav') if src else ''
        if dst and os.path.abspath(dst)!=os.path.abspath(src):worker(w,status,lambda:write_wav(dst,master(decode_pcm(src).astype('float32')/32768,1.3)))
    for name,fn in [('Add tracks',add),('Apply start / gain',edit),('Mute selected',lambda:mutate(True)),('Remove selected',lambda:mutate(False)),('Save project',save),('Open project',load),('Render arrangement WAV',export),('Normalize / soft-limit audio file',master_file)]:tk.Button(w,text=name,command=fn).pack(fill='x')
    tk.Label(w,textvariable=status,wraplength=600).pack(fill='x')


def beats(app):
    w=open_panel(app,'256-step beat generator'); pattern=[[int(i%4==0) for i in range(256)],[int(i%8==4) for i in range(256)],[int(i%4==2) for i in range(256)],[0]*256]; page=[0]; bpm=tk.StringVar(value='128');status=tk.StringVar(value='Edit sixteen pages of 16 steps. Export or audition sixteen bars.')
    tk.Entry(w,textvariable=bpm).pack(fill='x'); grid=tk.Frame(w);grid.pack(fill='x')
    def redraw():
        for c in grid.winfo_children():c.destroy()
        for r,name in enumerate(('KICK','SNARE','HAT','CLAP')):
            row=tk.Frame(grid);row.pack(fill='x');tk.Label(row,text=name,width=6).pack(side='left')
            for i in range(16):
                j=page[0]*16+i
                def toggle(r=r,j=j):pattern[r][j]^=1;redraw()
                tk.Button(row,text=str(j+1),bg='#008060' if pattern[r][j] else '#333344',fg='white',command=toggle).pack(side='left',expand=True,fill='x')
    def select(i):page[0]=i;redraw()
    bar=tk.Frame(w);bar.pack(fill='x')
    for i in range(16):tk.Button(bar,text=f'Page {i+1}',command=lambda i=i:select(i)).pack(side='left',expand=True,fill='x')
    def generate():return beat(float(bpm.get()),pattern,bars=16)
    def audition():
        try:
            import numpy as np
            c=app.engine.channels[30];c.set_volume(app.master_volume);c.play((generate()*32767).astype(np.int16));status.set('Playing sixteen bars; enable AUDIO first.')
        except Exception as e:status.set(str(e))
    def export():
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:
            try:write_wav(p,generate());status.set('Saved: '+p)
            except Exception as e:status.set(str(e))
    tk.Button(w,text='AUDITION',command=audition).pack(fill='x');tk.Button(w,text='STOP',command=lambda:app.engine.channels[30].stop()).pack(fill='x');tk.Button(w,text='EXPORT WAV',command=export).pack(fill='x');tk.Label(w,textvariable=status).pack(fill='x');redraw()


def library(app):
    w=open_panel(app,'Smart library'); dbpath=Path(__file__).with_name('library_ratings.json')
    try: ratings=json.loads(dbpath.read_text())
    except Exception:ratings={}
    q=tk.StringVar(); fav=tk.BooleanVar();status=tk.StringVar();box=tk.Listbox(w,height=9);visible=[]
    tk.Entry(w,textvariable=q).pack(fill='x');tk.Checkbutton(w,text='Favorites only',variable=fav,command=lambda:refresh()).pack();box.pack(fill='both',expand=True)
    def refresh(*_):
        visible.clear();box.delete(0,'end'); db=load_cue_database()
        for p in app.all_playlist_paths:
            info=db.get(os.path.abspath(p),{});rating=ratings.get(p,0);line=f"{os.path.basename(p)} | {info.get('bpm','--')} BPM | {info.get('key','--')} | {rating}/5"
            if q.get().lower() in line.lower() and (not fav.get() or rating>=4):visible.append(p);box.insert('end',line)
    def selected():return visible[box.curselection()[0]] if box.curselection() else None
    def rate(n):
        p=selected()
        if p:ratings[p]=n;dbpath.write_text(json.dumps(ratings));refresh()
    def duplicates():
        paths=list(app.all_playlist_paths)
        def task():
            groups={}
            for p in paths:
                if not os.path.isfile(p):continue
                h=hashlib.sha256()
                with open(p,'rb') as f:
                    for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
                groups.setdefault(h.hexdigest(),[]).append(p)
            return [g for g in groups.values() if len(g)>1]
        def done(groups):
            box.delete(0,'end');visible.clear()
            for group in groups:
                for p in group:visible.append(p);box.insert('end',p)
            status.set(f'{len(groups)} exact duplicate groups; nothing deleted')
        worker(w,status,task,done)
    bar=tk.Frame(w);bar.pack(fill='x')
    for n in range(6):tk.Button(bar,text=str(n)+' stars',command=lambda n=n:rate(n)).pack(side='left',expand=True)
    def load(side):
        p=selected()
        if p:(app.get_visible_left_deck() if side=='L' else app.get_visible_right_deck()).load_from_path(p);status.set('Loading '+p)
    for name,fn in [('Load left',lambda:load('L')),('Load right',lambda:load('R')),('Exact duplicate finder',duplicates),('Refresh',refresh),('Import folder',lambda:(app.import_folder(),refresh()))]:tk.Button(w,text=name,command=fn).pack(fill='x')
    tk.Label(w,textvariable=status,wraplength=600).pack(fill='x');q.trace_add('write',refresh);refresh()


def diagnostics(app):
    w=open_panel(app,'Diagnostics and settings'); out=tk.Text(w,height=10);out.pack(fill='both',expand=True)
    def scan():
        e=app.engine; data=[platform.platform(),sys.version,'Free storage: %.2f GB'%(shutil.disk_usage(Path(__file__).parent).free/1e9),'Audio: '+str(getattr(e,'backend_name','unknown')),'Stream active: '+str(getattr(e.stream,'active',False)),'Callback error: '+str(e.callback_error),'Dropped recorder blocks: '+str(e.dropped)]
        for n in ('numpy','sounddevice','soundfile','torch','torchaudio','demucs','audiocraft','mutagen'):data.append(n+': '+str(importlib.util.find_spec(n) is not None))
        out.delete('1.0','end');out.insert('end','\n'.join(data))
    def backup():
        p=filedialog.asksaveasfilename(defaultextension='.json')
        if p:Path(p).write_text(json.dumps(dict(playlist=app.all_playlist_paths,skin=app.performance_skin.name,cues=load_cue_database(),drums=app.drum_patterns),indent=2));out.insert('end','\nBackup saved: '+p)
    def fullscreen():
        try:app.root.attributes('-fullscreen',not bool(app.root.attributes('-fullscreen')))
        except tk.TclError as e:out.insert('end','\n'+str(e))
    for name,fn in [('Refresh diagnostics',scan),('Export settings backup',backup),('Toggle fullscreen',fullscreen),('Start audio',app.performance_skin.start_audio)]:tk.Button(w,text=name,command=fn).pack(fill='x')
    scan()


def models(app):
    w=open_panel(app,'Local model inventory');out=tk.Listbox(w,height=10);out.pack(fill='both',expand=True)
    def scan():
        p=filedialog.askdirectory()
        if p:
            out.delete(0,'end')
            for root,dirs,files in os.walk(p):
                for name in files:
                    if name.lower().endswith(('.gguf','.onnx','.safetensors','.pt')):out.insert('end',os.path.join(root,name))
    tk.Label(w,text='Inventory only. Models require a compatible local runtime. GGUF chat uses a local API server.',wraplength=600).pack(fill='x');tk.Button(w,text='Scan model folder',command=scan).pack(fill='x');tk.Button(w,text='Open AI chat',command=app.performance_skin.open_ai).pack(fill='x')


def designer(app):
    from skins import SKINS
    from tkinter import colorchooser
    w=open_panel(app,'Custom skin designer'); skin=app.performance_skin; colors=list(skin.palette); fields=[]
    for i,label in enumerate(('Background','Panel','Button','Left accent','Right accent','Text','Play','Border')):
        row=tk.Frame(w);row.pack(fill='x');tk.Label(row,text=label,width=15).pack(side='left');var=tk.StringVar(value=colors[i]);fields.append(var);tk.Entry(row,textvariable=var).pack(side='left',expand=True,fill='x')
        def pick(i=i):
            c=colorchooser.askcolor(color=fields[i].get(),parent=app.root)[1]
            if c:fields[i].set(c)
        tk.Button(row,text='Pick',command=pick).pack(side='right')
    status=tk.StringVar()
    def apply():
        try:
            palette=tuple(v.get().strip() for v in fields)
            if not all(len(c)==7 and c.startswith('#') and all(x in '0123456789abcdefABCDEF' for x in c[1:]) for c in palette):raise ValueError('Use #RRGGBB colors')
            Path(__file__).with_name('custom_skin.json').write_text(json.dumps(palette));SKINS['Custom Studio']=palette;skin.show('Custom Studio');w.close_panel()
        except Exception as e:status.set(str(e))
    tk.Button(w,text='SAVE AND APPLY',command=apply).pack(fill='x');tk.Label(w,textvariable=status).pack(fill='x')
