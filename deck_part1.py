from common import *
from effects import extra_effects

class DJDeckPart1:
    def __init__(self, parent, channel_id, title, accent_color, update_callback, sync_callback, log_callback, grab_callback):
        self.channel = pygame.mixer.Channel(channel_id)
        self.title = title
        self.accent_color = accent_color
        self.update_callback = update_callback
        self.sync_callback = sync_callback
        self.log_callback = log_callback
        self.grab_callback = grab_callback

        self.current_filepath = None
        self.raw_samples = None
        self._dsp_timer = None
        self._extra_fx = {}
        self._reverse = False
        self._busy = False
        self._pending_dsp = False
        self._load_generation = 0
        self._loading = False
        self.beat_offset = 0.0
        self.processed_samples = None
        self.active_sound = None
        self.waveform_peaks = None
        self.waveform_colors = None
        self.is_playing = False
        self.is_paused = False
        self.volume = 0.85
        self.auto_gain_mult = 1.0
        self.effective_gain = 0.85

        # Analysis, Key-Lock, Stems & Slip Mode
        self.base_bpm = 120.0
        self.camelot_key = "--"
        self.energy_level = 0
        self.pitch_ratio = 1.0
        self.key_lock = False
        self.semitone_shift = 0
        self.stem_mode = "FULL"
        self.pfl_active = False
        self.slip_mode = False
        self.slip_anchor_time = 0.0
        self.slip_anchor_sample = 0

        # FX toggles & Transition Macros
        self.echo_enabled = False
        self.gate_enabled = False
        self.crush_enabled = False
        self.flange_enabled = False
        self.reverb_enabled = False
        self.bass_kill_active = False
        self.echo_out_active = False
        self.buildup_active = False

        # Loop, Roll & Jogwheel
        self.loop_active = False
        self.loop_beats = 4.0
        self.loop_start_sample = 0
        self.loop_end_sample = 0
        self.jog_angle = 0.0
        self.last_jog_x = None

        # Timing & 4 Smart Hot Cues (Intro, Build, Drop, Outro)
        self.play_start_time = 0.0
        self.play_offset_samples = 0
        self.set_cue_mode = False
        self.cue_ratios = [0.0, 0.25, 0.50, 0.75] + [None] * 12

        # UI Frame
        self.frame = tk.Frame(parent, bg="#1e1e24", bd=2, relief="ridge", padx=5, pady=3)

        # Header
        header = tk.Frame(self.frame, bg="#1e1e24")
        header.pack(fill="x")
        tk.Label(header, text=title, font=("Arial", 10, "bold"), fg=accent_color, bg="#1e1e24").pack(side="left")

        self.key_badge = tk.Label(header, text="KEY: --", font=("Arial", 7, "bold"), fg="#121216", bg="#ffcc00", padx=3)
        self.key_badge.pack(side="left", padx=2)

        self.energy_badge = tk.Label(header, text="⚡E-", font=("Arial", 7, "bold"), fg="white", bg="#33333d", padx=3)
        self.energy_badge.pack(side="left", padx=1)

        self.keylock_btn = tk.Button(header, text="KL", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                     command=self.toggle_key_lock)
        self.keylock_btn.pack(side="left", padx=1)

        tk.Button(header, text="-1", bg="#2b2b36", fg="white", font=("Arial", 6, "bold"),
                  command=lambda: self.shift_semitone(-1)).pack(side="left", padx=1)
        tk.Button(header, text="+1", bg="#2b2b36", fg="white", font=("Arial", 6, "bold"),
                  command=lambda: self.shift_semitone(1)).pack(side="left", padx=1)

        self.pfl_btn = tk.Button(header, text="PFL", bg="#2b2b36", fg="#00d4ff", font=("Arial", 6, "bold"),
                                 command=self.toggle_pfl)
        self.pfl_btn.pack(side="left", padx=1)

        self.slip_btn = tk.Button(header, text="SLIP", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                                  command=self.toggle_slip_mode)
        self.slip_btn.pack(side="left", padx=1)

        self.bpm_label = tk.Label(header, text="--.- BPM", font=("Arial", 8, "bold"), fg="#00ff88", bg="#1e1e24")
        self.bpm_label.pack(side="right")

        # Track Info + Timecode
        info_row = tk.Frame(self.frame, bg="#121216", padx=4, pady=1)
        info_row.pack(fill="x", pady=1)
        self.track_label = tk.Label(info_row, text="No track loaded", font=("Arial", 7),
                                    fg="#cccccc", bg="#121216", anchor="w")
        self.track_label.pack(side="left", expand=True, fill="x")
        self.time_label = tk.Label(info_row, text="00:00 / 00:00", font=("Consolas", 7, "bold"),
                                   fg="#ffffff", bg="#121216")
        self.time_label.pack(side="right")

        # Overview RGB Waveform
        self.wave_height = 26
        self.wave_canvas = tk.Canvas(self.frame, height=self.wave_height, bg="#0e0e12",
                                     highlightthickness=1, highlightbackground="#33333d", cursor="")
        self.wave_canvas.pack(fill="x", pady=1)
        self.wave_canvas.bind("<Button-1>", self.on_waveform_click)
        self.wave_canvas.bind("<Configure>", lambda e: self.redraw_waveform())

        # Top Controls: Load/Play | Jog Wheel | Sync/Brake/FX
        deck_top = tk.Frame(self.frame, bg="#1e1e24")
        deck_top.pack(fill="x", pady=1)

        left_ctrl = tk.Frame(deck_top, bg="#1e1e24")
        left_ctrl.pack(side="left", expand=True, fill="both", padx=(0, 3))

        load_stem_row = tk.Frame(left_ctrl, bg="#1e1e24")
        load_stem_row.pack(fill="x", pady=(0, 2))
        tk.Button(load_stem_row, text=" Load", command=self.load_track,
                  bg="#33333d", fg="white", font=("Arial", 7, "bold"), pady=1).pack(side="left", expand=True, fill="x", padx=(0, 1))
        self.stem_btn = tk.Button(load_stem_row, text="STEM: FULL", command=self.cycle_stem_mode,
                                  bg="#2b2b36", fg="#00d4ff", font=("Arial", 6, "bold"), pady=1)
        self.stem_btn.pack(side="left", padx=1)
        tk.Button(load_stem_row, text=" GRAB", command=self.grab_loop_to_sampler,
                  bg="#6f42c1", fg="white", font=("Arial", 6, "bold"), pady=1).pack(side="right", padx=(1, 0))

        t_row = tk.Frame(left_ctrl, bg="#1e1e24")
        t_row.pack(fill="x")
        self.play_btn = tk.Button(t_row, text="▶ PLAY", command=self.play_pause,
                                  bg="#28a745", fg="white", font=("Arial", 8, "bold"), height=1)
        self.play_btn.pack(side="left", expand=True, fill="x", padx=(0, 1))
        tk.Button(t_row, text="⏹", command=self.stop, width=2,
                  bg="#dc3545", fg="white", font=("Arial", 8, "bold"), height=1).pack(side="right")

        # Jog Wheel
        self.jog_size = 38
        self.jog_canvas = tk.Canvas(deck_top, width=self.jog_size, height=self.jog_size,
                                    bg="#1e1e24", highlightthickness=0, cursor="")
        self.jog_canvas.pack(side="left", padx=2)
        self.jog_canvas.bind("<Button-1>", self._on_jog_press)
        self.jog_canvas.bind("<B1-Motion>", self._on_jog_drag)
        self.jog_canvas.bind("<ButtonRelease-1>", self._on_jog_release)
        self._draw_jog_wheel()

        # Right Column: SYNC + BRAKE/SPIN + FX
        right_ctrl = tk.Frame(deck_top, bg="#1e1e24")
        right_ctrl.pack(side="right", expand=True, fill="both", padx=(3, 0))

        top_r = tk.Frame(right_ctrl, bg="#1e1e24")
        top_r.pack(fill="x", pady=(0, 1))
        self.sync_btn = tk.Button(top_r, text=" SYNC", command=lambda: self.sync_callback(self),
                                  bg="#00a896", fg="white", font=("Arial", 7, "bold"), pady=1)
        self.sync_btn.pack(side="left", expand=True, fill="x", padx=(0, 1))
        tk.Button(top_r, text="⏹BRK", command=self.trigger_vinyl_brake,
                  bg="#444452", fg="#ff8800", font=("Arial", 6, "bold"), pady=1).pack(side="left", padx=1)
        tk.Button(top_r, text="⏪SPN", command=self.trigger_spinback,
                  bg="#444452", fg="#ffcc00", font=("Arial", 6, "bold"), pady=1).pack(side="left", padx=1)
        self.kill_btn = tk.Button(top_r, text="KILL B", bg="#2b2b36", fg="#ff6666", font=("Arial", 6, "bold"),
                                  pady=1, command=self.toggle_bass_kill)
        self.kill_btn.pack(side="right", padx=(1, 0))

        fx_row = tk.Frame(right_ctrl, bg="#1e1e24")
        fx_row.pack(fill="x")
        self.echo_btn = tk.Button(fx_row, text="ECHO", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                  command=self.toggle_echo)
        self.echo_btn.pack(side="left", expand=True, fill="x", padx=(0, 1))
        self.reverb_btn = tk.Button(fx_row, text="VERB", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                    command=self.toggle_reverb)
        self.reverb_btn.pack(side="left", expand=True, fill="x", padx=1)
        self.gate_btn = tk.Button(fx_row, text="GATE", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                  command=self.toggle_gate)
        self.gate_btn.pack(side="left", expand=True, fill="x", padx=1)
        self.crush_btn = tk.Button(fx_row, text="CRSH", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                   command=self.toggle_crush)
        self.crush_btn.pack(side="left", expand=True, fill="x", padx=1)
        self.flange_btn = tk.Button(fx_row, text="FLNG", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                    command=self.toggle_flange)
        self.flange_btn.pack(side="right", expand=True, fill="x", padx=(1, 0))

        # Beat Jump + Auto-Loop + 1/2x 2x + 4 Smart Phrase Cues (IN, BLD, DRP, OUT)
        loop_cue_row = tk.Frame(self.frame, bg="#18181d", padx=2, pady=1)
        loop_cue_row.pack(fill="x", pady=1)

        tk.Button(loop_cue_row, text="◀4B", bg="#2b2b36", fg="#00d4ff", font=("Arial", 6, "bold"),
                  command=lambda: self.beat_jump(-4)).pack(side="left", padx=1)
        tk.Button(loop_cue_row, text="4B▶", bg="#2b2b36", fg="#00d4ff", font=("Arial", 6, "bold"),
                  command=lambda: self.beat_jump(4)).pack(side="left", padx=(0, 2))

        for beats in (2, 4, 8):
            tk.Button(loop_cue_row, text=f"{beats}B", bg="#2b2b36", fg="#00ff88", font=("Arial", 6, "bold"),
                      command=lambda b=beats: self.start_beat_loop(b)).pack(side="left", padx=1)
        tk.Button(loop_cue_row, text="½", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                  command=lambda: self.scale_active_loop(0.5)).pack(side="left", padx=1)
        tk.Button(loop_cue_row, text="2x", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                  command=lambda: self.scale_active_loop(2.0)).pack(side="left", padx=1)
        self.exit_loop_btn = tk.Button(loop_cue_row, text="X", bg="#444452", fg="white", font=("Arial", 6, "bold"),
                                       command=self.exit_loop)
        self.exit_loop_btn.pack(side="left", padx=(1, 3))

        self.set_btn = tk.Button(loop_cue_row, text="SET", bg="#444452", fg="white", font=("Arial", 6, "bold"),
                                 command=self.toggle_set_mode)
        self.set_btn.pack(side="left", padx=(0, 2))

        cue_colors = ["#007bff", "#ff8800", "#dc3545", "#6f42c1"]
        cue_labels = ["IN", "BLD", "DRP", "OUT"]
        self.cue_buttons = []
        for i in range(4):
            btn = tk.Button(loop_cue_row, text=cue_labels[i], bg=cue_colors[i], fg="white", font=("Arial", 6, "bold"),
                            command=lambda idx=i: self.handle_cue(idx))
            btn.pack(side="left", expand=True, fill="x", padx=1)
            self.cue_buttons.append(btn)

        # Quantized Beat-Roll + Beat-Slicer + Build-Up + Echo-Out Macros
        roll_row = tk.Frame(self.frame, bg="#14141a", padx=2, pady=1)
        roll_row.pack(fill="x", pady=(0, 1))
        tk.Label(roll_row, text="ROLL:", fg="#888899", bg="#14141a", font=("Arial", 6, "bold")).pack(side="left", padx=(0, 1))
        for label, frac in (("1/2", 0.5), ("1/4", 0.25), ("1/8", 0.125), ("1/16", 0.0625)):
            rb = tk.Button(roll_row, text=label, bg="#252532", fg="#ff4d94", font=("Arial", 6, "bold"))
            rb.pack(side="left", expand=True, fill="x", padx=1)
            rb.bind("<ButtonPress-1>", lambda e, f=frac: self.start_beat_loop(f, is_roll=True))
            rb.bind("<ButtonRelease-1>", lambda e: self.exit_loop(force_slip=True))

        for s_idx in range(4):
            tk.Button(roll_row, text=f"S{s_idx+1}", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                      command=lambda si=s_idx: self.trigger_beat_slice(si)).pack(side="left", padx=1)

        self.buildup_btn = tk.Button(roll_row, text="BUILD", bg="#2b2b36", fg="#ff8800", font=("Arial", 6, "bold"),
                                     command=self.trigger_buildup_macro)
        self.buildup_btn.pack(side="right", padx=(2, 0))

        self.echo_out_btn = tk.Button(roll_row, text="ECHO-OUT", bg="#2b2b36", fg="#00d4ff", font=("Arial", 6, "bold"),
                                      command=self.trigger_echo_out)
        self.echo_out_btn.pack(side="right", padx=(2, 0))

        # Middle Panel: EQ + Filter | Tempo | VU | Vol
        mid_panel = tk.Frame(self.frame, bg="#1e1e24")
        mid_panel.pack(fill="both", expand=True, pady=1)

        eq_box = tk.Frame(mid_panel, bg="#18181d", padx=4, pady=1)
        eq_box.pack(side="left", fill="both", expand=True, padx=(0, 3))

        self.low_slider = self._make_eq_slider(eq_box, "LOW", 0.0, 2.0, 1.0)
        self.mid_slider = self._make_eq_slider(eq_box, "MID", 0.0, 2.0, 1.0)
        self.high_slider = self._make_eq_slider(eq_box, "HIGH", 0.0, 2.0, 1.0)
        self.filter_slider = self._make_eq_slider(eq_box, "FLTR", -1.0, 1.0, 0.0)

        btn_row = tk.Frame(eq_box, bg="#18181d")
        btn_row.pack(fill="x", pady=(1, 0))
        tk.Button(btn_row, text="Apply DSP", command=self.apply_dsp_async,
                  bg="#ff8800", fg="black", font=("Arial", 7, "bold")).pack(side="left", expand=True, fill="x", padx=(0, 2))
        tk.Button(btn_row, text="Reset", command=self.reset_dsp,
                  bg="#444452", fg="white", font=("Arial", 7, "bold")).pack(side="right", padx=(2, 0))

        # Tempo Slider
        pitch_box = tk.Frame(mid_panel, bg="#18181d", padx=2, pady=1)
        pitch_box.pack(side="left", fill="y", padx=2)
        tk.Label(pitch_box, text="BPM", fg="#aaaaaa", bg="#18181d", font=("Arial", 6, "bold")).pack()
        self.pitch_slider = tk.Scale(pitch_box, from_=20.0, to=-20.0, resolution=0.1, orient="vertical",
                                     command=self.on_pitch_slide, bg="#18181d", fg="white",
                                     highlightthickness=0, troughcolor="#121216",
                                     sliderlength=14, width=11, length=54, showvalue=False)
        self.pitch_slider.set(0.0)
        self.pitch_slider.pack()

        # VU-Meter
        vu_box = tk.Frame(mid_panel, bg="#1e1e24")
        vu_box.pack(side="left", fill="y", padx=2)
        tk.Label(vu_box, text="VU", fg="#aaaaaa", bg="#1e1e24", font=("Arial", 6, "bold")).pack()
        self.vu_canvas = tk.Canvas(vu_box, width=8, height=54, bg="#101014", highlightthickness=1, highlightbackground="#33333d")
        self.vu_canvas.pack(pady=1)

        # Volume Fader
        vol_box = tk.Frame(mid_panel, bg="#1e1e24")
        vol_box.pack(side="right", fill="y", padx=(2, 0))
        tk.Label(vol_box, text="VOL", fg="#aaaaaa", bg="#1e1e24", font=("Arial", 6, "bold")).pack()
        self.vol_slider = tk.Scale(vol_box, from_=100, to=0, orient="vertical", command=self.on_volume_change,
                                   bg="#1e1e24", fg="white", highlightthickness=0, troughcolor="#121216",
                                   sliderlength=16, width=14, length=54)
        self.vol_slider.set(85)
        self.vol_slider.pack()


    def _make_eq_slider(self, parent, name, f_min, f_max, default_val):
        row = tk.Frame(parent, bg="#18181d")
        row.pack(fill="x", pady=0)
        tk.Label(row, text=name, width=4, fg="white", bg="#18181d", font=("Arial", 6, "bold")).pack(side="left")
        s = tk.Scale(row, from_=f_min, to=f_max, resolution=0.1, orient="horizontal",
                     bg="#18181d", fg="white", highlightthickness=0, troughcolor="#121216",
                     sliderlength=11, width=7, showvalue=False)
        s.set(default_val)
        s.pack(side="right", expand=True, fill="x")
        return s


    def trigger_beat_slice(self, slice_idx: int):
        if self.processed_samples is None or self.effective_bpm <= 0:
            return
        spb = (60.0 / self.effective_bpm) * SAMPLE_RATE
        bar_len = spb * 4.0
        cur = self._current_sample_index()
        bar_start = int(cur // bar_len) * int(bar_len)
        target = min(len(self.processed_samples) - 500, int(bar_start + slice_idx * spb))
        self.seek_to_ratio(max(0, target) / float(len(self.processed_samples)))
        self.redraw_waveform()


    def trigger_buildup_macro(self):
        if not self.is_playing or self.buildup_active:
            return
        self.buildup_active = True
        self.buildup_btn.config(bg="#ff8800", fg="black")
        if not self.reverb_enabled:
            self.toggle_reverb()
        self._step_buildup(0)


    def _step_buildup(self, step: int):
        if not self.buildup_active:
            return
        if step >= 8 or not self.is_playing:
            self.buildup_active = False
            self.buildup_btn.config(bg="#2b2b36", fg="#ff8800")
            self.filter_slider.set(0.0)
            if self.reverb_enabled:
                self.reverb_enabled = False
                self.reverb_btn.config(bg="#2b2b36", fg="#cccccc")
            self.apply_dsp_async()
            return
        self.filter_slider.set(round(min(0.85, (step + 1) * 0.1), 1))
        self.apply_dsp_async()
        self.frame.after(280, lambda: self._step_buildup(step + 1))


    def grab_loop_to_sampler(self):
        if self.processed_samples is None or self.effective_bpm <= 0:
            return
        cur = self._current_sample_index()
        four_beats = int(4.0 * (60.0 / self.effective_bpm) * SAMPLE_RATE)
        end = min(len(self.processed_samples), cur + four_beats)
        if end <= cur + 1000:
            return
        clip = self.processed_samples[cur:end].copy()
        self.grab_callback(f" {self.title[-1]}_4B", clip)


    def toggle_pfl(self):
        self.pfl_active = not self.pfl_active
        self.pfl_btn.config(bg="#00d4ff" if self.pfl_active else "#2b2b36",
                            fg="black" if self.pfl_active else "#00d4ff")
        self.update_callback()


    def toggle_slip_mode(self):
        self.slip_mode = not self.slip_mode
        self.slip_btn.config(bg="#ffcc00" if self.slip_mode else "#2b2b36",
                             fg="black" if self.slip_mode else "#ffcc00")
        if self.slip_mode:
            self.slip_anchor_time = time.monotonic()
            self.slip_anchor_sample = self._current_sample_index()


    def beat_jump(self, beats: float):
        if self.processed_samples is None or self.effective_bpm <= 0:
            return
        jump_samples = int(beats * (60.0 / self.effective_bpm) * SAMPLE_RATE)
        total = len(self.processed_samples)
        new_pos = max(0, min(total - 1000, self._current_sample_index() + jump_samples))
        self.seek_to_ratio(new_pos / float(total))
        self.redraw_waveform()


    def toggle_key_lock(self):
        self.key_lock = not self.key_lock
        self.keylock_btn.config(bg="#00ff88" if self.key_lock else "#2b2b36",
                                fg="black" if self.key_lock else "#cccccc")
        self.apply_dsp_async()


    def shift_semitone(self, delta: int):
        self.semitone_shift = max(-6, min(6, self.semitone_shift + delta))
        sign = f"{self.semitone_shift:+d}" if self.semitone_shift != 0 else ""
        self.key_badge.config(text=f"{self.camelot_key}{sign}")
        self.apply_dsp_async()


    def cycle_stem_mode(self):
        modes = ["FULL", "VOCAL", "INST"]
        next_idx = (modes.index(self.stem_mode) + 1) % len(modes)
        self.stem_mode = modes[next_idx]
        colors = {"FULL": ("#2b2b36", "#00d4ff"), "VOCAL": ("#ff4d94", "black"), "INST": ("#ffcc00", "black")}
        bg, fg = colors[self.stem_mode]
        self.stem_btn.config(text=f"STEM: {self.stem_mode}", bg=bg, fg=fg)
        self.apply_dsp_async()


    def trigger_vinyl_brake(self):
        if self.processed_samples is None or not self.is_playing:
            return
        cur = self._current_sample_index()
        src_len = int(0.75 * SAMPLE_RATE)
        end = min(len(self.processed_samples), cur + src_len)
        chunk = self.processed_samples[cur:end]
        if len(chunk) < 1000:
            return
        out_len = int(1.25 * SAMPLE_RATE)
        u = np.linspace(0.0, 1.0, out_len)
        src_pos = (1.0 - (1.0 - u) ** 2.2) * (len(chunk) - 1)
        brake_wave = chunk[src_pos.astype(np.int32)]
        env = np.linspace(1.0, 0.0, out_len)[:, None]
        snd = pygame.sndarray.make_sound(np.clip(brake_wave * env, -32768, 32767).astype(np.int16))
        self.channel.play(snd, loops=0)
        self.is_playing = False
        self.is_paused = False
        self.play_btn.config(text="▶ PLAY", bg="#28a745", fg="white")


    def trigger_spinback(self):
        if self.processed_samples is None or not self.is_playing:
            return
        cur = self._current_sample_index()
        start = max(0, cur - int(0.8 * SAMPLE_RATE))
        chunk = self.processed_samples[start:cur][::-1]
        if len(chunk) < 1000:
            return
        t_idx = (np.linspace(0, 1, len(chunk)) ** 0.65) * (len(chunk) - 1)
        spin_wave = chunk[t_idx.astype(np.int32)]
        env = np.linspace(1.0, 0.0, len(spin_wave))[:, None]
        spin_snd = pygame.sndarray.make_sound(np.clip(spin_wave * env, -32768, 32767).astype(np.int16))
        self.channel.play(spin_snd, loops=0)
        self.is_playing = False
        self.is_paused = False
        self.play_btn.config(text="▶ PLAY", bg="#28a745", fg="white")


    def trigger_echo_out(self):
        if not self.is_playing or self.echo_out_active:
            return
        self.echo_out_active = True
        self.echo_out_btn.config(bg="#00d4ff", fg="black")
        if not self.echo_enabled:
            self.toggle_echo()
        self._step_echo_out(0)


    def _step_echo_out(self, step: int):
        if not self.echo_out_active:
            return
        if step >= 12 or not self.is_playing:
            self.echo_out_active = False
            self.echo_out_btn.config(bg="#2b2b36", fg="#00d4ff")
            self.stop()
            self.vol_slider.set(85)
            return
        new_vol = max(0, int(self.vol_slider.get() * 0.82))
        self.vol_slider.set(new_vol)
        self.frame.after(220, lambda: self._step_echo_out(step + 1))


    def toggle_bass_kill(self):
        self.bass_kill_active = not self.bass_kill_active
        self.kill_btn.config(bg="#ff3355" if self.bass_kill_active else "#2b2b36",
                             fg="white" if self.bass_kill_active else "#ff6666")
        self.apply_dsp_async()


    def toggle_echo(self):
        self.echo_enabled = not self.echo_enabled
        self.echo_btn.config(bg="#00d4ff" if self.echo_enabled else "#2b2b36",
                             fg="black" if self.echo_enabled else "#cccccc")
        self.apply_dsp_async()


    def toggle_reverb(self):
        self.reverb_enabled = not self.reverb_enabled
        self.reverb_btn.config(bg="#b366ff" if self.reverb_enabled else "#2b2b36",
                               fg="black" if self.reverb_enabled else "#cccccc")
        self.apply_dsp_async()


    def toggle_gate(self):
        self.gate_enabled = not self.gate_enabled
        self.gate_btn.config(bg="#ff4d94" if self.gate_enabled else "#2b2b36",
                             fg="black" if self.gate_enabled else "#cccccc")
        self.apply_dsp_async()


    def toggle_crush(self):
        self.crush_enabled = not self.crush_enabled
        self.crush_btn.config(bg="#ff8800" if self.crush_enabled else "#2b2b36",
                              fg="black" if self.crush_enabled else "#cccccc")
        self.apply_dsp_async()


    def toggle_flange(self):
        self.flange_enabled = not self.flange_enabled
        self.flange_btn.config(bg="#00ff88" if self.flange_enabled else "#2b2b36",
                               fg="black" if self.flange_enabled else "#cccccc")
        self.apply_dsp_async()


    def _draw_jog_wheel(self):
        self.jog_canvas.delete("all")
        s = self.jog_size
        cx, cy = s // 2, s // 2
        r = cx - 2
        self.jog_canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#111115", outline=self.accent_color, width=2)
        self.jog_canvas.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill=self.accent_color, outline="")

        rad = math.radians(self.jog_angle)
        x2 = cx + int((r - 3) * math.cos(rad))
        y2 = cy + int((r - 3) * math.sin(rad))
        self.jog_canvas.create_line(cx, cy, x2, y2, fill="#ffffff", width=2)


    def _on_jog_press(self, event):
        self.last_jog_x = event.x
        if self.slip_mode and self.is_playing:
            self.slip_anchor_time = time.monotonic()
            self.slip_anchor_sample = self._current_sample_index()


    def _on_jog_drag(self, event):
        if self.processed_samples is None or self.last_jog_x is None:
            return
        dx = event.x - self.last_jog_x
        self.last_jog_x = event.x
        self.jog_angle = (self.jog_angle + dx * 6) % 360
        self._draw_jog_wheel()

        nudge_samples = int(dx * 0.015 * SAMPLE_RATE)
        total = len(self.processed_samples)
        new_pos = max(0, min(total - 1000, self._current_sample_index() + nudge_samples))
        self.seek_to_ratio(new_pos / float(total))


    def _on_jog_release(self, event):
        if self.slip_mode and self.is_playing and self.processed_samples is not None:
            elapsed = int((time.monotonic() - self.slip_anchor_time) * SAMPLE_RATE)
            target_sample = (self.slip_anchor_sample + elapsed) % len(self.processed_samples)
            self.seek_to_ratio(target_sample / float(len(self.processed_samples)))
            self.redraw_waveform()


    def start_beat_loop(self, beats: float, is_roll: bool = False):
        if self.processed_samples is None or self.effective_bpm <= 0:
            return
        cur_sample = self._current_sample_index()
        if (self.slip_mode or is_roll) and not self.loop_active:
            self.slip_anchor_time = time.monotonic()
            self.slip_anchor_sample = cur_sample

        self.loop_beats = beats
        sec_per_beat = 60.0 / self.effective_bpm
        loop_samples = max(400, int(beats * sec_per_beat * SAMPLE_RATE))

        self.loop_start_sample = cur_sample
        self.loop_end_sample = min(len(self.processed_samples), cur_sample + loop_samples)
        if self.loop_end_sample <= self.loop_start_sample + 300:
            return

        self.loop_active = True
        self.exit_loop_btn.config(bg="#00ff88", fg="black")
        loop_slice = np.clip(self.processed_samples[self.loop_start_sample:self.loop_end_sample], -32768, 32767).astype(np.int16)
        self.active_sound = pygame.sndarray.make_sound(loop_slice)

        self.channel.play(self.active_sound, loops=-1 if self.loop_active else 0)
        self.play_offset_samples = self.loop_start_sample
        self.play_start_time = time.monotonic()
        self.is_playing = True
        self.is_paused = False
        self.play_btn.config(text="⏸ PAUSE", bg="#ffc107", fg="black")
        self.update_callback()
        self.redraw_waveform()


    def scale_active_loop(self, mult: float):
        if not self.loop_active or self.processed_samples is None or self.effective_bpm <= 0:
            return
        new_beats = max(0.0625, min(32.0, self.loop_beats * mult))
        self.loop_beats = new_beats
        sec_per_beat = 60.0 / self.effective_bpm
        loop_samples = max(400, int(new_beats * sec_per_beat * SAMPLE_RATE))
        self.loop_end_sample = min(len(self.processed_samples), self.loop_start_sample + loop_samples)
        loop_slice = np.clip(self.processed_samples[self.loop_start_sample:self.loop_end_sample], -32768, 32767).astype(np.int16)
        self.active_sound = pygame.sndarray.make_sound(loop_slice)
        self.channel.play(self.active_sound, loops=-1 if self.loop_active else 0)
        self.play_offset_samples = self.loop_start_sample
        self.play_start_time = time.monotonic()
        self.redraw_waveform()


    def exit_loop(self, force_slip: bool = False):
        if not self.loop_active or self.processed_samples is None:
            return
        self.loop_active = False
        self.exit_loop_btn.config(bg="#444452", fg="white")
        if self.slip_mode or force_slip:
            elapsed = int((time.monotonic() - self.slip_anchor_time) * SAMPLE_RATE)
            cur_sample = (self.slip_anchor_sample + elapsed) % len(self.processed_samples)
        else:
            cur_sample = self._current_sample_index()
        self.seek_to_ratio(cur_sample / float(len(self.processed_samples)))
        self.redraw_waveform()


    def _compute_rgb_waveform(self, samples: np.ndarray, bins: int = 210):
        if samples is None or len(samples) == 0:
            return None, None
        mono = samples.mean(axis=1)
        k_low = np.ones(min(40, len(mono)), dtype=np.float32) / min(40, len(mono))
        low = np.convolve(mono, k_low, mode="same")
        high = np.diff(mono, prepend=0)
        mid = mono - low

        bins = min(bins, len(mono))
        chunk_size = max(1, len(mono) // bins)
        n = chunk_size * bins
        peaks = np.abs(mono[:n]).reshape(bins, chunk_size).max(axis=1)
        max_val = np.max(peaks)
        peaks = peaks / max_val if max_val > 0 else peaks

        low_e = np.mean(np.abs(low[:n]).reshape(bins, chunk_size), axis=1)
        mid_e = np.mean(np.abs(mid[:n]).reshape(bins, chunk_size), axis=1)
        high_e = np.mean(np.abs(high[:n]).reshape(bins, chunk_size), axis=1) * 1.4

        colors = []
        for i in range(bins):
            tot = low_e[i] + mid_e[i] + high_e[i] + 1e-5
            r = int(min(255, (low_e[i] / tot) * 390))
            g = int(min(255, (mid_e[i] / tot) * 360))
            b = int(min(255, (high_e[i] / tot) * 420))
            colors.append(f"#{r:02x}{g:02x}{b:02x}")
        return peaks, colors

