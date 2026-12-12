"""Selectable, live performance skins. Shares the existing DJ mixer and audio engine."""
import tkinter as tk
import math
import os
import json
import time
import sys
from skin_panel import open_panel
from common import load_cue_database, save_cue_database, format_time

SKINS = {
    'Dark Studio': ('#0b0d13','#181c25','#303744','#00d4ff','#ff4d94','#e4e6ed','#087b51','#525869'),
    'Cyberpunk Neon': ('#09071b','#17112b','#302050','#00edff','#ff25bd','#f2eaff','#087e58','#a52cff'),
    'Premium White': ('#e8edf5','#d1d9e5','#aebccd','#0069b8','#713fc6','#172337','#0076bd','#8394aa'),
    'Inferno Red': ('#130909','#291616','#492329','#ff442f','#ffad25','#fff0e8','#a82e13','#8f4435'),
    'Titanium Metal': ('#343d47','#202933','#485563','#13bfff','#ff48a6','#eef4fa','#005b92','#8f9daa'),
}

SKINS.update({
    'Black Diamond': ('#101014','#20232b','#343943','#dce7f5','#6598ba','#f3f5fa','#36586a','#687180'),
    'Royal Gold': ('#19140c','#30251a','#4c3922','#e9bd50','#d99b42','#fff2cc','#815b19','#96712e'),
    'Emerald Elite': ('#081b16','#12342a','#235044','#00efa2','#65f8da','#eafff8','#087b51','#3a8570'),
    'Purple Galaxy': ('#180d2c','#291941','#442564','#ac55ff','#ed82ff','#f4eaff','#713fc6','#8658ba'),
    'Ice Platinum': ('#cddce9','#e5eff8','#b9ccdf','#185e9b','#713fc6','#172337','#0076bd','#8394aa'),
    'Toxic Green': ('#101810','#23301b','#384b26','#a8ff00','#55da46','#eeffda','#427600','#729441'),
    'Retro Analog': ('#35251c','#493327','#624734','#e7aa65','#eb8962','#fff0d9','#85532b','#ab5732'),
    'Holographic RGB': ('#12162d','#24284a','#383e60','#00eeff','#ff42c5','#f4f4ff','#225b95','#6874ac'),
})

try:
    with open(os.path.join(os.path.dirname(__file__), 'custom_skin.json'), encoding='utf-8') as f:
        custom = json.load(f)
    if len(custom)==8 and all(isinstance(c,str) and len(c)==7 and c.startswith('#') and all(x in '0123456789abcdefABCDEF' for x in c[1:]) for c in custom):
        SKINS['Custom Studio']=tuple(custom)
except (OSError,ValueError,TypeError): pass

class PerformanceSkin:
    def __init__(self, app, start_audio, status):
        self.app, self.root = app, app.root
        self.start_audio, self.status = start_audio, status
        self.name = 'Cyberpunk Neon'
        self.canvas = None
        self.timer = None
        self.hits = []
        self.drag = None
        self.store = False
        self.scroll = 0
        self.selected = None
        self.tab = 'LIBRARY'
        self.choice_open = False
        self.notice = ""
        self.notice_until = 0
        self.settings_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'skin_settings.json')
        try:
            with open(self.settings_path, encoding='utf-8') as f:
                name = json.load(f).get('skin')
            if name in SKINS: self.name = name
        except (OSError, ValueError, AttributeError): pass
        self.show(self.name)

    def choose(self):
        self.choice_open = not self.choice_open

    def show(self, name):
        self.name = name
        self.choice_open = False
        if self.canvas is None:
            self.canvas = tk.Canvas(self.root, highlightthickness=0, bd=0)
            self.canvas.pack(fill='both', expand=True)
            self.canvas.bind('<Button-1>', self.press)
            self.canvas.bind('<B1-Motion>', self.move)
            self.canvas.bind('<ButtonRelease-1>', self.release)
            self.canvas.bind('<MouseWheel>', lambda e: self.page(-1 if e.delta > 0 else 1))
            self.canvas.bind('<Button-4>', lambda e: self.page(-1))
            self.canvas.bind('<Button-5>', lambda e: self.page(1))
        self.palette = SKINS[name]
        try:
            with open(self.settings_path, 'w', encoding='utf-8') as f: json.dump({'skin': name}, f)
        except OSError: pass
        if self.timer is None: self.tick()
        else: self.draw()

    def tick(self):
        self.timer = None
        if self.canvas is None: return
        try: self.draw()
        finally:
            if self.canvas is not None: self.timer = self.root.after(100, self.tick)

    def xy(self, x, y): return x*self.sx, y*self.sy
    def rect(self,x,y,w,h,fill,outline='',width=1):
        return self.canvas.create_rectangle(*self.xy(x,y),*self.xy(x+w,y+h),fill=fill,outline=outline,width=width)
    def oval(self,x,y,w,h,fill,outline='',width=1):
        return self.canvas.create_oval(*self.xy(x,y),*self.xy(x+w,y+h),fill=fill,outline=outline,width=width)
    def line(self,x,y,x2,y2,color,width=1):
        self.canvas.create_line(*self.xy(x,y),*self.xy(x2,y2),fill=color,width=width)
    def text(self,x,y,text,size=13,color=None,anchor='center',bold=False):
        self.canvas.create_text(*self.xy(x,y),text=str(text),fill=color or self.fg,anchor=anchor,
                                font=('Arial',-max(8,int(size*min(self.sx,self.sy))), 'bold' if bold else 'normal'))
    def hit(self,x,y,w,h,fn,drag=None): self.hits.append((x,y,x+w,y+h,fn,drag))
    def button(self,x,y,w,h,label,fn,color=None,ink=None):
        self.rect(x,y,w,h,color or self.button_bg,self.edge)
        self.text(x+w/2,y+h/2,label,13,ink,bold=True)
        self.hit(x,y,w,h,fn)

    def notify(self, text):
        self.notice = str(text)
        self.notice_until = time.monotonic() + 6

    def press(self,e):
        self.drag = None
        if abs(self.sx*1000-self.canvas.winfo_width())>1 or abs(self.sy*610-self.canvas.winfo_height())>1:
            self.draw()
        x,y=e.x/self.sx,e.y/self.sy
        for x1,y1,x2,y2,fn,drag in reversed(self.hits):
            if x1<=x<=x2 and y1<=y<=y2:
                self.drag=drag
                try:
                    fn(x,y) if drag else fn()
                except Exception as exc:
                    self.notify("Error: " + str(exc))
                    self.root.report_callback_exception(*sys.exc_info())
                self.draw()
                return
    def move(self,e):
        if self.drag:
            try: self.drag(e.x/self.sx,e.y/self.sy)
            except Exception as exc:
                self.drag=None; self.notify("Error: "+str(exc)); self.root.report_callback_exception(*sys.exc_info())
    def release(self,e): self.drag=None
    def page(self,delta):
        self.scroll=max(0,min(max(0,len(self.app.all_playlist_paths)-3),self.scroll+delta))
    def set_scale(self,scale,value): scale.set(value)
    def slider(self,x,y,w,h,scale,vertical=False):
        lo=float(scale.cget('from')); hi=float(scale.cget('to'))
        value=float(scale.get()); p=max(0,min(1,(value-lo)/(hi-lo)))
        self.rect(x,y,w,h,self.bg,self.edge)
        if vertical:
            self.rect(x+w*.16,y+p*(h-12),w*.68,12,self.fg,self.edge)
        else:
            self.rect(x+p*(w-14),y+2,14,h-4,self.fg,self.edge)
        def change(px,py):
            r=(py-y)/h if vertical else (px-x)/w
            scale.set(lo+(hi-lo)*max(0,min(1,r)))
        self.hit(x-4,y-4,w+8,h+8,change,change)
    def knob(self,x,y,scale,label,accent):
        r=17; lo=float(scale.cget('from')); hi=float(scale.cget('to'))
        p=(float(scale.get())-lo)/(hi-lo); angle=math.radians(135+270*p)
        self.oval(x-r,y-r,2*r,2*r,self.bg,self.edge,2)
        self.oval(x-r+4,y-r+4,2*r-8,2*r-8,self.button_bg,accent)
        self.line(x,y,x+12*math.cos(angle),y+12*math.sin(angle),accent,3)
        self.text(x,y+24,f"{label} {float(scale.get()):.1f}",10)
        def change(px,py):
            a=(math.degrees(math.atan2(py-y,px-x))-135)%360
            v=min(270,a)/270 if a<=315 else 0
            scale.set(lo+(hi-lo)*v)
        self.hit(x-r,y-r,2*r,2*r,change,change)
    def cue(self,d,i):
        if d.processed_samples is None:
            self.notify(d.title+": Load music first"); return
        if self.store:
            d.cue_ratios[i]=d._current_progress_ratio()
            if d.current_filepath:
                db=load_cue_database(); k=os.path.abspath(d.current_filepath)
                db[k]=dict(cues=d.cue_ratios,bpm=d.base_bpm,key=d.camelot_key,energy=d.energy_level);save_cue_database(db)
            d.redraw_waveform(); self.notify(f"{d.title}: cue {i+1} saved")
        elif d.cue_ratios[i] is not None:
            d.loop_active=False; d.seek_to_ratio(d.cue_ratios[i]); d.redraw_waveform()
            if not d.is_playing or d.is_paused: d.play_pause()
            self.notify(f"{d.title}: cue {i+1}")
        else: self.notify("Empty cue; enable STORE CUE to save a cue")
    def play_deck(self,d):
        if d.active_sound is None:
            self.notify(d.title+": Load music first"); return
        d.play_pause()
        if d.is_playing and not d.is_paused and not getattr(self.app.engine.stream,"active",False):
            self.notify("Audio is not active: tap AUDIO")
        else: self.notify(d.title+(": paused" if d.is_paused else ": playing"))
    def sync_deck(self,d):
        if d.raw_samples is None or not any(x is not d and x.raw_samples is not None for x in self.app.all_decks()):
            self.notify("SYNC: load music on two decks"); return
        self.app.sync_decks(d); self.notify(f"{d.title}: {d.effective_bpm:.1f} BPM")
    def toggle_pfl(self,d):
        d.toggle_pfl()
        self.notify("PFL "+("on" if d.pfl_active else "off")+"; independent monitoring requires four audio channels")
    def ai_mix(self):
        if not self.app.all_playlist_paths:
            self.notify("AI MIX: add music to LIBRARY first");return
        self.app.trigger_smart_ai_mix();self.notify("AI MIX: loading next track")
    def wave(self,d,x,y,w,h,accent):
        self.rect(x,y,w,h,self.bg,self.edge)
        peaks=d.waveform_peaks
        if peaks is not None and len(peaks):
            colors=d.waveform_colors
            for i,a in enumerate(peaks):
                xx=x+(i+.5)*w/len(peaks); hh=max(1,float(a)*(h/2-3))
                col=colors[i] if colors and self.name in ('Dark Studio','Cyberpunk Neon','Titanium Metal') else accent
                self.line(xx,y+h/2-hh,xx,y+h/2+hh,col,max(1,int(w/len(peaks)*self.sx*.8)))
            xx=x+d._current_progress_ratio()*w
            self.line(xx,y,xx,y+h,self.fg,2)
        else: self.text(x+w/2,y+h/2,'No track loaded',12)
        def seek(px,py):
            if d.processed_samples is not None:
                d.loop_active=False;d.seek_to_ratio(max(0,min(.999,(px-x)/w)))
        self.hit(x,y,w,h,seek,seek)
    def deck(self,d,x,y,w,h,accent):
        self.rect(x,y,w,h,self.panel,accent,2)
        self.text(x+12,y+15,d.title,17,accent,'w',True)
        self.text(x+w-12,y+15,f'{d.effective_bpm:.1f} BPM' if d.raw_samples is not None else '-- BPM',15,anchor='e')
        self.text(x+12,y+35,str(d.track_label.cget('text'))[:32],12,anchor='w')
        self.text(x+w-12,y+35,format_time(d._current_sample_index()/44100),11,anchor='e')
        cx=x+w/2; cy=y+128; r=76
        # Compensate for display aspect so the jog wheel stays circular.
        rx=r*self.sy/self.sx
        for i in range(10):
            f=1-i*.075
            self.oval(cx-rx*f,cy-r*f,2*rx*f,2*r*f,self.bg if i%2==0 else self.panel,accent if i==0 else self.edge,2 if i==0 else 1)
        self.oval(cx-rx*.35,cy-r*.35,rx*.7,r*.7,accent,self.edge,2)
        self.oval(cx-rx*.09,cy-r*.09,rx*.18,r*.18,self.bg)
        angle=math.radians(d.jog_angle-90)
        self.line(cx+rx*.77*math.cos(angle),cy+r*.77*math.sin(angle),cx+rx*.96*math.cos(angle),cy+r*.96*math.sin(angle),self.fg,4)
        last=[None]
        def jog(px,py):
            if last[0] is not None and d.processed_samples is not None:
                delta=px-last[0];d.jog_angle=(d.jog_angle+delta*3)%360
                d.seek_to_ratio(max(0,min(.999,d._current_progress_ratio()+delta*330/len(d.processed_samples))))
            last[0]=px
        def start_jog(px,py): last[0]=px
        self.hit(cx-rx,cy-r,2*rx,2*r,start_jog,jog)
        bw=(w-20)/3
        for i,(label,fn) in enumerate((('LOAD',d.load_track),('PAUSE' if d.is_playing and not d.is_paused else 'PLAY',lambda:self.play_deck(d)),('SYNC',lambda:self.sync_deck(d)))):
            self.button(x+6+i*bw,y+211,bw-3,29,label,fn,self.play if i==1 else None,'#ffffff' if i==1 else None)
        for i in range(8):
            pc=(self.a,self.b,'#b67a15','#7650bb')[i%4]
            self.button(x+7+(i%4)*(w-12)/4,y+246+(i//4)*29,(w-12)/4-3,26,str(i+1),lambda i=i:self.cue(d,i),pc if d.cue_ratios[i] is not None else self.button_bg,'#ffffff' if d.cue_ratios[i] is not None else None)
        for i,(label,fn) in enumerate((('STOP',d.stop),('PFL ON' if d.pfl_active else 'PFL',lambda:self.toggle_pfl(d)),('LOOP ON' if d.loop_active else '4 BEAT',lambda:d.start_beat_loop(4) if d.processed_samples is not None else self.notify('Load music first')),('EXIT LOOP',d.exit_loop))):
            self.button(x+7+i*(w-12)/4,y+307,(w-12)/4-3,25,label,fn)
    def draw(self):
        c=self.canvas; self.sx=max(1,c.winfo_width())/1000;self.sy=max(1,c.winfo_height())/610
        self.bg,self.panel,self.button_bg,self.a,self.b,self.fg,self.play,self.edge=self.palette
        c.configure(bg=self.bg);c.delete('all');self.hits=[]
        a=self.app; l=a.get_visible_left_deck(); r=a.get_visible_right_deck()
        self.text(12,21,'PyDJ Infinity',18,self.a,'w',True)
        self.button(155,6,118,30,'EXTENSIONS',self.open_extensions)
        for x,w,label,fn in [(278,76,'HELP',self.open_help),(358,76,'AI MIX',self.ai_mix),(438,86,'AI CHAT',lambda:self.open_ai()),(528,75,'REC STOP' if a.is_recording else 'REC',a.toggle_recording),(607,95,'SKINS',self.choose),(706,95,'SETTINGS',self.open_luxury),(805,90,'AUDIO',self.start_audio),(899,89,'PANIC',a.panic)]:self.button(x,6,w,30,label,fn)
        self.wave(l,12,43,976,28,self.a);self.wave(r,12,75,976,28,self.b)
        for i,k in enumerate('ACEGBDFH'):
            self.button(12+i*60,108,57,24,k,lambda k=k:a.select_layer(k),self.a if k==a.left_active_layer else self.b if k==a.right_active_layer else None)
        self.button(500,108,120,24,'STORE CUE' if not self.store else 'STORE: ON',lambda:setattr(self,'store',not self.store),self.play if self.store else None)
        self.button(625,108,115,24,'PRO FX',a.open_pro)
        self.button(745,108,115,24,'AI STEMS',a.ai_studio)
        self.button(865,108,123,24,'FOLDER',a.import_folder)
        self.deck(l,12,140,318,337,self.a);self.deck(r,670,140,318,337,self.b)
        self.rect(338,140,324,337,self.panel,self.edge,2);self.text(500,156,'MASTER MIXER',17,bold=True)
        keys=[a.left_active_layer, next(k for k in 'ACEG' if k!=a.left_active_layer),next(k for k in 'BDFH' if k!=a.right_active_layer),a.right_active_layer]
        for i,k in enumerate(keys):
            d=getattr(a,'deck_'+k.lower());xx=382+i*79;accent=self.a if k in 'ACEG' else self.b
            self.text(xx,179,k,14,accent,bold=True)
            for j,(scale,label) in enumerate(((d.high_slider,'HIGH'),(d.mid_slider,'MID'),(d.low_slider,'LOW'),(d.filter_slider,'FILTER'))):self.knob(xx,205+j*49,scale,label,accent)
            self.slider(xx-10,383,20,62,d.vol_slider,True)
        self.slider(370,452,260,17,a.crossfader)
        self.text(348,460,'L',11);self.text(650,460,'R',11)
        tabs=['LIBRARY','STEMS','FX','SYNTH','DRUMS','LIGHTS','SAMPLER','MASTER']
        for i,name in enumerate(tabs):
            fn = a.ai_studio if name=='STEMS' else a.open_pro if name=='FX' else lambda n=name:setattr(self,'tab',n)
            self.button(12+i*122,482,118,27,name,fn,self.play if self.tab==name else None)
        if self.tab == 'LIBRARY': self.library(l,r)
        else: self.rack()
        self.text(12,596,(self.notice if time.monotonic()<self.notice_until else self.status.get())[:80],11,anchor='w')
        self.text(640,596,'MASTER',10)
        self.slider(677,589,150,15,a.master_slider)
        self.text(988,596,self.name,11,anchor='e')
        if self.choice_open:
            self.hits=[]
            self.rect(175,125,650,365,self.panel,self.a,3)
            self.text(500,148,'SELECT A SKIN',19,bold=True)
            for i,(name,palette) in enumerate(SKINS.items()):
                self.button(190+(i%2)*315,170+(i//2)*43,305,38,name,lambda n=name:self.show(n),palette[1],palette[5])
            self.button(745,132,65,28,'CLOSE',self.choose)

    def library(self,l,r):
        a=self.app
        self.rect(12,514,976,70,self.panel,self.edge)
        self.text(22,524,'TRACK / ARTIST',10,anchor='w');self.text(550,524,'BPM',10);self.text(620,524,'KEY',10);self.text(690,524,'ENERGY',10)
        paths=a.all_playlist_paths
        db=load_cue_database()
        for i,p in enumerate(paths[self.scroll:self.scroll+3]):
            yy=538+i*14
            if self.selected==p:self.rect(18,yy-7,720,14,self.button_bg)
            self.text(22,yy,os.path.basename(p)[:65],11,anchor='w');self.hit(18,yy-7,720,14,lambda p=p:setattr(self,'selected',p))
            info=db.get(os.path.abspath(p),{})
            self.text(550,yy,info.get('bpm','--'),10);self.text(620,yy,info.get('key','--'),10);self.text(690,yy,info.get('energy','--'),10)
        self.button(750,519,110,24,'+ TRACKS',a.add_to_playlist);self.button(864,519,57,24,'UP',lambda:self.page(-3));self.button(924,519,58,24,'DOWN',lambda:self.page(3))
        self.button(750,548,112,26,'LOAD LEFT',lambda:self.load_selected(l));self.button(865,548,117,26,'LOAD RIGHT',lambda:self.load_selected(r))
    def rack(self):
        a=self.app
        self.rect(12,514,976,70,self.panel,self.edge)
        def buttons(items,y=520,h=26):
            w=964/len(items)
            for i,(label,fn,*color) in enumerate(items): self.button(18+i*w,y,w-4,h,label,fn,color[0] if color else None)
        if self.tab=='SAMPLER':
            buttons([(n,lambda i=i:a.sampler.play_idx(i,a.master_volume)) for i,n in enumerate(a.sampler.pad_names)])
            buttons([('NOISE',lambda:a.sampler.trigger_noise_sweep(a.master_volume))]+[(f'LOAD PAD {i+1}',lambda i=i:a._assign_custom_pad(i)) for i in range(4,8)]+[('GRAB L',a.get_visible_left_deck().grab_loop_to_sampler),('GRAB R',a.get_visible_right_deck().grab_loop_to_sampler)],550)
        elif self.tab=='SYNTH':
            buttons([(n,lambda i=i:a.lead_synth.trigger_key(i,a.master_volume)) for i,n in enumerate(a.lead_synth.note_names)])
            buttons([(a.lead_synth.waveform,a._cycle_synth_wave),('ARP ON' if a.lead_synth.arp_enabled else 'ARP OFF',a._toggle_synth_arp),('OCT -',lambda:a._shift_synth_oct(-1)),(f'OCT {a.lead_synth.octave} +',lambda:a._shift_synth_oct(1))],550)
        elif self.tab=='DRUMS':
            # Four compact rows fit in the performance rack.
            self.button(18,519,110,28,'STOP' if a.seq_running else 'START',a.toggle_drum_seq,self.play if a.seq_running else None)
            self.button(18,550,110,28,'PRESETS',self.drum_presets)
            for j,(name,pattern) in enumerate(a.drum_patterns.items()):
                yy=519+j*15;self.text(137,yy+7,name,10,anchor='w')
                for i,on in enumerate(pattern):
                    xx=190+i*49;self.rect(xx,yy,45,13,self.play if on else self.button_bg,self.edge)
                    self.hit(xx,yy,45,13,lambda n=name,i=i:a.toggle_drum_step(n,i))
        elif self.tab=='LIGHTS':
            # Draw the existing simulated light beams in the current skin.
            import math
            for i in range(8):
                x=35+i*110; dx=22*math.sin(a.light_phase*.25+i)
                active=a.seq_running or any(d.is_playing and not d.is_paused for d in a.all_decks())
                col=(self.a,self.b,self.edge,self.play)[i%4]
                if active:self.canvas.create_polygon(*self.xy(x,521),*self.xy(x+dx-20,579),*self.xy(x+dx+20,579),fill=col,outline='')
                self.oval(x-4,518,8,8,col)
            self.text(925,540,'CLUB LIGHTS',11)
        elif self.tab=='MASTER':
            buttons([('GAIN '+('ON' if a.auto_gain_enabled else 'OFF'),a.toggle_auto_gain),('LIMIT '+('ON' if a.master_limiter_enabled else 'OFF'),a.toggle_limiter),('WIDE '+('ON' if a.stereo_wide_enabled else 'OFF'),a.toggle_stereo_wide),('SUB '+('ON' if a.sub_enhance_enabled else 'OFF'),a.toggle_sub_enhance),('SAVE SET',a.save_session_snapshot),('LOAD SET',a.load_session_snapshot)])
            buttons([('CONT '+('ON' if a.continuous_automix else 'OFF'),a.toggle_continuous_dj),('FADE ON' if a.automix_active else 'FADE',a.toggle_automix),(f'{a.tap_bpm:.1f} BPM' if a.tap_bpm else 'TAP',a.handle_tap_tempo),('CURVE',a.toggle_xfader_curve),('SAVE CRATE',a.save_crate_json),('LOAD CRATE',a.load_crate_json)],550)

    def drum_presets(self):
        win=open_panel(self.app,'Drum presets')
        for name in ('HOUSE','TECHNO','HIPHOP','AFRO','D&B','CLR'):
            tk.Button(win,text=name,command=lambda n=name:(self.app.apply_drum_preset(n),self.notify('Drum preset: '+n),win.close_panel())).pack(fill='x')

    def load_selected(self,d):
        if self.selected in self.app.all_playlist_paths:
            self.app.playlist_cursor=self.app.all_playlist_paths.index(self.selected)
            d.load_from_path(self.selected);self.notify(d.title+": loading track")
        else:self.notify("Select a track in LIBRARY first")
    def open_ai(self):
        from ai_panel import open_ai
        open_ai(self.app)

    def open_help(self):
        from help_panel import open_help
        open_help(self.app)

    def open_extensions(self):
        from extensions_panel import open_extensions
        open_extensions(self.app)

    def open_luxury(self):
        from luxury_panel import open_luxury
        open_luxury(self.app)
