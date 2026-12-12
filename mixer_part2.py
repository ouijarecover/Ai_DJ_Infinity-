from pathlib import Path
from tkinter import ttk

from common import *
from deck import DJDeck
from sampler import SynthSampler, LiveLeadSynth

class DJMixerAppPart2:
    def _reset_xy_pad(self):
        self.xy_x, self.xy_y = 0.5, 0.0
        self.xy_canvas.delete("all")
        self.xy_status.config(text="X: Filter Neutral | Y: Dry")
        for deck in self.all_decks():
            if deck.raw_samples is not None:
                deck.filter_slider.set(0.0)
                deck.apply_dsp_async()


    def _build_stage_tab(self, parent):
        bar = tk.Frame(parent, bg="#1e1e24")
        bar.pack(expand=True, fill="both")

        tk.Button(bar, text="▶/⏸ LEFT", bg="#00d4ff", fg="black", font=("Arial", 10, "bold"),
                  command=lambda: self.get_visible_left_deck().play_pause()).pack(side="left", expand=True, fill="both", padx=2)
        tk.Button(bar, text=" SYNC L", bg="#008080", fg="white", font=("Arial", 9, "bold"),
                  command=lambda: self.sync_decks(self.get_visible_left_deck())).pack(side="left", expand=True, fill="both", padx=2)

        tk.Button(bar, text="◀ 100% L", bg="#2b2b36", fg="#00d4ff", font=("Arial", 9, "bold"),
                  command=lambda: self.crossfader.set(-100)).pack(side="left", expand=True, fill="both", padx=2)
        tk.Button(bar, text="50 / 50", bg="#2b2b36", fg="white", font=("Arial", 9, "bold"),
                  command=lambda: self.crossfader.set(0)).pack(side="left", expand=True, fill="both", padx=2)
        tk.Button(bar, text="100% R ▶", bg="#2b2b36", fg="#ff4d94", font=("Arial", 9, "bold"),
                  command=lambda: self.crossfader.set(100)).pack(side="left", expand=True, fill="both", padx=2)

        tk.Button(bar, text=" HORN", bg="#6f42c1", fg="white", font=("Arial", 9, "bold"),
                  command=lambda: self.sampler.play_idx(0, self.master_volume)).pack(side="left", expand=True, fill="both", padx=2)
        tk.Button(bar, text=" DROP", bg="#ff8800", fg="black", font=("Arial", 9, "bold"),
                  command=lambda: self.sampler.play_idx(5, self.master_volume)).pack(side="left", expand=True, fill="both", padx=2)

        tk.Button(bar, text=" SYNC R", bg="#b30059", fg="white", font=("Arial", 9, "bold"),
                  command=lambda: self.sync_decks(self.get_visible_right_deck())).pack(side="left", expand=True, fill="both", padx=2)
        tk.Button(bar, text="▶/⏸ RIGHT", bg="#ff4d94", fg="black", font=("Arial", 10, "bold"),
                  command=lambda: self.get_visible_right_deck().play_pause()).pack(side="left", expand=True, fill="both", padx=2)


    def _build_studio_tab(self, parent):
        ctrl = tk.Frame(parent, bg="#1e1e24")
        ctrl.pack(side="left", fill="y", padx=(0, 6))

        r1 = tk.Frame(ctrl, bg="#1e1e24")
        r1.pack(fill="x", pady=1)
        self.autogain_btn = tk.Button(r1, text="AUTO-GAIN: ON", bg="#00ff88", fg="black", font=("Arial", 6, "bold"),
                                      command=self.toggle_auto_gain)
        self.autogain_btn.pack(side="left", padx=1)
        self.limiter_btn = tk.Button(r1, text="LIMITER: ON", bg="#00d4ff", fg="black", font=("Arial", 6, "bold"),
                                     command=self.toggle_limiter)
        self.limiter_btn.pack(side="left", padx=1)

        r2 = tk.Frame(ctrl, bg="#1e1e24")
        r2.pack(fill="x", pady=1)
        self.wide_btn = tk.Button(r2, text="WIDE: OFF", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                  command=self.toggle_stereo_wide)
        self.wide_btn.pack(side="left", padx=1)
        self.sub_btn = tk.Button(r2, text="SUB+: OFF", bg="#2b2b36", fg="#cccccc", font=("Arial", 6, "bold"),
                                 command=self.toggle_sub_enhance)
        self.sub_btn.pack(side="left", padx=1)

        r3 = tk.Frame(ctrl, bg="#1e1e24")
        r3.pack(fill="x", pady=1)
        tk.Button(r3, text=" SAVE SNAPSHOT", bg="#6f42c1", fg="white", font=("Arial", 6, "bold"),
                  command=self.save_session_snapshot).pack(side="left", padx=1)
        tk.Button(r3, text=" LOAD SNAPSHOT", bg="#33333d", fg="#ffcc00", font=("Arial", 6, "bold"),
                  command=self.load_session_snapshot).pack(side="left", padx=1)
        tk.Label(r3, text=self.midi_status_text, fg="#ffcc00", bg="#1e1e24", font=("Arial", 6, "bold")).pack(side="left", padx=3)

        hist_box = tk.Frame(parent, bg="#14141a", padx=4, pady=2)
        hist_box.pack(side="right", expand=True, fill="both")
        tk.Label(hist_box, text=" LIVE SETLIST HISTORY (PyDJ_Setlist.txt):",
                 fg="#aaaaaa", bg="#14141a", font=("Arial", 6, "bold")).pack(anchor="w")
        self.history_list = tk.Listbox(hist_box, height=2, bg="#0d0d11", fg="#00ff88", font=("Consolas", 7), highlightthickness=0)
        self.history_list.pack(expand=True, fill="both")


    def open_help(self):
        window = getattr(self, "_help_window", None)
        if window is not None and window.winfo_exists():
            window.deiconify()
            window.lift()
            return
        window = self._help_window = tk.Toplevel(self.root)
        window.title("PyDJ Help")
        window.geometry(f"{min(740, window.winfo_screenwidth())}x{min(620, window.winfo_screenheight())}")
        tk.Button(window, text="Close", command=window.destroy).pack(side="bottom")
        window.bind("<Escape>", lambda event: window.destroy())
        tabs = ttk.Notebook(window)
        tabs.pack(expand=True, fill="both")
        guide = ttk.Frame(tabs)
        copyright_page = ttk.Frame(tabs)
        tabs.add(guide, text="User Guide")
        tabs.add(copyright_page, text="Copyright")
        ttk.Label(copyright_page, text="(c) Copyright  Ouija Recover.").pack(expand=True)
        txt = scrolledtext.ScrolledText(guide, padx=14, pady=10, bg="#0d0d11", fg="#dddddd", font=("Arial", 11), wrap="word")
        try:
            manual = Path(__file__).with_name("HELP.txt").read_text(encoding="utf-8")
        except OSError as error:
            manual = f"Could not open HELP.txt. Keep it beside main.py.\n{error}"
        txt.insert("1.0", manual)
        txt.config(state="disabled")
        txt.pack(expand=True, fill="both")


    def save_session_snapshot(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=(("PyDJ Snapshot", "*.json"),))
        if not path:
            return
        snap = {
            "playlist": self.all_playlist_paths,
            "drums": self.drum_patterns,
            "decks": {
                k: {"path": d.current_filepath, "cues": d.cue_ratios, "vol": d.vol_slider.get()}
                for k, d in ((d.title[-1], d) for d in self.all_decks())
            }
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=2)


    def load_session_snapshot(self):
        path = filedialog.askopenfilename(filetypes=(("PyDJ Snapshot", "*.json"),))
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                snap = json.load(f)
            self.all_playlist_paths = [p for p in snap.get("playlist", []) if os.path.exists(p)]
            self._refresh_playlist_view()
            if "drums" in snap:
                self.drum_patterns = snap["drums"]
                self.apply_drum_preset("KEEP")
            decks_map = {d.title[-1]: d for d in self.all_decks()}
            for k, info in snap.get("decks", {}).items():
                d = decks_map.get(k)
                if d and info.get("path") and os.path.exists(info["path"]):
                    d.vol_slider.set(info.get("vol", 85))
                    d.load_from_path(info["path"])
        except Exception:
            pass


    def toggle_stereo_wide(self):
        self.stereo_wide_enabled = not self.stereo_wide_enabled
        self.wide_btn.config(text="WIDE: ON" if self.stereo_wide_enabled else "WIDE: OFF",
                             bg="#00ff88" if self.stereo_wide_enabled else "#2b2b36",
                             fg="black" if self.stereo_wide_enabled else "#cccccc")


    def toggle_sub_enhance(self):
        self.sub_enhance_enabled = not self.sub_enhance_enabled
        self.sub_btn.config(text="SUB+: ON" if self.sub_enhance_enabled else "SUB+: OFF",
                            bg="#ff8800" if self.sub_enhance_enabled else "#2b2b36",
                            fg="black" if self.sub_enhance_enabled else "#cccccc")


    def set_mic_duck(self, active: bool):
        self.mic_duck_active = active
        self.duck_btn.config(bg="#ff3355" if active else "#2b2b36", fg="white" if active else "#ff6666")
        self.update_mix()


    def toggle_split_cue(self):
        self.split_cue_enabled = not self.split_cue_enabled
        self.splitcue_btn.config(text=" SPLIT-CUE: ON" if self.split_cue_enabled else " SPLIT-CUE: OFF",
                                 bg="#00d4ff" if self.split_cue_enabled else "#2b2b36",
                                 fg="black" if self.split_cue_enabled else "#00d4ff")
        self.update_mix()


    def toggle_auto_gain(self):
        self.auto_gain_enabled = not self.auto_gain_enabled
        self.autogain_btn.config(text="AUTO-GAIN: ON" if self.auto_gain_enabled else "AUTO-GAIN: OFF",
                                 bg="#00ff88" if self.auto_gain_enabled else "#2b2b36",
                                 fg="black" if self.auto_gain_enabled else "#cccccc")
        self.update_mix()


    def toggle_limiter(self):
        self.master_limiter_enabled = not self.master_limiter_enabled
        self.limiter_btn.config(text="LIMITER: ON" if self.master_limiter_enabled else "LIMITER: OFF",
                                bg="#00d4ff" if self.master_limiter_enabled else "#2b2b36",
                                fg="black" if self.master_limiter_enabled else "#cccccc")


    def toggle_auto_eq_xfade(self):
        self.auto_eq_xfade = not self.auto_eq_xfade
        self.autoeq_btn.config(text="AUTO-EQ: ON" if self.auto_eq_xfade else "AUTO-EQ: OFF",
                               bg="#00ff88" if self.auto_eq_xfade else "#2b2b36",
                               fg="black" if self.auto_eq_xfade else "#cccccc")
        self.update_mix()


    def log_played_track(self, filename: str, bpm: float, key: str):
        entry_key = f"{filename}_{bpm}"
        if entry_key in self.logged_tracks:
            return
        self.logged_tracks.add(entry_key)
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {filename}  |  {bpm:.1f} BPM  |  Key: {key}"
        self.session_tracklist.append(line)
        self.history_list.insert(tk.END, line)
        self.history_list.see(tk.END)
        try:
            with open(SETLIST_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


    def handle_tap_tempo(self):
        now = time.monotonic()
        if self.tap_times and (now - self.tap_times[-1]) > 2.0:
            self.tap_times = []
        self.tap_times.append(now)
        if len(self.tap_times) > 6:
            self.tap_times.pop(0)
        if len(self.tap_times) >= 2:
            intervals = np.diff(self.tap_times)
            avg_sec = float(np.mean(intervals))
            if avg_sec > 0:
                self.tap_bpm = round(60.0 / avg_sec, 1)
                self.tap_btn.config(text=f" {self.tap_bpm}")


    def apply_drum_preset(self, preset: str):
        if preset == "HOUSE":
            self.drum_patterns["KICK"] = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["SNRE"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["HHAT"] = [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0]
            self.drum_patterns["CLAP"] = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
        elif preset == "TECHNO":
            self.drum_patterns["KICK"] = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["SNRE"] = [0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["HHAT"] = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
            self.drum_patterns["CLAP"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1]
        elif preset == "HIPHOP":
            self.drum_patterns["KICK"] = [1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0]
            self.drum_patterns["SNRE"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1]
            self.drum_patterns["HHAT"] = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
            self.drum_patterns["CLAP"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
        elif preset == "AFRO":
            self.drum_patterns["KICK"] = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["SNRE"] = [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0]
            self.drum_patterns["HHAT"] = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
            self.drum_patterns["CLAP"] = [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0]
        elif preset == "D&B":
            self.drum_patterns["KICK"] = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0]
            self.drum_patterns["SNRE"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
            self.drum_patterns["HHAT"] = [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
            self.drum_patterns["CLAP"] = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0]
        elif preset == "CLR":
            for k in self.drum_patterns:
                self.drum_patterns[k] = [0] * 16

        for t_name in ("KICK", "SNRE", "HHAT", "CLAP"):
            for i in range(16):
                self.drum_btns[t_name][i].config(bg="#00ff88" if self.drum_patterns[t_name][i] else "#2a2a35")


    def toggle_drum_step(self, track_name: str, step_i: int):
        cur = self.drum_patterns[track_name][step_i]
        new_val = 0 if cur else 1
        self.drum_patterns[track_name][step_i] = new_val
        self.drum_btns[track_name][step_i].config(bg="#00ff88" if new_val else "#2a2a35")


    def toggle_drum_seq(self):
        self.seq_running = not self.seq_running
        self.seq_last_step_time = time.monotonic()
        self.seq_step = 0
        self.seq_btn.config(text="⏹ DRUMS ON" if self.seq_running else "▶ DRUMS OFF",
                            bg="#00ff88" if self.seq_running else "#2b2b36",
                            fg="black" if self.seq_running else "#00ff88")


    def _get_master_bpm(self) -> float:
        playing_decks = [d for d in self.all_decks() if d.is_playing]
        if playing_decks:
            return playing_decks[0].effective_bpm
        if self.tap_bpm:
            return self.tap_bpm
        return 120.0


    def _tick_drum_sequencer(self, now: float):
        if not self.seq_running:
            return
        master_bpm = self._get_master_bpm()
        base_sixteenth = (60.0 / max(40.0, master_bpm)) / 4.0
        swing_offset = base_sixteenth * self.seq_swing if (self.seq_step % 2 == 1) else 0.0
        if now - self.seq_last_step_time >= (base_sixteenth + swing_offset):
            self.seq_last_step_time = now
            s = self.seq_step
            vol = self.seq_volume * self.master_volume
            if self.drum_patterns["KICK"][s]:
                self.seq_kick_chan.set_volume(vol)
                self.seq_kick_chan.play(self.sampler.sounds[self.sampler.pad_names[1]])
            if self.drum_patterns["SNRE"][s]:
                self.seq_snare_chan.set_volume(vol * 0.85)
                self.seq_snare_chan.play(self.sampler.sounds[self.sampler.pad_names[2]])
            if self.drum_patterns["HHAT"][s]:
                self.seq_hat_chan.set_volume(vol * 0.5)
                self.seq_hat_chan.play(self.sampler.hat_sound)
            if self.drum_patterns["CLAP"][s]:
                self.seq_clap_chan.set_volume(vol * 0.7)
                self.seq_clap_chan.play(self.sampler.clap_sound)

            for t_name in ("KICK", "SNRE", "HHAT", "CLAP"):
                for i in range(16):
                    active = self.drum_patterns[t_name][i]
                    if i == s:
                        col = "#ffffff" if active else "#555566"
                    else:
                        col = "#00ff88" if active else "#2a2a35"
                    self.drum_btns[t_name][i].config(bg=col)

            self.seq_step = (s + 1) % 16


    def _update_zoom_waveforms(self):
        self.zoom_canvas.delete("all")
        w = max(20, self.zoom_canvas.winfo_width())
        h = 24
        mid = h // 2
        cx = w // 2
        self.zoom_canvas.create_line(0, mid, w, mid, fill="#22222c")

        window_samples = int(1.0 * SAMPLE_RATE)
        bins = 90
        step = max(1, (window_samples * 2) // bins)
        bar_w = w / float(bins)

        left_d = self.get_visible_left_deck()
        right_d = self.get_visible_right_deck()
        for deck, is_top in ((left_d, True), (right_d, False)):
            if deck.processed_samples is None:
                continue
            cur = deck._current_sample_index()
            total = len(deck.processed_samples)
            for b in range(bins):
                sample_pos = cur - window_samples + (b * step)
                if 0 <= sample_pos < total - step:
                    seg = deck.processed_samples[sample_pos:sample_pos + step]
                    amp = min(1.0, float(np.max(np.abs(seg))) / 32768.0)
                    bh = max(1, int(amp * (mid - 2)))
                    x = b * bar_w
                    if is_top:
                        self.zoom_canvas.create_line(x, mid - bh, x, mid, fill=deck.accent_color, width=max(1, int(bar_w)))
                    else:
                        self.zoom_canvas.create_line(x, mid, x, mid + bh, fill=deck.accent_color, width=max(1, int(bar_w)))

        self.zoom_canvas.create_line(cx, 0, cx, h, fill="#ffffff", width=2)

        self.phase_canvas.delete("all")
        pw, ph = 130, 14
        self.phase_canvas.create_line(pw // 2, 0, pw // 2, ph, fill="#555566")
        if left_d.is_playing and right_d.is_playing and left_d.effective_bpm > 0 and right_d.effective_bpm > 0:
            spb_l = (60.0 / left_d.effective_bpm) * SAMPLE_RATE
            spb_r = (60.0 / right_d.effective_bpm) * SAMPLE_RATE
            phase_l = (left_d._current_sample_index() % spb_l) / spb_l
            phase_r = (right_d._current_sample_index() % spb_r) / spb_r
            diff = ((phase_l - phase_r + 0.5) % 1.0) - 0.5
            px = int((pw // 2) + diff * (pw - 12))
            p_col = "#00ff88" if abs(diff) < 0.08 else "#ffcc00"
            self.phase_canvas.create_rectangle(px - 4, 2, px + 4, ph - 2, fill=p_col, outline="")


    def add_to_playlist(self):
        paths = filedialog.askopenfilenames(
            title="Add tracks to DJ Crate",
            filetypes=(("Audio files", "*.mp3 *.wav *.ogg"), ("All files", "*.*"))
        )
        for p in paths:
            if p not in self.all_playlist_paths:
                self.all_playlist_paths.append(p)
        self._refresh_playlist_view()


    def cycle_crate_sort(self):
        modes = ["DEFAULT", "BPM", "KEY", "ENERGY"]
        self.crate_sort_mode = modes[(modes.index(self.crate_sort_mode) + 1) % len(modes)]
        self.sort_btn.config(text=f"SORT: {self.crate_sort_mode[:3]}")
        self._refresh_playlist_view()


    def save_crate_json(self):
        if not self.all_playlist_paths:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=(("JSON Playlist", "*.json"),))
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.all_playlist_paths, f, indent=2)


    def load_crate_json(self):
        path = filedialog.askopenfilename(filetypes=(("JSON Playlist", "*.json"),))
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                for p in loaded:
                    if os.path.exists(p) and p not in self.all_playlist_paths:
                        self.all_playlist_paths.append(p)
                self._refresh_playlist_view()
            except Exception:
                pass


    def toggle_harmonic_filter(self):
        self.harmonic_filter_active = not self.harmonic_filter_active
        self.match_btn.config(bg="#00ff88" if self.harmonic_filter_active else "#2b2b36",
                              fg="black" if self.harmonic_filter_active else "#00ff88")
        self._refresh_playlist_view()


    def _get_reference_key(self) -> str:
        for d in self.all_decks():
            if d.is_playing and d.camelot_key != "--":
                return d.camelot_key
        for d in self.all_decks():
            if d.camelot_key != "--":
                return d.camelot_key
        return "--"


    def _refresh_playlist_view(self):
        query = self.search_var.get().strip().lower()
        self.playlist_box.delete(0, tk.END)
        self.filtered_paths = []
        db = load_cue_database()
        ref_key = self._get_reference_key()

        paths = list(self.all_playlist_paths)
        if self.crate_sort_mode == "BPM":
            paths.sort(key=lambda p: db.get(os.path.abspath(p), db.get(os.path.basename(p), {})).get("bpm", 999))
        elif self.crate_sort_mode == "KEY":
            paths.sort(key=lambda p: db.get(os.path.abspath(p), db.get(os.path.basename(p), {})).get("key", "ZZ"))
        elif self.crate_sort_mode == "ENERGY":
            paths.sort(key=lambda p: db.get(os.path.abspath(p), db.get(os.path.basename(p), {})).get("energy", 0), reverse=True)

        for p in paths:
            name = os.path.basename(p)
            if query and query not in name.lower():
                continue
            info = db.get(os.path.abspath(p), db.get(name, {}))
            t_key = info.get("key", "--")
            t_bpm = info.get("bpm", "")
            t_eng = info.get("energy", "")
            compatible = are_keys_compatible(ref_key, t_key)

            if self.harmonic_filter_active and ref_key != "--" and not compatible:
                continue

            self.filtered_paths.append(p)
            star = "⭐ " if compatible else " "
            meta = f"  [{t_bpm} BPM | {t_key} | ⚡E{t_eng}]" if t_bpm else ""
            self.playlist_box.insert(tk.END, f"{star}{name}{meta}")


    def _on_crate_double_click(self, _event):
        left_d = self.get_visible_left_deck()
        right_d = self.get_visible_right_deck()
        target = left_d if not left_d.is_playing else (right_d if not right_d.is_playing else left_d)
        self.load_selected_to_deck(target)


    def load_selected_to_deck(self, deck: DJDeck):
        sel = self.playlist_box.curselection()
        if not sel:
            return
        path = self.filtered_paths[sel[0]]
        if path in self.all_playlist_paths:
            self.playlist_cursor = self.all_playlist_paths.index(path)
        deck.load_from_path(path)
        self.root.after(1500, self._refresh_playlist_view)


    def toggle_continuous_dj(self):
        self.continuous_automix = not self.continuous_automix
        self.cont_btn.config(bg="#ffcc00" if self.continuous_automix else "#2b2b36",
                             fg="black" if self.continuous_automix else "#ffcc00")


    def _check_continuous_dj(self):
        if not self.continuous_automix or self.automix_active or getattr(self, "_mix_pending", False) or len(self.all_playlist_paths) < 2:
            return
        active_deck = self.get_visible_left_deck() if self.crossfader.get() <= 0 else self.get_visible_right_deck()
        idle_deck = self.get_visible_right_deck() if active_deck.title[-1] in "ACEG" else self.get_visible_left_deck()

        if active_deck.is_playing and not active_deck.is_paused and active_deck.processed_samples is not None:
            total_sec = len(active_deck.processed_samples) / float(SAMPLE_RATE)
            cur_sec = active_deck._current_sample_index() / float(SAMPLE_RATE)
            if total_sec > 15 and (total_sec - cur_sec) <= 10.0:
                self.playlist_cursor = (self.playlist_cursor + 1) % len(self.all_playlist_paths)
                next_path = self.all_playlist_paths[self.playlist_cursor]
                idle_deck.load_from_path(next_path, auto_play=True)
                self._wait_mix_ready(idle_deck, active_deck)


    def _update_spectrum_analyzer(self):
        self.spec_canvas.delete("all")
        w, h = 90, 22
        combined = np.zeros(1024, dtype=np.float32)
        active = False

        for deck in self.all_decks():
            if deck.is_playing and not deck.is_paused and deck.processed_samples is not None:
                idx = deck._current_sample_index()
                seg = deck.processed_samples[idx:min(len(deck.processed_samples), idx + 1024)]
                if len(seg) == 1024:
                    combined += seg.mean(axis=1) * deck.effective_gain
                    active = True

        if not active:
            self.clip_lbl.config(text="-inf", fg="#666677")
            return

        peak_norm = float(np.max(np.abs(combined))) / 32768.0
        if peak_norm >= 0.96:
            self.clip_lbl.config(text="CLIP!", fg="#ff3355")
        else:
            db_val = 20.0 * math.log10(max(1e-4, peak_norm))
            self.clip_lbl.config(text=f"{db_val:+.0f}dB", fg="#00ff88" if db_val < -3 else "#ffcc00")

        fft_vals = np.abs(np.fft.rfft(combined / 32768.0))[:256]
        band_edges = np.geomspace(1, 255, self.spec_bars + 1).astype(int)
        bar_w = w / float(self.spec_bars)

        for i in range(self.spec_bars):
            s_i, e_i = band_edges[i], max(band_edges[i] + 1, band_edges[i + 1])
            mag = float(np.mean(fft_vals[s_i:e_i])) * 0.18
            bar_h = min(h - 2, int(mag * h))
            color = "#00d4ff" if i < 5 else ("#00ff88" if i < 11 else "#ff4d94")
            x1 = i * bar_w + 1
            x2 = (i + 1) * bar_w - 1
            self.spec_canvas.create_rectangle(x1, h - bar_h, x2, h, fill=color, outline="")


    def _bind_keyboard_shortcuts(self):
        self.root.bind("<q>", lambda e: self.get_visible_left_deck().play_pause())
        self.root.bind("<p>", lambda e: self.get_visible_right_deck().play_pause())
        self.root.bind("1", lambda e: self.get_visible_left_deck().handle_cue(0))
        self.root.bind("2", lambda e: self.get_visible_left_deck().handle_cue(1))
        self.root.bind("3", lambda e: self.get_visible_left_deck().handle_cue(2))
        self.root.bind("4", lambda e: self.get_visible_left_deck().handle_cue(3))
        self.root.bind("7", lambda e: self.get_visible_right_deck().handle_cue(0))
        self.root.bind("8", lambda e: self.get_visible_right_deck().handle_cue(1))
        self.root.bind("9", lambda e: self.get_visible_right_deck().handle_cue(2))
        self.root.bind("0", lambda e: self.get_visible_right_deck().handle_cue(3))
        self.root.bind("<Left>", lambda e: self.crossfader.set(max(-100, self.crossfader.get() - 10)))
        self.root.bind("<Right>", lambda e: self.crossfader.set(min(100, self.crossfader.get() + 10)))
        for idx in range(8):
            self.root.bind(f"<F{idx+1}>", lambda e, i=idx: self.sampler.play_idx(i, self.master_volume))
        for idx, k_char in enumerate(("z", "x", "c", "v", "b", "n", "m")):
            self.root.bind(f"<{k_char}>", lambda e, i=idx: self.lead_synth.trigger_key(i, self.master_volume))


    def toggle_xfader_curve(self):
        self.scratch_curve = not self.scratch_curve
        self.curve_btn.config(text="CURVE: SCRATCH CUT" if self.scratch_curve else "CURVE: SMOOTH")
        self.update_mix()


    def toggle_automix(self):
        if self.automix_active:
            self.automix_active = False
            self.automix_btn.config(bg="#2b2b36", fg="#00d4ff")
            return

        cur = self.crossfader.get()
        self.automix_direction = 1 if cur <= 0 else -1
        target_deck = self.get_visible_right_deck() if self.automix_direction == 1 else self.get_visible_left_deck()
        if target_deck.active_sound is not None and not target_deck.is_playing:
            target_deck.play_pause()

        self.automix_active = True
        self.automix_btn.config(bg="#00d4ff", fg="black")


    def toggle_recording(self):
        if not self.is_recording:
            self.recorded_chunks = []
            self.rec_start_time = time.monotonic()
            self.last_rec_tick = self.rec_start_time
            self.is_recording = True
            self.rec_btn.config(text="⏹ STOP", bg="#dc3545", fg="white")
        else:
            self.is_recording = False
            self.rec_btn.config(text=" REC", bg="#33333d", fg="white")
            self._save_recorded_mix()


    def _capture_mix_slice(self, dt: float):
        n_samples = int(dt * SAMPLE_RATE)
        if n_samples <= 0:
            return
        mix = np.zeros((n_samples, 2), dtype=np.float32)

        for deck in self.all_decks():
            if deck.is_playing and not deck.is_paused and deck.processed_samples is not None:
                start = deck._current_sample_index()
                end = min(len(deck.processed_samples), start + n_samples)
                seg = deck.processed_samples[start:end]
                mix[:len(seg)] += seg * deck.effective_gain

        if self.sampler.last_triggered_wave is not None:
            offset = int((time.monotonic() - self.sampler.last_triggered_time) * SAMPLE_RATE)
            s_wave = self.sampler.last_triggered_wave
            if 0 <= offset < len(s_wave):
                seg = s_wave[offset:min(len(s_wave), offset + n_samples)]
                mix[:len(seg)] += seg * 0.8 * self.master_volume

        if self.sub_enhance_enabled and len(mix) > 50:
            mono = mix.mean(axis=1)
            sub = np.convolve(mono, np.ones(60, dtype=np.float32) / 60.0, mode="same")
            mix[:, 0] += sub * 0.35
            mix[:, 1] += sub * 0.35

        if self.stereo_wide_enabled:
            mid = (mix[:, 0] + mix[:, 1]) * 0.5
            side = (mix[:, 0] - mix[:, 1]) * 0.75
            mix[:, 0] = mid + side
            mix[:, 1] = mid - side

        if self.master_limiter_enabled:
            mix = np.tanh(mix / 32768.0) * 32767.0

        self.recorded_chunks.append(np.clip(mix, -32768, 32767).astype(np.int16))


    def _save_recorded_mix(self):
        if not self.recorded_chunks:
            return
        full_mix = np.vstack(self.recorded_chunks)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        wav_name = f"PyDJ_Mix_{ts}.wav"
        cue_name = f"PyDJ_Mix_{ts}_Tracklist.txt"
        try:
            with wave.open(wav_name, "wb") as wf:
                wf.setnchannels(2)
                wf.setsampwidth(2)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(full_mix.tobytes())
            with open(cue_name, "w", encoding="utf-8") as cf:
                cf.write(f"PyDJ ULTRA-ULTRA SINGULARITY MIX EXPORT — {ts}\n")
                cf.write("=" * 45 + "\n")
                for line in self.session_tracklist:
                    cf.write(line + "\n")
            self.deck_a.track_label.config(text=f"Saved: {wav_name}")
        except Exception as e:
            self.deck_a.track_label.config(text=f"Rec error: {e}")

