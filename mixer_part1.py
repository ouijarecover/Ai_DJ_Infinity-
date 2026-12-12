from common import *
from deck import DJDeck
from sampler import SynthSampler, LiveLeadSynth

class DJMixerAppPart1:
    def __init__(self, root):
        self.root = root
        self.root.title("PyDJ ULTRA-ULTRA SINGULARITY v11.0 — AI-Mix, 4-Deck, Synth Arp & Lightshow")
        self.current_theme_name = "CYBERPUNK"
        self.root.configure(bg="#121216")
        self.root.geometry(f"{min(1190, root.winfo_screenwidth())}x{min(855, root.winfo_screenheight())}")

        self.sampler = SynthSampler(base_channel=6)
        self.lead_synth = LiveLeadSynth(base_channel=20)
        self.master_volume = 1.0
        self.scratch_curve = False
        self.auto_eq_xfade = False
        self.split_cue_enabled = False
        self.mic_duck_active = False
        self.auto_gain_enabled = True
        self.master_limiter_enabled = True
        self.stereo_wide_enabled = False
        self.sub_enhance_enabled = False
        self.harmonic_filter_active = False
        self.crate_sort_mode = "DEFAULT"
        self.all_playlist_paths = []
        self.filtered_paths = []
        self.playlist_cursor = 0
        self.continuous_automix = False
        self.logged_tracks = set()
        self.session_tracklist = []

        # MIDI Hardware Input
        self.midi_in = None
        self.midi_status_text = "MIDI: NONE"
        self._init_midi()

        # Active Deck Layer View
        self.left_active_layer = "A"
        self.right_active_layer = "B"

        # Tap-Tempo
        self.tap_times = []
        self.tap_bpm = None

        # 4-Track 16-Step Drum Sequencer
        self.seq_running = False
        self.seq_step = 0
        self.seq_last_step_time = 0.0
        self.seq_swing = 0.0
        self.seq_volume = 0.75
        self.seq_kick_chan = pygame.mixer.Channel(14)
        self.seq_snare_chan = pygame.mixer.Channel(15)
        self.seq_hat_chan = pygame.mixer.Channel(16)
        self.seq_clap_chan = pygame.mixer.Channel(17)
        self.drum_patterns = {
            "KICK": [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            "SNRE": [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            "HHAT": [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
            "CLAP": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
        }
        self.drum_btns = {"KICK": [], "SNRE": [], "HHAT": [], "CLAP": []}

        # XY FX Pad & Lightshow state
        self.xy_x = 0.5
        self.xy_y = 0.0
        self.light_strobe = False
        self.light_phase = 0

        # Recorder & Auto-Mix
        self.is_recording = False
        self.rec_start_time = 0.0
        self.recorded_chunks = []
        self.last_rec_tick = time.monotonic()
        self.automix_active = False
        self.automix_direction = 1

        # --- TOP BAR ---
        self.top_bar = tk.Frame(root, bg="#121216")
        self.top_bar.pack(fill="x", padx=10, pady=3)

        self.title_lbl = tk.Label(self.top_bar, text=" PyDJ ULTRA-ULTRA v11.0", font=("Arial", 11, "bold"), fg="white", bg="#121216")
        self.title_lbl.pack(side="left")

        self.theme_btn = tk.Button(self.top_bar, text=" THEME", bg="#2b2b36", fg="#ffcc00", font=("Arial", 7, "bold"),
                                   padx=4, pady=2, command=self.cycle_theme)
        self.theme_btn.pack(side="left", padx=4)

        self.aimix_btn = tk.Button(self.top_bar, text=" AI-MIX", bg="#6f42c1", fg="white", font=("Arial", 7, "bold"),
                                   padx=6, pady=2, command=self.trigger_smart_ai_mix)
        self.aimix_btn.pack(side="left", padx=2)

        self.rec_btn = tk.Button(self.top_bar, text=" REC", bg="#33333d", fg="white", font=("Arial", 7, "bold"),
                                 padx=5, pady=2, command=self.toggle_recording)
        self.rec_btn.pack(side="right", padx=(3, 0))

        self.duck_btn = tk.Button(self.top_bar, text=" DUCK", bg="#2b2b36", fg="#ff6666", font=("Arial", 7, "bold"),
                                  padx=5, pady=2)
        self.duck_btn.pack(side="right", padx=(3, 0))
        self.duck_btn.bind("<ButtonPress-1>", lambda e: self.set_mic_duck(True))
        self.duck_btn.bind("<ButtonRelease-1>", lambda e: self.set_mic_duck(False))

        self.cont_btn = tk.Button(self.top_bar, text=" CONT", bg="#2b2b36", fg="#ffcc00", font=("Arial", 7, "bold"),
                                  padx=5, pady=2, command=self.toggle_continuous_dj)
        self.cont_btn.pack(side="right", padx=(3, 0))

        self.automix_btn = tk.Button(self.top_bar, text=" FADE", bg="#2b2b36", fg="#00d4ff", font=("Arial", 7, "bold"),
                                     padx=5, pady=2, command=self.toggle_automix)
        self.automix_btn.pack(side="right", padx=(3, 0))

        self.tap_btn = tk.Button(self.top_bar, text=" TAP", bg="#2b2b36", fg="#00ff88", font=("Arial", 7, "bold"),
                                 padx=5, pady=2, command=self.handle_tap_tempo)
        self.tap_btn.pack(side="right", padx=(3, 0))

        self.clip_lbl = tk.Label(self.top_bar, text="-6dB", fg="#00ff88", bg="#0d0d11", font=("Consolas", 7, "bold"), padx=3)
        self.clip_lbl.pack(side="right", padx=2)

        self.spec_bars = 16
        self.spec_canvas = tk.Canvas(self.top_bar, width=90, height=22, bg="#0d0d11", highlightthickness=1, highlightbackground="#33333d")
        self.spec_canvas.pack(side="right", padx=3)

        tk.Label(self.top_bar, text="MST:", fg="#aaaaaa", bg="#121216", font=("Arial", 7, "bold")).pack(side="right", padx=(2, 1))
        self.master_slider = tk.Scale(self.top_bar, from_=0, to=100, orient="horizontal", command=self.on_master_change,
                                      bg="#121216", fg="white", highlightthickness=0, troughcolor="#1e1e24",
                                      sliderlength=14, width=10, length=50, showvalue=False)
        self.master_slider.set(100)
        self.master_slider.pack(side="right")

        # --- TABBED PERFORMANCE & STUDIO RACK ---
        self.rack_wrapper = tk.Frame(root, bg="#1e1e24", bd=2, relief="ridge", padx=5, pady=3)
        self.rack_wrapper.pack(fill="x", padx=10, pady=(0, 3))

        tab_bar = tk.Frame(self.rack_wrapper, bg="#14141a")
        tab_bar.pack(fill="x", pady=(0, 3))

        self.tab_frames = {}
        self.tab_buttons = {}
        tabs_def = [
            ("SAMPLER", " 8-PAD SAMPLER"),
            ("DRUMS", " 16-STEP DRUMS"),
            ("SYNTH", " SYNTH & ARP"),
            ("XYPAD", " XY TOUCH FX"),
            ("LIGHTS", " CLUB LIGHTS"),
            ("STAGE", " STAGE MODE"),
            ("STUDIO", " MASTER & SNAPSHOT"),
            ("HELP", "Help")
        ]
        for key, label in tabs_def:
            btn = tk.Button(tab_bar, text=label, font=("Arial", 7, "bold"), bg="#2b2b36", fg="#cccccc",
                            pady=2, command=self.open_help if key == "HELP" else lambda k=key: self.switch_rack_tab(k))
            btn.pack(side="left", expand=True, fill="x", padx=1)
            self.tab_buttons[key] = btn
            frame = tk.Frame(self.rack_wrapper, bg="#1e1e24", height=64)
            frame.pack_propagate(False)
            self.tab_frames[key] = frame

        self._build_sampler_tab(self.tab_frames["SAMPLER"])
        self._build_drums_tab(self.tab_frames["DRUMS"])
        self._build_synth_tab(self.tab_frames["SYNTH"])
        self._build_xypad_tab(self.tab_frames["XYPAD"])
        self._build_lights_tab(self.tab_frames["LIGHTS"])
        self._build_stage_tab(self.tab_frames["STAGE"])
        self._build_studio_tab(self.tab_frames["STUDIO"])

        self.switch_rack_tab("SAMPLER")

        # --- CENTRAL DUAL-WAVEFORM BEAT-ALIGNMENT ZOOM VIEW ---
        zoom_frame = tk.Frame(root, bg="#14141a", bd=1, relief="sunken", padx=6, pady=1)
        zoom_frame.pack(fill="x", padx=10, pady=(0, 2))
        tk.Label(zoom_frame, text="BEAT-ALIGN", fg="#777788", bg="#14141a", font=("Arial", 6, "bold")).pack(side="left", padx=(0, 4))
        self.zoom_canvas = tk.Canvas(zoom_frame, height=24, bg="#0b0b0f", highlightthickness=0)
        self.zoom_canvas.pack(side="right", expand=True, fill="x")

        # --- 4-DECK LAYER SELECTORS + DECKS ---
        layer_bar = tk.Frame(root, bg="#121216")
        layer_bar.pack(fill="x", padx=10)

        left_sw = tk.Frame(layer_bar, bg="#121216")
        left_sw.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.btn_sel_a = tk.Button(left_sw, text="DECK A (MAIN)", bg="#00d4ff", fg="black", font=("Arial", 7, "bold"),
                                   command=lambda: self.switch_deck_layer("LEFT", "A"))
        self.btn_sel_a.pack(side="left", expand=True, fill="x", padx=(0, 1))
        self.btn_sel_c = tk.Button(left_sw, text="DECK C (SUB)", bg="#2b2b36", fg="#00d4ff", font=("Arial", 7, "bold"),
                                   command=lambda: self.switch_deck_layer("LEFT", "C"))
        self.btn_sel_c.pack(side="right", expand=True, fill="x", padx=(1, 0))

        right_sw = tk.Frame(layer_bar, bg="#121216")
        right_sw.pack(side="right", expand=True, fill="x", padx=(6, 0))
        self.btn_sel_b = tk.Button(right_sw, text="DECK B (MAIN)", bg="#ff4d94", fg="black", font=("Arial", 7, "bold"),
                                   command=lambda: self.switch_deck_layer("RIGHT", "B"))
        self.btn_sel_b.pack(side="left", expand=True, fill="x", padx=(0, 1))
        self.btn_sel_d = tk.Button(right_sw, text="DECK D (SUB)", bg="#2b2b36", fg="#ff4d94", font=("Arial", 7, "bold"),
                                   command=lambda: self.switch_deck_layer("RIGHT", "D"))
        self.btn_sel_d.pack(side="right", expand=True, fill="x", padx=(1, 0))

        decks_container = tk.Frame(root, bg="#121216")
        decks_container.pack(expand=True, fill="both", padx=6)

        self.left_slot = tk.Frame(decks_container, bg="#121216")
        self.left_slot.pack(side="left", expand=True, fill="both", padx=3)

        self.right_slot = tk.Frame(decks_container, bg="#121216")
        self.right_slot.pack(side="right", expand=True, fill="both", padx=3)

        self.deck_a = DJDeck(self.left_slot, 0, "DECK A", "#00d4ff", self.update_mix, self.sync_decks, self.log_played_track, self.receive_grabbed_loop)
        self.deck_c = DJDeck(self.left_slot, 2, "DECK C", "#00ff88", self.update_mix, self.sync_decks, self.log_played_track, self.receive_grabbed_loop)

        self.deck_b = DJDeck(self.right_slot, 1, "DECK B", "#ff4d94", self.update_mix, self.sync_decks, self.log_played_track, self.receive_grabbed_loop)
        self.deck_d = DJDeck(self.right_slot, 3, "DECK D", "#ffcc00", self.update_mix, self.sync_decks, self.log_played_track, self.receive_grabbed_loop)

        self.deck_a.frame.pack(expand=True, fill="both")
        self.deck_b.frame.pack(expand=True, fill="both")

        # --- CROSSFADER + PHASE METER + AUTO-EQ + SPLIT-CUE ---
        xfader_frame = tk.Frame(root, bg="#1e1e24", bd=2, relief="ridge", padx=10, pady=2)
        xfader_frame.pack(fill="x", padx=10, pady=3)

        lbl_frame = tk.Frame(xfader_frame, bg="#1e1e24")
        lbl_frame.pack(fill="x")
        tk.Label(lbl_frame, text="DECK A / C", fg="#00d4ff", bg="#1e1e24", font=("Arial", 8, "bold")).pack(side="left")

        mid_xf = tk.Frame(lbl_frame, bg="#1e1e24")
        mid_xf.pack(side="left", expand=True)
        self.curve_btn = tk.Button(mid_xf, text="CURVE: SMOOTH", bg="#2b2b36", fg="#ffcc00",
                                   font=("Arial", 7, "bold"), command=self.toggle_xfader_curve)
        self.curve_btn.pack(side="left", padx=3)
        self.autoeq_btn = tk.Button(mid_xf, text="AUTO-EQ: OFF", bg="#2b2b36", fg="#cccccc",
                                    font=("Arial", 7, "bold"), command=self.toggle_auto_eq_xfade)
        self.autoeq_btn.pack(side="left", padx=3)
        self.splitcue_btn = tk.Button(mid_xf, text=" SPLIT-CUE: OFF", bg="#2b2b36", fg="#00d4ff",
                                      font=("Arial", 7, "bold"), command=self.toggle_split_cue)
        self.splitcue_btn.pack(side="left", padx=3)

        self.phase_canvas = tk.Canvas(mid_xf, width=130, height=14, bg="#101014", highlightthickness=1, highlightbackground="#33333d")
        self.phase_canvas.pack(side="left", padx=5)

        tk.Label(lbl_frame, text="DECK B / D", fg="#ff4d94", bg="#1e1e24", font=("Arial", 8, "bold")).pack(side="right")

        self.crossfader = tk.Scale(xfader_frame, from_=-100, to=100, orient="horizontal", command=self.update_mix,
                                   bg="#1e1e24", fg="white", highlightthickness=0, troughcolor="#121216",
                                   sliderlength=45, width=16, showvalue=False)
        self.crossfader.set(0)
        self.crossfader.pack(fill="x", pady=1)

        # --- CRATE / PLAYLIST QUEUE + SEARCH + SORT + HARMONIC MATCH ---
        crate_frame = tk.Frame(root, bg="#18181d", bd=2, relief="ridge", padx=8, pady=3)
        crate_frame.pack(fill="x", padx=10, pady=(0, 5))

        crate_ctrl = tk.Frame(crate_frame, bg="#18181d")
        crate_ctrl.pack(side="left", fill="y", padx=(0, 6))
        tk.Label(crate_ctrl, text=" DJ CRATE", fg="white", bg="#18181d", font=("Arial", 7, "bold")).pack(anchor="w")

        file_row = tk.Frame(crate_ctrl, bg="#18181d")
        file_row.pack(fill="x", pady=1)
        tk.Button(file_row, text="+ Tracks", bg="#33333d", fg="white", font=("Arial", 6, "bold"),
                  command=self.add_to_playlist).pack(side="left", expand=True, fill="x", padx=(0, 1))
        tk.Button(file_row, text="Save", bg="#2b2b36", fg="#00ff88", font=("Arial", 6, "bold"),
                  command=self.save_crate_json).pack(side="left", padx=1)
        tk.Button(file_row, text="Open", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                  command=self.load_crate_json).pack(side="right")

        load_to_row = tk.Frame(crate_ctrl, bg="#18181d")
        load_to_row.pack(fill="x")
        tk.Button(load_to_row, text="→ L (A/C)", bg="#00d4ff", fg="black", font=("Arial", 6, "bold"),
                  command=lambda: self.load_selected_to_deck(self.get_visible_left_deck())).pack(side="left", expand=True, fill="x", padx=(0, 1))
        tk.Button(load_to_row, text="→ R (B/D)", bg="#ff4d94", fg="black", font=("Arial", 6, "bold"),
                  command=lambda: self.load_selected_to_deck(self.get_visible_right_deck())).pack(side="right", expand=True, fill="x", padx=(1, 0))

        list_col = tk.Frame(crate_frame, bg="#18181d")
        list_col.pack(side="right", expand=True, fill="both")

        search_row = tk.Frame(list_col, bg="#18181d")
        search_row.pack(fill="x", pady=(0, 2))
        tk.Label(search_row, text="Search", fg="#888899", bg="#18181d", font=("Arial", 7)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._refresh_playlist_view())
        tk.Entry(search_row, textvariable=self.search_var, bg="#101014", fg="white",
                 insertbackground="white", font=("Arial", 7), relief="flat").pack(side="left", expand=True, fill="x", padx=2)

        self.sort_btn = tk.Button(search_row, text="SORT: DEF", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                                  command=self.cycle_crate_sort)
        self.sort_btn.pack(side="right", padx=(2, 0))

        self.match_btn = tk.Button(search_row, text="✨ KEY MATCH", bg="#2b2b36", fg="#00ff88", font=("Arial", 6, "bold"),
                                   command=self.toggle_harmonic_filter)
        self.match_btn.pack(side="right", padx=(2, 0))

        self.playlist_box = tk.Listbox(list_col, height=3, bg="#101014", fg="#dddddd",
                                       selectbackground="#6f42c1", font=("Arial", 8), highlightthickness=0)
        self.playlist_box.pack(expand=True, fill="both")
        self.playlist_box.bind("<Double-Button-1>", self._on_crate_double_click)

        self._bind_keyboard_shortcuts()
        self.update_mix()
        self.root.after(50, self._ui_loop)


    def trigger_smart_ai_mix(self):
        """Picks the best harmonically compatible track from Crate, loads into idle deck, BPM-syncs, and fades."""
        if not self.all_playlist_paths:
            return
        active_deck = self.get_visible_left_deck() if self.crossfader.get() <= 0 else self.get_visible_right_deck()
        idle_deck = self.get_visible_right_deck() if active_deck.title[-1] in "ACEG" else self.get_visible_left_deck()

        db = load_cue_database()
        ref_key = active_deck.camelot_key
        ref_bpm = active_deck.effective_bpm

        best_path = None
        best_score = -999.0
        for p in self.all_playlist_paths:
            if p == active_deck.current_filepath:
                continue
            info = db.get(os.path.abspath(p), db.get(os.path.basename(p), {}))
            score = 0.0
            if are_keys_compatible(ref_key, info.get("key", "--")):
                score += 50.0
            t_bpm = info.get("bpm", ref_bpm)
            score -= abs(t_bpm - ref_bpm)
            score -= 3 * abs(info.get("energy", active_deck.energy_level) - active_deck.energy_level)
            if score > best_score:
                best_score = score
                best_path = p

        if not best_path:
            best_path = self.all_playlist_paths[(self.playlist_cursor + 1) % len(self.all_playlist_paths)]

        self.aimix_btn.config(bg="#00ff88", fg="black")
        idle_deck.load_from_path(best_path, auto_play=True)
        self._wait_mix_ready(idle_deck, active_deck)
        self.root.after(4500, lambda: self.aimix_btn.config(bg="#6f42c1", fg="white"))


    def cycle_theme(self):
        names = list(THEMES.keys())
        nxt = names[(names.index(self.current_theme_name) + 1) % len(names)]
        self.current_theme_name = nxt
        t = THEMES[nxt]
        self.root.configure(bg=t["bg"])
        self.top_bar.configure(bg=t["bg"])
        self.title_lbl.configure(bg=t["bg"], fg=t["a"])
        self.rack_wrapper.configure(bg=t["panel"])
        for d in self.all_decks():
            d.frame.configure(bg=t["panel"])


    def _init_midi(self):
        if not MIDI_AVAILABLE:
            return
        try:
            pygame.midi.init()
            for dev_id in range(pygame.midi.get_count()):
                info = pygame.midi.get_device_info(dev_id)
                if info and info[2] == 1:
                    self.midi_in = pygame.midi.Input(dev_id)
                    dev_name = info[1].decode("utf-8", errors="ignore")[:18]
                    self.midi_status_text = f" MIDI: {dev_name}"
                    break
        except Exception:
            self.midi_in = None


    def _poll_midi_events(self):
        if not self.midi_in:
            return
        try:
            while self.midi_in.poll():
                events = self.midi_in.read(16)
                for ev in events:
                    status, d1, d2, _ = ev[0]
                    cmd = status & 0xF0
                    if cmd == 0xB0:
                        val_norm = d2 / 127.0
                        if d1 in (8, 10, 64):
                            self.crossfader.set(int((val_norm * 200) - 100))
                        elif d1 in (1, 7):
                            self.get_visible_left_deck().vol_slider.set(int(val_norm * 100))
                        elif d1 in (2, 11):
                            self.get_visible_right_deck().vol_slider.set(int(val_norm * 100))
                    elif cmd == 0x90 and d2 > 0:
                        if d1 in (11, 36):
                            self.get_visible_left_deck().play_pause()
                        elif d1 in (12, 37):
                            self.get_visible_right_deck().play_pause()
                        elif 48 <= d1 <= 55:
                            self.sampler.play_idx(d1 - 48, self.master_volume)
        except Exception:
            pass


    def receive_grabbed_loop(self, label: str, wave_arr: np.ndarray):
        slot = self.sampler.next_grab_slot
        self.sampler.assign_wave_to_pad(slot, label, wave_arr)
        self.pad_buttons[slot].config(text=label, bg="#ff4d94", fg="black")
        self.sampler.next_grab_slot = 4 + ((slot - 4 + 1) % 4)
        self.switch_rack_tab("SAMPLER")


    def get_visible_left_deck(self) -> DJDeck:
        return self.deck_a if self.left_active_layer == "A" else self.deck_c


    def get_visible_right_deck(self) -> DJDeck:
        return self.deck_b if self.right_active_layer == "B" else self.deck_d


    def switch_deck_layer(self, side: str, layer: str):
        if side == "LEFT":
            self.left_active_layer = layer
            self.deck_a.frame.pack_forget()
            self.deck_c.frame.pack_forget()
            if layer == "A":
                self.deck_a.frame.pack(expand=True, fill="both")
                self.btn_sel_a.config(bg="#00d4ff", fg="black")
                self.btn_sel_c.config(bg="#2b2b36", fg="#00d4ff")
            else:
                self.deck_c.frame.pack(expand=True, fill="both")
                self.btn_sel_c.config(bg="#00ff88", fg="black")
                self.btn_sel_a.config(bg="#2b2b36", fg="#00d4ff")
        else:
            self.right_active_layer = layer
            self.deck_b.frame.pack_forget()
            self.deck_d.frame.pack_forget()
            if layer == "B":
                self.deck_b.frame.pack(expand=True, fill="both")
                self.btn_sel_b.config(bg="#ff4d94", fg="black")
                self.btn_sel_d.config(bg="#2b2b36", fg="#ff4d94")
            else:
                self.deck_d.frame.pack(expand=True, fill="both")
                self.btn_sel_d.config(bg="#ffcc00", fg="black")
                self.btn_sel_b.config(bg="#2b2b36", fg="#ff4d94")


    def switch_rack_tab(self, tab_key: str):
        for k, f in self.tab_frames.items():
            f.pack_forget()
            self.tab_buttons[k].config(bg="#2b2b36", fg="#cccccc")
        self.tab_frames[tab_key].pack(fill="x")
        self.tab_buttons[tab_key].config(bg="#6f42c1", fg="white")


    def _build_sampler_tab(self, parent):
        self.pad_buttons = []
        grid = tk.Frame(parent, bg="#1e1e24")
        grid.pack(expand=True, fill="both")

        tk.Button(grid, text="\nNOISE", bg="#008080", fg="white", font=("Arial", 7, "bold"),
                  command=lambda: self.sampler.trigger_noise_sweep(self.master_volume)).pack(side="left", fill="y", padx=(0, 3))

        for idx in range(8):
            cell = tk.Frame(grid, bg="#1e1e24")
            cell.pack(side="left", expand=True, fill="both", padx=1)
            btn = tk.Button(cell, text=self.sampler.pad_names[idx], bg="#6f42c1" if idx < 4 else "#3b3b4d",
                            fg="white", font=("Arial", 7, "bold"),
                            command=lambda i=idx: self.sampler.play_idx(i, self.master_volume))
            btn.pack(expand=True, fill="both")
            self.pad_buttons.append(btn)
            if idx >= 4:
                tk.Button(cell, text="+ Load", bg="#252530", fg="#00d4ff", font=("Arial", 6),
                          command=lambda i=idx: self._assign_custom_pad(i)).pack(fill="x")


    def _assign_custom_pad(self, idx: int):
        path = filedialog.askopenfilename(title="Load Sample into Pad", filetypes=(("Audio", "*.wav *.mp3 *.ogg"),))
        if path:
            lbl = self.sampler.load_custom_pad(idx, path)
            self.pad_buttons[idx].config(text=lbl, bg="#008080")


    def _build_drums_tab(self, parent):
        left = tk.Frame(parent, bg="#1e1e24")
        left.pack(side="left", fill="y", padx=(0, 6))
        self.seq_btn = tk.Button(left, text="▶ DRUMS OFF", bg="#2b2b36", fg="#00ff88", font=("Arial", 7, "bold"),
                                 command=self.toggle_drum_seq)
        self.seq_btn.pack(fill="x", pady=(0, 2))

        preset_row = tk.Frame(left, bg="#1e1e24")
        preset_row.pack(fill="x")
        for pname in ("HOUSE", "TECHNO", "HIPHOP", "AFRO", "D&B", "CLR"):
            tk.Button(preset_row, text=pname, bg="#33333d", fg="white", font=("Arial", 6, "bold"),
                      command=lambda p=pname: self.apply_drum_preset(p)).pack(side="left", padx=1)

        grid_frame = tk.Frame(parent, bg="#14141a", padx=4, pady=1)
        grid_frame.pack(side="left", expand=True, fill="both")
        for track_name in ("KICK", "SNRE", "HHAT", "CLAP"):
            r_frame = tk.Frame(grid_frame, bg="#14141a")
            r_frame.pack(fill="x")
            tk.Label(r_frame, text=track_name, width=4, fg="#888899", bg="#14141a", font=("Arial", 6, "bold")).pack(side="left")
            for step_i in range(16):
                active = self.drum_patterns[track_name][step_i]
                pad_x = (3, 1) if step_i % 4 == 0 and step_i > 0 else 1
                b = tk.Button(r_frame, text="", width=1, height=1,
                              bg="#00ff88" if active else "#2a2a35", bd=0,
                              command=lambda t=track_name, s=step_i: self.toggle_drum_step(t, s))
                b.pack(side="left", padx=pad_x, pady=0)
                self.drum_btns[track_name].append(b)

        groove_box = tk.Frame(parent, bg="#1e1e24", padx=4)
        groove_box.pack(side="right", fill="y")
        tk.Label(groove_box, text="SWING", fg="#aaaaaa", bg="#1e1e24", font=("Arial", 6, "bold")).pack()
        self.swing_slider = tk.Scale(groove_box, from_=0, to=45, orient="horizontal",
                                     command=lambda v: setattr(self, "seq_swing", float(v) / 100.0),
                                     bg="#1e1e24", fg="white", highlightthickness=0, troughcolor="#121216",
                                     sliderlength=12, width=8, length=65, showvalue=False)
        self.swing_slider.set(0)
        self.swing_slider.pack()


    def _build_synth_tab(self, parent):
        ctrl = tk.Frame(parent, bg="#1e1e24")
        ctrl.pack(side="left", fill="y", padx=(0, 6))

        w_row = tk.Frame(ctrl, bg="#1e1e24")
        w_row.pack(fill="x", pady=1)
        self.synth_wave_btn = tk.Button(w_row, text="WAVE: SAW", bg="#00d4ff", fg="black", font=("Arial", 6, "bold"),
                                        command=self._cycle_synth_wave)
        self.synth_wave_btn.pack(side="left", padx=1)
        self.arp_btn = tk.Button(w_row, text="ARP: OFF", bg="#2b2b36", fg="#ffcc00", font=("Arial", 6, "bold"),
                                 command=self._toggle_synth_arp)
        self.arp_btn.pack(side="left", padx=1)
        self.synth_oct_lbl = tk.Label(w_row, text="O4", fg="white", bg="#1e1e24", font=("Arial", 6, "bold"))
        self.synth_oct_lbl.pack(side="left", padx=2)
        tk.Button(w_row, text="-", bg="#33333d", fg="white", font=("Arial", 6, "bold"),
                  command=lambda: self._shift_synth_oct(-1)).pack(side="left", padx=1)
        tk.Button(w_row, text="+", bg="#33333d", fg="white", font=("Arial", 6, "bold"),
                  command=lambda: self._shift_synth_oct(1)).pack(side="left", padx=1)

        c_row = tk.Frame(ctrl, bg="#1e1e24")
        c_row.pack(fill="x")
        tk.Label(c_row, text="CUTOFF:", fg="#aaaaaa", bg="#1e1e24", font=("Arial", 6, "bold")).pack(side="left")
        s = tk.Scale(c_row, from_=0.1, to=1.0, resolution=0.05, orient="horizontal",
                     command=lambda v: setattr(self.lead_synth, "cutoff", float(v)),
                     bg="#1e1e24", fg="white", highlightthickness=0, troughcolor="#121216",
                     sliderlength=12, width=8, length=80, showvalue=False)
        s.set(0.7)
        s.pack(side="left")

        keys_frame = tk.Frame(parent, bg="#14141a", padx=4, pady=2)
        keys_frame.pack(side="right", expand=True, fill="both")
        for idx, n_name in enumerate(self.lead_synth.note_names):
            tk.Button(keys_frame, text=f" {n_name}", bg="#2b2b36", fg="#00ff88", font=("Arial", 8, "bold"),
                      command=lambda i=idx: self.lead_synth.trigger_key(i, self.master_volume)).pack(side="left", expand=True, fill="both", padx=2)


    def _toggle_synth_arp(self):
        self.lead_synth.arp_enabled = not self.lead_synth.arp_enabled
        self.arp_btn.config(text="ARP: ON" if self.lead_synth.arp_enabled else "ARP: OFF",
                            bg="#00ff88" if self.lead_synth.arp_enabled else "#2b2b36",
                            fg="black" if self.lead_synth.arp_enabled else "#ffcc00")


    def _cycle_synth_wave(self):
        waves = ["SAW", "SQUARE", "SUB", "ACID"]
        nxt = waves[(waves.index(self.lead_synth.waveform) + 1) % len(waves)]
        self.lead_synth.waveform = nxt
        self.synth_wave_btn.config(text=f"WAVE: {nxt}")


    def _shift_synth_oct(self, delta: int):
        self.lead_synth.octave = max(2, min(6, self.lead_synth.octave + delta))
        self.synth_oct_lbl.config(text=f"O{self.lead_synth.octave}")


    def _build_lights_tab(self, parent):
        """Real-Time Beat-Synced DMX / Club Lightshow Simulator"""
        ctrl = tk.Frame(parent, bg="#1e1e24")
        ctrl.pack(side="left", fill="y", padx=(0, 6))
        tk.Label(ctrl, text=" DMX CLUB RIG", fg="#00d4ff", bg="#1e1e24", font=("Arial", 7, "bold")).pack(anchor="w")
        self.strobe_btn = tk.Button(ctrl, text="⚡ STROBE: OFF", bg="#2b2b36", fg="white", font=("Arial", 7, "bold"),
                                    command=self._toggle_strobe)
        self.strobe_btn.pack(fill="x", pady=2)

        self.light_canvas = tk.Canvas(parent, bg="#08080c", height=56, highlightthickness=1, highlightbackground="#33333d")
        self.light_canvas.pack(side="right", expand=True, fill="both")


    def _toggle_strobe(self):
        self.light_strobe = not self.light_strobe
        self.strobe_btn.config(text="⚡ STROBE: ON" if self.light_strobe else "⚡ STROBE: OFF",
                               bg="#ffffff" if self.light_strobe else "#2b2b36",
                               fg="black" if self.light_strobe else "white")


    def _update_club_lightshow(self):
        if not hasattr(self, "light_canvas"):
            return
        self.light_canvas.delete("all")
        w = max(40, self.light_canvas.winfo_width())
        h = 56
        self.light_phase = (self.light_phase + 1) % 32

        energy = 0.0
        for d in self.all_decks():
            if d.is_playing and not d.is_paused and d.processed_samples is not None:
                idx = d._current_sample_index()
                seg = d.processed_samples[idx:min(len(d.processed_samples), idx + 512)]
                if len(seg) > 0:
                    energy = max(energy, float(np.sqrt(np.mean((seg / 32768.0) ** 2))) * 3.0)

        if self.light_strobe and (self.light_phase % 16 == 0):
            self.light_canvas.create_rectangle(0, 0, w, h, fill="#454550", outline="")
            return

        palette = ["#00d4ff", "#ff4d94", "#00ff88", "#ffcc00", "#b366ff", "#ff3355", "#00ffff", "#ff8800"]
        heads = 8
        step_w = w / float(heads)
        for i in range(heads):
            cx = int((i + 0.5) * step_w)
            sway = int(math.sin((self.light_phase * 0.25) + i) * (step_w * 0.65))
            col = palette[(i + (self.light_phase // 4)) % len(palette)]
            beam_w = max(8, int(14 + energy * 28))
            if energy > 0.05 or self.seq_running:
                self.light_canvas.create_polygon(
                    cx, 4, cx + sway - beam_w, h, cx + sway + beam_w, h,
                    fill=col, outline=""
                )
            self.light_canvas.create_oval(cx - 5, 2, cx + 5, 10, fill=col, outline="white")


    def _build_xypad_tab(self, parent):
        info = tk.Frame(parent, bg="#1e1e24")
        info.pack(side="left", fill="y", padx=(0, 8))
        tk.Label(info, text=" LIVE XY FILTER & FX PAD", fg="#00d4ff", bg="#1e1e24", font=("Arial", 8, "bold")).pack(anchor="w")
        self.xy_status = tk.Label(info, text="X: Filter Neutral | Y: Dry", fg="#cccccc", bg="#1e1e24", font=("Arial", 7))
        self.xy_status.pack(anchor="w")
        tk.Button(info, text="Center / Reset XY", bg="#33333d", fg="white", font=("Arial", 6, "bold"),
                  command=self._reset_xy_pad).pack(anchor="w", pady=2)

        self.xy_canvas = tk.Canvas(parent, bg="#0d0d12", height=56, highlightthickness=1, highlightbackground="#6f42c1", cursor="")
        self.xy_canvas.pack(side="right", expand=True, fill="both")
        self.xy_canvas.bind("<B1-Motion>", self._on_xy_drag)
        self.xy_canvas.bind("<Button-1>", self._on_xy_drag)
        self.xy_canvas.bind("<ButtonRelease-1>", self._on_xy_release)


    def _on_xy_drag(self, event):
        w = max(1, self.xy_canvas.winfo_width())
        h = max(1, self.xy_canvas.winfo_height())
        self.xy_x = max(0.0, min(1.0, event.x / float(w)))
        self.xy_y = max(0.0, min(1.0, 1.0 - (event.y / float(h))))
        self.xy_canvas.delete("all")
        self.xy_canvas.create_line(w // 2, 0, w // 2, h, fill="#242430")
        self.xy_canvas.create_line(0, h // 2, w, h // 2, fill="#242430")
        cx, cy = int(self.xy_x * w), int((1.0 - self.xy_y) * h)
        self.xy_canvas.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill="#ff4d94", outline="#00d4ff", width=2)
        flt_val = round((self.xy_x - 0.5) * 2.0, 2)
        self.xy_status.config(text=f"Filter: {flt_val:+.2f} | FX Intensity: {int(self.xy_y*100)}%")


    def _on_xy_release(self, event):
        flt_val = round((self.xy_x - 0.5) * 2.0, 1)
        for deck in (self.get_visible_left_deck(), self.get_visible_right_deck()):
            if deck.is_playing:
                deck.filter_slider.set(flt_val)
                deck.apply_dsp_async()

