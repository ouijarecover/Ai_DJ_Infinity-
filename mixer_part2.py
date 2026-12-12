from common import *
from deck import DJDeck
from sampler import SynthSampler, LiveLeadSynth

class DJMixerAppPart2:
    def _reset_xy_pad(self):
        self.xy_x, self.xy_y = 0.5, 0.0
        for deck in self.all_decks():
            deck.filter_slider.set(0.)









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
        peak = max((d.vu_level for d in self.all_decks()), default=0.)
        self.clip_lbl.config(text=f"{20*math.log10(max(peak,1e-5)):.0f} dB")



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

        self._fade_start = time.monotonic()
        self._fade_from = cur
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

