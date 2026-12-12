from common import *

class LiveLeadSynth:
    """Polyphonic / Bass Live DJ Synthesizer with 4 Waveforms, Cutoff & BPM Arpeggiator"""
    def __init__(self, base_channel=20):
        self.channels = [pygame.mixer.Channel(base_channel + i) for i in range(4)]
        self.ch_idx = 0
        self.waveform = "SAW"
        self.octave = 4
        self.cutoff = 0.7
        self.arp_enabled = False
        self.arp_root_idx = 0
        self.arp_step = 0
        self.arp_last_time = 0.0
        self.arp_intervals = [0, 2, 4, 7, 4, 2, 5, 7]
        self.note_names = ["C", "D", "Eb", "F", "G", "Ab", "Bb", "C5"]
        self.semitones = [0, 2, 3, 5, 7, 8, 10, 12]

    def trigger_key(self, note_idx: int, master_vol: float = 1.0):
        self.arp_root_idx = note_idx
        self.play_note(note_idx, master_vol, dur=0.45)

    def play_note(self, note_idx: int, master_vol: float = 1.0, dur: float = 0.45):
        semi = self.semitones[note_idx % len(self.semitones)]
        midi_num = (self.octave + 1) * 12 + semi
        freq = 440.0 * (2.0 ** ((midi_num - 69) / 12.0))
        t = np.linspace(0, dur, int(SAMPLE_RATE * dur), False)
        phase = 2 * np.pi * freq * t

        if self.waveform == "SAW":
            raw = 2.0 * ((freq * t) % 1.0) - 1.0
        elif self.waveform == "SQUARE":
            raw = np.sign(np.sin(phase))
        elif self.waveform == "SUB":
            raw = np.sin(phase) + 0.35 * np.sin(phase * 0.5)
        else:  # ACID
            raw = (2.0 * ((freq * t) % 1.0) - 1.0) * (1.0 + 0.5 * np.sin(2 * np.pi * 8 * t))

        win = max(1, int((1.0 - self.cutoff) * 35) + 1)
        if win > 1:
            raw = np.convolve(raw, np.ones(win) / win, mode="same")

        env = np.minimum(1.0, t * 70.0) * np.exp(-t * (5.5 if dur < 0.25 else 4.2))
        wave_arr = (raw * env * 22000).astype(np.float32)
        stereo = np.column_stack((wave_arr, wave_arr))
        snd = pygame.sndarray.make_sound(np.clip(stereo, -32768, 32767).astype(np.int16))

        ch = self.channels[self.ch_idx]
        self.ch_idx = (self.ch_idx + 1) % len(self.channels)
        ch.set_volume(0.85 * master_vol)
        ch.play(snd)

    def tick_arp(self, now: float, bpm: float, master_vol: float):
        if not self.arp_enabled:
            return
        step_dur = (60.0 / max(60.0, bpm)) / 4.0
        if now - self.arp_last_time >= step_dur:
            self.arp_last_time = now
            note = (self.arp_root_idx + self.arp_intervals[self.arp_step]) % len(self.semitones)
            self.play_note(note, master_vol * 0.85, dur=min(0.18, step_dur * 0.9))
            self.arp_step = (self.arp_step + 1) % len(self.arp_intervals)


class SynthSampler:
    """8-Pad Hybrid Synth + Live Deck Loop-Grab + Noise Sweeper + Custom Audio File Sampler"""
    def __init__(self, base_channel=6):
        self.channels = [pygame.mixer.Channel(base_channel + i) for i in range(8)]
        self.noise_chan = pygame.mixer.Channel(25)
        self.pad_names = [
            " AIRHORN", " KICK", "⚡ SNARE", " RISER",
            " LASER", " SUBDROP", " CLAP", " STAB"
        ]
        self.raw_waves = {
            " AIRHORN": self._make_airhorn(),
            " KICK": self._make_kick(),
            "⚡ SNARE": self._make_snare(),
            " RISER": self._make_riser(),
            " LASER": self._make_laser(),
            " SUBDROP": self._make_sub_drop(),
            " CLAP": self._make_clap(),
            " STAB": self._make_chord_stab()
        }
        self.sounds = {k: self._to_sound(v) for k, v in self.raw_waves.items()}
        self.hat_sound = self._to_sound(self._make_hihat())
        self.clap_sound = self.sounds[" CLAP"]
        self.noise_sweep_sound = self._to_sound(self._make_noise_sweep())
        self.volume = 0.85
        self.next_grab_slot = 4
        self.last_triggered_wave = None
        self.last_triggered_time = 0.0

    def _to_sound(self, wave_arr):
        if wave_arr.ndim == 1:
            wave_arr = np.column_stack((wave_arr, wave_arr))
        wave_int = np.clip(wave_arr, -32768, 32767).astype(np.int16)
        return pygame.sndarray.make_sound(wave_int)

    def _make_noise_sweep(self):
        t = np.linspace(0, 2.2, int(SAMPLE_RATE * 2.2), False)
        noise = np.random.uniform(-1, 1, len(t))
        hp = np.diff(noise, prepend=0)
        env = ((t / 2.2) ** 1.6) * np.exp(-np.maximum(0, t - 1.8) * 6.0)
        return (hp * env * 26000).astype(np.float32)

    def _make_airhorn(self):
        t = np.linspace(0, 0.7, int(SAMPLE_RATE * 0.7), False)
        freq = 480 + 60 * np.exp(-t * 25)
        phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        w = 0.5 * np.sin(phase) + 0.3 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase)
        return (w * np.minimum(1.0, t * 40) * np.exp(-t * 1.5) * 32767).astype(np.float32)

    def _make_kick(self):
        t = np.linspace(0, 0.35, int(SAMPLE_RATE * 0.35), False)
        freq = 46 + 145 * np.exp(-t * 24)
        phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return (np.sin(phase) * np.exp(-t * 8) * 32767).astype(np.float32)

    def _make_snare(self):
        t = np.linspace(0, 0.22, int(SAMPLE_RATE * 0.22), False)
        w = (0.7 * np.random.uniform(-1, 1, len(t)) + 0.3 * np.sin(2 * np.pi * 185 * t)) * np.exp(-t * 17)
        return (w * 32767).astype(np.float32)

    def _make_hihat(self):
        t = np.linspace(0, 0.08, int(SAMPLE_RATE * 0.08), False)
        noise = np.random.uniform(-1, 1, len(t))
        return (np.diff(noise, prepend=0) * np.exp(-t * 45) * 24000).astype(np.float32)

    def _make_riser(self):
        t = np.linspace(0, 1.5, int(SAMPLE_RATE * 1.5), False)
        freq = 200 + (t / 1.5) ** 2 * 1400
        phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return (np.sin(phase) * (t / 1.5) * 32767).astype(np.float32)

    def _make_laser(self):
        t = np.linspace(0, 0.3, int(SAMPLE_RATE * 0.3), False)
        freq = 1800 * np.exp(-t * 14) + 120
        phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return (np.sin(phase) * np.exp(-t * 8) * 28000).astype(np.float32)

    def _make_sub_drop(self):
        t = np.linspace(0, 1.2, int(SAMPLE_RATE * 1.2), False)
        freq = 95 * np.exp(-t * 1.8) + 28
        phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return (np.sin(phase) * np.exp(-t * 2.2) * 32000).astype(np.float32)

    def _make_clap(self):
        t = np.linspace(0, 0.25, int(SAMPLE_RATE * 0.25), False)
        env = np.exp(-t * 20) * (1.0 + 0.6 * np.sin(2 * np.pi * 90 * t))
        return (np.random.uniform(-1, 1, len(t)) * env * 26000).astype(np.float32)

    def _make_chord_stab(self):
        t = np.linspace(0, 0.45, int(SAMPLE_RATE * 0.45), False)
        chord = sum(np.sin(2 * np.pi * f * t) for f in (261.63, 311.13, 392.00, 466.16)) / 4.0
        return (chord * np.exp(-t * 6) * 29000).astype(np.float32)

    def trigger_noise_sweep(self, master_vol: float = 1.0):
        self.noise_chan.set_volume(self.volume * master_vol)
        self.noise_chan.play(self.noise_sweep_sound)

    def assign_wave_to_pad(self, idx: int, label: str, wave_arr: np.ndarray) -> str:
        if wave_arr.ndim == 1:
            wave_arr = np.column_stack((wave_arr, wave_arr))
        old_key = self.pad_names[idx]
        label = f"{label} [{idx+1}]"
        self.raw_waves.pop(old_key, None)
        self.sounds.pop(old_key, None)
        self.pad_names[idx] = label
        self.raw_waves[label] = wave_arr.astype(np.float32)
        self.sounds[label] = self._to_sound(wave_arr)
        return label

    def load_custom_pad(self, idx: int, filepath: str) -> str:
        snd = pygame.mixer.Sound(filepath)
        arr = pygame.sndarray.array(snd).astype(np.float32)
        label = f" {os.path.basename(filepath)[:10]}"
        return self.assign_wave_to_pad(idx, label, arr)

    def play_idx(self, idx: int, master_vol: float = 1.0):
        name = self.pad_names[idx]
        ch = self.channels[idx]
        ch.set_volume(self.volume * master_vol)
        ch.play(self.sounds[name])
        w = self.raw_waves[name]
        self.last_triggered_wave = np.column_stack((w, w)) if w.ndim == 1 else w
        self.last_triggered_time = time.monotonic()


