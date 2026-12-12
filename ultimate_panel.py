"""Ultimate Studio controls, using the existing single-window panel system."""
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
import json, shutil, importlib.util, sys, os, zipfile, time
import numpy as np
from skin_panel import open_panel
from pro_panel import entry, button, statusline, audition
from luxury_panel import worker
from ultimate_studio import EFFECTS, effect, metrics, generate
from audio import decode_pcm
from luxury_studio import write_wav


def open_ultimate(app):
    w=open_panel(app,'Ultimate Studio v15')
    from pro_panel import deck_tools, piano_roll, sample_editor, visualizer
    from luxury_panel import studio, beats
    for label, fn in [('64 hot cues / performance',deck_tools),('128-track arrangement',studio),('256-step drums',beats),('Piano roll',piano_roll),('Sample editor',sample_editor),('Restoration / mastering FX',restoration),('Melody / bassline generator',generator),('Live visualizer',visualizer),('Diagnostics / dependency check / backup',diagnostics),('AI assistant',lambda a:a.performance_skin.open_ai()),('AI stems / remix',lambda a:a.ai_studio())]:
        button(w,label,lambda fn=fn:fn(app))


def restoration(app):
    w=open_panel(app,'Offline restoration / mastering');s=statusline(w);src=[None];result=[None];chain=[]
    name=tk.StringVar(value=EFFECTS[0]);tk.OptionMenu(w,name,*EFFECTS).pack(fill='x');amount=entry(w,'Wet mix (0–1)',.5)
    box=tk.Listbox(w,height=4);box.pack(fill='x')
    def choose():
        p=filedialog.askopenfilename()
        if p:src[0]=p;result[0]=None;s.set(p)
    def add():
        try:
            a=float(amount.get());assert 0<=a<=1
            chain.append((name.get(),a));box.insert('end',f'{name.get()} {a:.2f}');result[0]=None
        except Exception:s.set('Amount must be 0–1')
    def clear():chain.clear();box.delete(0,'end');result[0]=None
    def process():
        if not src[0]:s.set('Choose a file');return
        p=src[0];steps=chain.copy()
        def task():
            x=decode_pcm(p).astype(np.float32)/32768
            if len(x)>44100*120:raise ValueError('Use a clip of at most 120 seconds for this tool')
            before=metrics(x)
            for k,a in steps:x=effect(x,k,a)
            return x,before,metrics(x)
        def done(r):result[0]=r[0];s.set('Before: '+str(r[1])+'\nAfter: '+str(r[2]))
        worker(w,s,task,done)
    def preview(original=False):
        try:
            if original and src[0]:worker(w,s,lambda:decode_pcm(src[0])[:44100*20].astype(np.float32)/32768,lambda x:audition(app,x))
            elif result[0] is not None:audition(app,result[0][:44100*20])
            else:s.set('Process audio first')
        except Exception as e:s.set(str(e))
    def save():
        if result[0] is None:s.set('Process audio first');return
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:worker(w,s,lambda:write_wav(p,result[0]))
    for label,fn in [('Choose audio',choose),('Add effect',add),('Clear chain',clear),('Process / analyze',process),('Preview original',lambda:preview(True)),('Preview processed',preview),('Stop preview',lambda:app.engine.channels[30].stop()),('Export WAV',save)]:button(w,label,fn)


def generator(app):
    w=open_panel(app,'Algorithmic melody / bassline generator');s=statusline(w);bpm=entry(w,'BPM',128);bars=entry(w,'Bars',4);root=entry(w,'Root MIDI note',48);seed=entry(w,'Seed',1);bass=tk.BooleanVar();tk.Checkbutton(w,text='Bassline',variable=bass).pack();result=[None]
    def build():
        args=(bpm.get(),bars.get(),root.get(),seed.get(),bass.get())
        worker(w,s,lambda:generate(*args),lambda x:(result.__setitem__(0,x),s.set('Generated %.1f seconds'%(len(x)/44100))))
    def play():
        try:
            if result[0] is None:raise ValueError('Generate first')
            audition(app,result[0])
        except Exception as e:s.set(str(e))
    def save():
        if result[0] is None:s.set('Generate first');return
        p=filedialog.asksaveasfilename(defaultextension='.wav')
        if p:worker(w,s,lambda:write_wav(p,result[0]))
    for label,fn in [('Generate',build),('Play',play),('Stop',lambda:app.engine.channels[30].stop()),('Save WAV',save)]:button(w,label,fn)


def diagnostics(app):
    w=open_panel(app,'System / dependencies / backup');s=statusline(w);base=Path(__file__).resolve().parent
    def scan():
        lines=[sys.version,'Free storage: %.2f GB'%(shutil.disk_usage(base).free/1e9),'Audio backend: '+str(getattr(app.engine,'backend_name','Not started'))]
        for p in ('numpy','tkinter','sounddevice','soundfile','torch','torchaudio','demucs','audiocraft','mido'):
            try:found=importlib.util.find_spec(p) is not None
            except Exception:found=False
            lines.append(p+(': found (not runtime-tested)' if found else ': missing'))
        lines.append('FFmpeg: '+str(shutil.which('ffmpeg') or 'not found'));s.set('\n'.join(lines))
    def backup():
        p=filedialog.asksaveasfilename(defaultextension='.zip')
        if not p:return
        def task():
            with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
                for name in ('skin_settings.json','custom_skin.json','pydj_cues.json','library_ratings.json','PyDJ_Setlist.txt'):
                    f=base/name
                    if f.is_file():z.write(f,name)
            return p
        worker(w,s,task,lambda p:s.set('Settings backup: '+p))
    def logs():
        p=base/'PyDJ_startup.log';s.set(p.read_text(errors='replace')[-6000:] if p.exists() else 'No startup log')
    def test():
        def task():
            t=np.arange(4096)/44100;x=np.repeat((.2*np.sin(t*440*2*np.pi))[:,None],2,axis=1).astype(np.float32)
            for name in EFFECTS:
                y=effect(x,name);assert y.shape==x.shape and np.isfinite(y).all(),name
            return len(EFFECTS)
        worker(w,s,task,lambda n:s.set(f'{n} offline effect checks passed. Hardware not tested.'))
    for label,fn in [('Scan dependencies',scan),('Save settings backup',backup),('View startup log',logs),('Run numerical self-test',test)]:button(w,label,fn)
    scan()
