from common import *
from control_state import ControlState, ValueControl, TextState, ListState
from deck import DJDeck
from sampler import SynthSampler, LiveLeadSynth

class DJMixerAppPart1:
    def __init__(self, root):
        self.root = root
        self.root.title("PyDJ ULTRA INFINITY")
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
        # Pure Python state: the only rendered interface is PerformanceSkin.
        self.spec_bars = 16
        self.master_slider = ValueControl(0, 100, 100, 1, self.on_master_change)
        self.crossfader = ValueControl(-100, 100, 0, .1, self.update_mix)
        self.swing_slider = ValueControl(0, 45, 0, 1, lambda v: setattr(self, 'seq_swing', float(v)/100))
        self.search_var = TextState()
        self.playlist_box = ListState()
        self.history_list = ListState()
        for name in ('title_lbl','theme_btn','aimix_btn','rec_btn','duck_btn','cont_btn','automix_btn','tap_btn','clip_lbl','curve_btn','autoeq_btn','splitcue_btn','sort_btn','match_btn','seq_btn','synth_wave_btn','arp_btn','synth_oct_lbl','strobe_btn','xy_status','autogain_btn','limiter_btn','wide_btn','sub_btn'):
            setattr(self, name, ControlState())
        self.pad_buttons = [ControlState(text=n) for n in self.sampler.pad_names]
        self.drum_btns = {k:[ControlState() for _ in range(16)] for k in self.drum_patterns}
        for k,ch in zip('ABCD',range(4)):
            d = DJDeck(root,ch,'DECK '+k,'#00d4ff' if k in 'AC' else '#ff4d94',self.update_mix,self.sync_decks,self.log_played_track,self.receive_grabbed_loop)
            setattr(self,'deck_'+k.lower(),d)
        self.update_mix()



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


    def switch_deck_layer(self, side, layer):
        self.select_layer(layer)



    def switch_rack_tab(self, tab_key):
        if hasattr(self, 'performance_skin'):
            self.performance_skin.tab = tab_key





    def _assign_custom_pad(self, idx: int):
        path = filedialog.askopenfilename(title="Load Sample into Pad", filetypes=(("Audio", "*.wav *.mp3 *.ogg"),))
        if path:
            lbl = self.sampler.load_custom_pad(idx, path)
            self.pad_buttons[idx].config(text=lbl, bg="#008080")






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




    def _toggle_strobe(self):
        self.light_strobe = not self.light_strobe
        self.strobe_btn.config(text="⚡ STROBE: ON" if self.light_strobe else "⚡ STROBE: OFF",
                               bg="#ffffff" if self.light_strobe else "#2b2b36",
                               fg="black" if self.light_strobe else "white")


    def _update_club_lightshow(self):
        self.light_phase = (self.light_phase + 1) % 32








