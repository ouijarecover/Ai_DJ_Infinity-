from common import *
from effects import extra_effects

class DJDeckPart2:
    def redraw_waveform(self):
        self.wave_canvas.delete("all")
        w = max(10, self.wave_canvas.winfo_width())
        h = self.wave_height
        mid_y = h // 2
        self.wave_canvas.create_line(0, mid_y, w, mid_y, fill="#24242e")

        if self.waveform_peaks is None:
            self.wave_canvas.create_text(w // 2, mid_y, text="Load track or double-click in DJ Crate",
                                         fill="#555566", font=("Arial", 7))
            return

        total_len = max(1, len(self.processed_samples))

        if self.loop_active:
            lx1 = int((self.loop_start_sample / total_len) * w)
            lx2 = int((self.loop_end_sample / total_len) * w)
            self.wave_canvas.create_rectangle(lx1, 0, lx2, h, fill="#143d29", outline="#00ff88")

        bins = len(self.waveform_peaks)
        bar_w = w / float(bins)
        for i, amp in enumerate(self.waveform_peaks):
            x = i * bar_w
            bar_h = max(2, int(amp * (mid_y - 2)))
            col = self.waveform_colors[i] if self.waveform_colors else self.accent_color
            self.wave_canvas.create_line(
                x, mid_y - bar_h, x, mid_y + bar_h,
                fill=col, width=max(1, int(bar_w)), tags=("wave_bar", f"bar_{i}")
            )

        total_sec = total_len / float(SAMPLE_RATE)
        if self.effective_bpm > 0 and total_sec > 0:
            sec_per_32_beats = 32.0 * (60.0 / self.effective_bpm)
            t = sec_per_32_beats
            while t < total_sec:
                gx = int((t / total_sec) * w)
                self.wave_canvas.create_line(gx, 0, gx, h, fill="#30303e", width=1)
                t += sec_per_32_beats

        cue_tags = ["IN", "BLD", "DRP", "OUT"]
        cue_cols = ["#00d4ff", "#ff8800", "#ff3355", "#b366ff"]
        for idx, ratio in enumerate(self.cue_ratios[:4]):
            if ratio is None:
                continue
            cx = int(ratio * w)
            self.wave_canvas.create_line(cx, 0, cx, h, fill=cue_cols[idx], width=1, dash=(2, 2))
            self.wave_canvas.create_text(cx + 8, 6, text=cue_tags[idx], fill=cue_cols[idx], font=("Arial", 5, "bold"))

        self.wave_canvas.create_line(0, 0, 0, h, fill="#ffffff", width=2, tags="playhead")
        self.update_visual_progress()


    def update_visual_progress(self):
        if self.processed_samples is None or len(self.processed_samples) == 0:
            self._draw_vu(0.0)
            return

        ratio = self._current_progress_ratio()
        w = max(10, self.wave_canvas.winfo_width())
        h = self.wave_height
        cur_x = int(ratio * w)
        self.wave_canvas.coords("playhead", cur_x, 0, cur_x, h)

        total_sec = len(self.processed_samples) / float(SAMPLE_RATE)
        self.time_label.config(text=f"{format_time(ratio * total_sec)} / {format_time(total_sec)}")

        if self.is_playing and not self.is_paused:
            self.jog_angle = (self.jog_angle + 10.0 * self.pitch_ratio) % 360
            self._draw_jog_wheel()

            idx = self._current_sample_index()
            window = self.processed_samples[idx:min(len(self.processed_samples), idx + 1024)]
            rms = float(np.sqrt(np.mean((window / 32768.0) ** 2))) if len(window) > 0 else 0.0
            self._draw_vu(min(1.0, rms * 2.5 * self.effective_gain))
        else:
            self._draw_vu(0.0)


    def _draw_vu(self, level: float):
        self.vu_canvas.delete("all")
        h = 54
        fill_h = int(level * h)
        if fill_h <= 0:
            return
        color = "#00ff88" if level < 0.72 else ("#ffcc00" if level < 0.90 else "#ff3355")
        self.vu_canvas.create_rectangle(1, h - fill_h, 8, h, fill=color, outline="")


    def on_waveform_click(self, event):
        if self.processed_samples is None:
            return
        if self.loop_active:
            self.loop_active = False
            self.exit_loop_btn.config(bg="#444452", fg="white")
        w = max(1, self.wave_canvas.winfo_width())
        ratio = max(0.0, min(0.995, event.x / float(w)))
        self.seek_to_ratio(ratio)
        self.redraw_waveform()


    def seek_to_ratio(self, ratio: float):
        if self.processed_samples is None:
            return
        start = int(ratio * len(self.processed_samples))
        start = max(0, min(len(self.processed_samples)-1, start))
        self.play_offset_samples = start
        self.play_start_time = time.monotonic()

        sliced = np.clip(self.processed_samples[start:], -32768, 32767).astype(np.int16)
        self.active_sound = pygame.sndarray.make_sound(sliced)

        if self.is_playing:
            self.channel.play(self.active_sound, loops=-1 if self.loop_active else 0)
            if self.is_paused:
                self.channel.pause()
            self.update_callback()
        self.update_visual_progress()


    @property
    def effective_bpm(self) -> float:
        return round(self.base_bpm * self.pitch_ratio, 1)


    def _update_bpm_display(self):
        pct = (self.pitch_ratio - 1.0) * 100.0
        self.bpm_label.config(text=f"{self.effective_bpm:.1f} ({pct:+.1f}%)")


    def load_track(self):
        path = filedialog.askopenfilename(title="Select audio file", filetypes=(("Audio", "*.mp3 *.wav *.ogg"), ("All", "*.*")))
        if path:
            self.load_from_path(path)


    def load_from_path(self, path: str, auto_play: bool = False):
        self.stop()
        self.current_filepath = path
        self.track_label.config(text=f"Analyzing: {os.path.basename(path)}...")
        self._load_generation += 1
        self._loading = True
        self.raw_samples = self.processed_samples = self.active_sound = None
        self.waveform_peaks = None
        threading.Thread(target=self._load_worker, args=(path, auto_play, self._load_generation), daemon=True).start()


    def _load_worker(self, path, auto_play=False, generation=0):
        try:
            snd = pygame.mixer.Sound(path)
            arr = pygame.sndarray.array(snd).astype(np.float32)
            if arr.ndim == 1:
                arr = np.column_stack((arr, arr))
            if len(arr) == 0:
                raise ValueError("Empty audio file")
            analysis = analyze_track_music(arr, SAMPLE_RATE)
            peaks, colors = self._compute_rgb_waveform(arr)
            UI_QUEUE.put((self._finish_load, (generation, path, auto_play, snd, arr, analysis, peaks, colors)))
        except Exception as e:
            UI_QUEUE.put((self._load_failed, (generation, str(e))))


    def _load_failed(self, generation, error):
        if generation == self._load_generation:
            self._loading = False
            self.track_label.config(text="Error: " + error)


    def _finish_load(self, generation, path, auto_play, snd, arr, analysis, peaks, colors):
        if generation != self._load_generation:
            return
        self._loading = False
        self.raw_samples = arr
        self.processed_samples = arr.copy()
        self.active_sound = snd
        self.base_bpm, self.camelot_key, self.auto_gain_mult, self.energy_level, smart_cues = analysis
        self.waveform_peaks, self.waveform_colors = peaks, colors
        try:
            db = load_cue_database()
            fname = os.path.basename(path)
            saved = db.get(os.path.abspath(path), db.get(fname))
            if saved and "cues" in saved and len(saved["cues"]) >= 4:
                self.cue_ratios = (saved["cues"] + [None] * 16)[:16]
            else:
                self.cue_ratios = smart_cues + [None] * 12

            db[os.path.abspath(path)] = {
                "cues": self.cue_ratios,
                "bpm": self.base_bpm,
                "key": self.camelot_key,
                "energy": self.energy_level
            }
            save_cue_database(db)

            self.pitch_slider.set(0.0)
            self._reverse = False
            self._extra_fx.clear()
            self.beat_offset = 0.0
            self.pitch_ratio = 1.0
            self.semitone_shift = 0
            self.stem_mode = "FULL"
            self.loop_active = False
            self.echo_enabled = False
            self.reverb_enabled = False
            self.gate_enabled = False
            self.crush_enabled = False
            self.flange_enabled = False
            self.bass_kill_active = False
            self.echo_out_active = False
            self.buildup_active = False

            for b in (self.echo_btn, self.reverb_btn, self.gate_btn, self.crush_btn, self.flange_btn):
                b.config(bg="#2b2b36", fg="#cccccc")
            self.kill_btn.config(bg="#2b2b36", fg="#ff6666")
            self.stem_btn.config(text="STEM: FULL", bg="#2b2b36", fg="#00d4ff")
            self.key_badge.config(text=f"KEY: {self.camelot_key}")
            e_col = "#ff3355" if self.energy_level >= 8 else ("#ff8800" if self.energy_level >= 5 else "#00d4ff")
            self.energy_badge.config(text=f"⚡E{self.energy_level}", bg=e_col)
            self._update_bpm_display()

            self.cue_ratios[:4] = [float(v) if isinstance(v, (int, float)) and math.isfinite(v) and 0 <= v < 1 else smart_cues[i] for i, v in enumerate(self.cue_ratios[:4])]
            self.seek_to_ratio(self.cue_ratios[0])
            cue_prefixes = ["IN", "BLD", "DRP", "OUT"]
            for i in range(4):
                sec = int((self.cue_ratios[i] * len(self.raw_samples)) / SAMPLE_RATE)
                self.cue_buttons[i].config(text=f"{cue_prefixes[i]} {sec//60}:{sec%60:02d}")

            name = fname if len(fname) <= 22 else fname[:19] + "..."
            self.track_label.config(text=name)
            self.update_callback()
            self.frame.after(0, self.redraw_waveform)
            if auto_play:
                self.frame.after(50, lambda: self.play_pause() if generation == self._load_generation and not self.is_playing else None)
        except Exception as e:
            self.track_label.config(text=f"Error: {e}")


    def on_pitch_slide(self, val):
        pct = float(val)
        self.pitch_ratio = 1.0 + (pct / 100.0)
        self._update_bpm_display()
        self.schedule_dsp()


    def sync_to_bpm(self, target_bpm: float):
        if self.raw_samples is None or self.base_bpm <= 0:
            return
        needed_ratio = target_bpm / self.base_bpm
        needed_pct = max(-20.0, min(20.0, (needed_ratio - 1.0) * 100.0))
        self.pitch_slider.set(round(needed_pct, 1))
        self.apply_dsp_async()


    def reset_dsp(self):
        self.low_slider.set(1.0)
        self.mid_slider.set(1.0)
        self.high_slider.set(1.0)
        self.filter_slider.set(0.0)
        self.pitch_slider.set(0.0)
        self.semitone_shift = 0
        self.stem_mode = "FULL"
        self.key_lock = False
        self.echo_enabled = False
        self.reverb_enabled = False
        self.gate_enabled = False
        self.crush_enabled = False
        self.flange_enabled = False
        self.bass_kill_active = False

        for b in (self.echo_btn, self.reverb_btn, self.gate_btn, self.crush_btn, self.flange_btn):
            b.config(bg="#2b2b36", fg="#cccccc")
        self.kill_btn.config(bg="#2b2b36", fg="#ff6666")
        self.keylock_btn.config(bg="#2b2b36", fg="#cccccc")
        self.stem_btn.config(text="STEM: FULL", bg="#2b2b36", fg="#00d4ff")
        self.key_badge.config(text=f"KEY: {self.camelot_key}")
        self.apply_dsp_async()


    def _current_sample_index(self) -> int:
        if self.processed_samples is None or len(self.processed_samples) == 0:
            return 0
        total = len(self.processed_samples)
        if not self.is_playing or self.is_paused:
            return self.play_offset_samples % total

        elapsed_samples = int((time.monotonic() - self.play_start_time) * SAMPLE_RATE)
        if self.loop_active and self.loop_end_sample > self.loop_start_sample:
            loop_len = self.loop_end_sample - self.loop_start_sample
            return self.loop_start_sample + ((self.play_offset_samples - self.loop_start_sample + elapsed_samples) % loop_len)
        return min(total - 1, self.play_offset_samples + elapsed_samples)


    def _current_progress_ratio(self) -> float:
        if self.processed_samples is None or len(self.processed_samples) == 0:
            return 0.0
        return self._current_sample_index() / float(len(self.processed_samples))


    def apply_dsp_async(self):
        if self.raw_samples is None:
            return
        if self._busy:
            self._pending_dsp = True
            return
        self._busy = True
        settings = (0.0 if self.bass_kill_active else self.low_slider.get(), self.mid_slider.get(), self.high_slider.get(), self.filter_slider.get(), self.pitch_ratio)
        state = {k: getattr(self, k) for k in ("stem_mode", "crush_enabled", "flange_enabled", "reverb_enabled", "echo_enabled", "gate_enabled", "base_bpm", "semitone_shift", "key_lock", "_reverse")}
        state["_extra_fx"] = self._extra_fx.copy()
        threading.Thread(target=self._process_dsp, args=(self.raw_samples, settings, state, self._load_generation), daemon=True).start()


    def schedule_dsp(self):
        if self._dsp_timer is not None:
            self.frame.after_cancel(self._dsp_timer)
        self._dsp_timer = self.frame.after(250, self._scheduled_dsp)


    def _scheduled_dsp(self):
        self._dsp_timer = None
        self.apply_dsp_async()


    def _process_dsp(self, raw, settings, state, generation):
        try:
            low_gain, mid_gain, high_gain, flt, target_pitch = settings
            data = raw.copy()
            # 0. Stems Isolator
            if state["stem_mode"] != "FULL":
                mid_sig = (data[:, 0] + data[:, 1]) * 0.5
                side_sig = (data[:, 0] - data[:, 1]) * 0.5
                k_sub = np.ones(60, dtype=np.float32) / 60.0
                sub_bass = np.convolve(mid_sig, k_sub, mode="same")
                center_vocals = mid_sig - sub_bass

                if state["stem_mode"] == "VOCAL":
                    data = np.column_stack((center_vocals * 1.4, center_vocals * 1.4))
                elif state["stem_mode"] == "INST":
                    inst_l = sub_bass + side_sig * 1.3
                    inst_r = sub_bass - side_sig * 1.3
                    data = np.column_stack((inst_l, inst_r))

            # 1. 3-Band EQ
            if low_gain != 1.0 or mid_gain != 1.0 or high_gain != 1.0:
                k_low = np.ones(45, dtype=np.float32) / 45.0
                low = np.column_stack((
                    np.convolve(data[:, 0], k_low, mode="same"),
                    np.convolve(data[:, 1], k_low, mode="same")
                ))
                k_mid = np.ones(8, dtype=np.float32) / 8.0
                mid_low = np.column_stack((
                    np.convolve(data[:, 0], k_mid, mode="same"),
                    np.convolve(data[:, 1], k_mid, mode="same")
                ))
                high = data - mid_low
                mid = mid_low - low
                data = (low * low_gain) + (mid * mid_gain) + (high * high_gain)

            # 2. DJ Sweep Filter
            if abs(flt) > 0.05:
                win = max(3, int(abs(flt) * 65))
                k_flt = np.ones(win, dtype=np.float32) / float(win)
                smooth = np.column_stack((
                    np.convolve(data[:, 0], k_flt, mode="same"),
                    np.convolve(data[:, 1], k_flt, mode="same")
                ))
                data = smooth if flt < 0 else (data - smooth) * 1.35

            # 3. Bitcrusher FX
            if state["crush_enabled"]:
                factor = 8
                crushed = data[::factor]
                data = np.repeat(crushed, factor, axis=0)[:len(data)]
                step = 2048.0
                data = np.round(data / step) * step

            # 4. Flanger FX
            if state["flange_enabled"]:
                t_arr = np.arange(len(data), dtype=np.float32) / SAMPLE_RATE
                lfo = (np.sin(2 * np.pi * 0.35 * t_arr) + 1.0) * 0.5
                delay_idx = np.clip(np.arange(len(data)) - (20 + (lfo * 140).astype(np.int32)), 0, len(data) - 1)
                data = (data * 0.7) + (data[delay_idx] * 0.6)

            # 5. Stereo Room Reverb
            if state["reverb_enabled"]:
                rev = data.copy()
                for tap_ms, gain_tap in ((29, 0.32), (47, 0.25), (71, 0.18), (97, 0.12)):
                    d_samp = int((tap_ms / 1000.0) * SAMPLE_RATE)
                    if d_samp < len(data):
                        rev[d_samp:, 0] += data[:-d_samp, 1] * gain_tap
                        rev[d_samp:, 1] += data[:-d_samp, 0] * gain_tap
                data = rev * 0.82

            # 6. Beat-Synced Echo
            if state["echo_enabled"] and state["base_bpm"] > 0:
                delay_samples = int(0.75 * (60.0 / state["base_bpm"]) * SAMPLE_RATE)
                if 0 < delay_samples < len(data):
                    echo_buf = data.copy()
                    echo_buf[delay_samples:] += data[:-delay_samples] * 0.45
                    if delay_samples * 2 < len(data):
                        echo_buf[delay_samples * 2:] += data[:-delay_samples * 2] * 0.22
                    data = echo_buf * 0.85

            # 7. Beat-Synced Gate
            if state["gate_enabled"] and state["base_bpm"] > 0:
                eighth_samples = max(1, int(0.5 * (60.0 / state["base_bpm"]) * SAMPLE_RATE))
                idx_arr = np.arange(len(data))
                phase_in_eighth = (idx_arr % eighth_samples) / float(eighth_samples)
                gate_env = np.where(phase_in_eighth < 0.55, 1.0, 0.08).astype(np.float32)
                data *= gate_env[:, None]

            # 8. Tempo + Key-Lock / Semitone Pitch-Shift
            semitone_ratio = 2.0 ** (state["semitone_shift"] / 12.0)
            if state["key_lock"] or state["semitone_shift"] != 0:
                data = time_stretch_ola(data, speed_ratio=target_pitch, pitch_factor=semitone_ratio)
            elif abs(target_pitch - 1.0) > 0.0005:
                new_len = int(len(data) / target_pitch)
                indices = np.linspace(0, len(data) - 1, new_len)
                idx_floor = np.floor(indices).astype(np.int32)
                idx_ceil = np.minimum(idx_floor + 1, len(data) - 1)
                frac = (indices - idx_floor)[:, None]
                data = data[idx_floor] * (1.0 - frac) + data[idx_ceil] * frac

            data = extra_effects(data, state["_extra_fx"], state["base_bpm"] * target_pitch)
            if state["_reverse"]:
                data = data[::-1].copy()
            peaks, colors = self._compute_rgb_waveform(data)
            UI_QUEUE.put((self._finish_dsp, (generation, data, peaks, colors, None)))
        except Exception as exc:
            UI_QUEUE.put((self._finish_dsp, (generation, None, None, None, str(exc))))


    def _finish_dsp(self, generation, data, peaks, colors, error):
        self._busy = False
        if generation == self._load_generation:
            if error:
                self.track_label.config(text="DSP: " + error)
            else:
                progress = self._current_progress_ratio()
                self.processed_samples = data
                self.waveform_peaks, self.waveform_colors = peaks, colors
                self.loop_active = False
                self.exit_loop_btn.config(bg="#444452", fg="white")
                self.seek_to_ratio(progress)
                if self.is_paused:
                    self.channel.play(self.active_sound)
                    self.channel.pause()
                self.redraw_waveform()
        if self._pending_dsp:
            self._pending_dsp = False
            self.apply_dsp_async()


    def toggle_set_mode(self):
        self.set_cue_mode = not self.set_cue_mode
        self.set_btn.config(bg="#ff8800" if self.set_cue_mode else "#444452",
                            fg="black" if self.set_cue_mode else "white")


    def handle_cue(self, idx):
        if self.processed_samples is None:
            return
        if self.set_cue_mode:
            ratio = self._current_progress_ratio()
            self.cue_ratios[idx] = ratio
            orig_sec = int((ratio * len(self.raw_samples)) / SAMPLE_RATE)
            cue_prefixes = ["IN", "BLD", "DRP", "OUT"]
            self.cue_buttons[idx].config(text=f"{cue_prefixes[idx]} {orig_sec//60}:{orig_sec%60:02d}")
            if self.current_filepath:
                db = load_cue_database()
                db[os.path.abspath(self.current_filepath)] = {
                    "cues": self.cue_ratios,
                    "bpm": self.base_bpm,
                    "key": self.camelot_key,
                    "energy": self.energy_level
                }
                save_cue_database(db)
            self.toggle_set_mode()
            self.redraw_waveform()
        else:
            self.loop_active = False
            self.exit_loop_btn.config(bg="#444452", fg="white")
            self.seek_to_ratio(self.cue_ratios[idx])
            if not self.is_playing or self.is_paused:
                self.channel.play(self.active_sound, loops=-1 if self.loop_active else 0)
                self.play_start_time = time.monotonic()
                self.is_playing = True
                self.is_paused = False
                self.play_btn.config(text="⏸ PAUSE", bg="#ffc107", fg="black")
                self.update_callback()
            self.redraw_waveform()


    def play_pause(self):
        if self.active_sound is None:
            return
        if not self.is_playing:
            self.channel.play(self.active_sound, loops=-1 if self.loop_active else 0)
            self.play_start_time = time.monotonic()
            self.is_playing = True
            self.is_paused = False
            self.play_btn.config(text="⏸ PAUSE", bg="#ffc107", fg="black")
            if self.current_filepath:
                self.log_callback(os.path.basename(self.current_filepath), self.effective_bpm, self.camelot_key)
            self.update_callback()
        elif not self.is_paused:
            self.play_offset_samples = self._current_sample_index()
            self.channel.pause()
            self.is_paused = True
            self.play_btn.config(text="▶ RESUME", bg="#28a745", fg="white")
        else:
            self.play_start_time = time.monotonic()
            self.channel.unpause()
            self.is_paused = False
            self.play_btn.config(text="⏸ PAUSE", bg="#ffc107", fg="black")


    def stop(self):
        self.channel.stop()
        self.is_playing = False
        self.is_paused = False
        self.loop_active = False
        self.exit_loop_btn.config(bg="#444452", fg="white")
        self.play_offset_samples = 0
        if self.processed_samples is not None:
            full = np.clip(self.processed_samples, -32768, 32767).astype(np.int16)
            self.active_sound = pygame.sndarray.make_sound(full)
        self.play_btn.config(text="▶ PLAY", bg="#28a745", fg="white")
        self.redraw_waveform()


    def on_volume_change(self, val):
        self.volume = float(val) / 100.0
        self.update_callback()


    def set_effective_volume(self, factor, auto_gain_enabled: bool = True, split_cue: bool = False):
        ag = self.auto_gain_mult if auto_gain_enabled else 1.0
        gain = min(1.0, self.volume * factor * ag)
        if split_cue:
            if self.pfl_active:
                self.effective_gain = max(gain, self.volume * 0.75)
                self.channel.set_volume(self.effective_gain, 0.0)
            else:
                self.effective_gain = gain
                self.channel.set_volume(0.0, self.effective_gain)
        else:
            if self.pfl_active:
                gain = max(gain, self.volume * 0.65)
            self.effective_gain = gain
            self.channel.set_volume(self.effective_gain)

