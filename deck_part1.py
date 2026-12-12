from common import *
from control_state import ControlState, ValueControl
from effects import extra_effects

class DJDeckPart1:
    def __init__(self, parent, channel_id, title, accent_color, update_callback, sync_callback, log_callback, grab_callback):
        self.root = parent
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
        self.cue_ratios = [0.0, 0.25, 0.50, 0.75] + [None] * 60
        self.wave_height = 26
        self.jog_size = 38
        self.vu_level = 0.0
        self.track_label = ControlState(text="No track loaded")
        self.time_label = ControlState(text="00:00 / 00:00")
        self.key_badge = ControlState(text="KEY: --")
        self.bpm_label = ControlState(text="-- BPM")
        self.energy_badge = ControlState(text="E-")
        for name in ("keylock_btn", "pfl_btn", "slip_btn", "stem_btn", "play_btn", "sync_btn", "kill_btn", "echo_btn", "reverb_btn", "gate_btn", "crush_btn", "flange_btn", "exit_loop_btn", "set_btn", "buildup_btn", "echo_out_btn"):
            setattr(self, name, ControlState())
        self.cue_buttons = [ControlState(text=n) for n in ("IN", "BLD", "DRP", "OUT")]
        self.low_slider = ValueControl(0, 2, 1, .1, lambda _: self.apply_dsp_async())
        self.mid_slider = ValueControl(0, 2, 1, .1, lambda _: self.apply_dsp_async())
        self.high_slider = ValueControl(0, 2, 1, .1, lambda _: self.apply_dsp_async())
        self.filter_slider = ValueControl(-1, 1, 0, .1, lambda _: self.apply_dsp_async())
        self.pitch_slider = ValueControl(20, -20, 0, .1, self.on_pitch_slide)
        self.vol_slider = ValueControl(100, 0, 85, 1, self.on_volume_change)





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
        self.root.after(280, lambda: self._step_buildup(step + 1))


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
        self.root.after(220, lambda: self._step_echo_out(step + 1))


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
        cur_sample = self._current_sample_index()
        self.loop_active = False
        self.exit_loop_btn.config(bg="#444452", fg="white")
        if self.slip_mode or force_slip:
            elapsed = int((time.monotonic() - self.slip_anchor_time) * SAMPLE_RATE)
            cur_sample = (self.slip_anchor_sample + elapsed) % len(self.processed_samples)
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

