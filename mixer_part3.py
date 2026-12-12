from common import *
from deck import DJDeck
from sampler import SynthSampler, LiveLeadSynth

class DJMixerAppPart3:
    def _ui_loop(self):
        now = time.monotonic()
        dt = now - self.last_rec_tick
        self.last_rec_tick = now

        self._poll_midi_events()
        self._tick_drum_sequencer(now)
        self.lead_synth.tick_arp(now, self._get_master_bpm(), self.master_volume)
        self._check_continuous_dj()

        if self.is_recording:
            self._capture_mix_slice(dt)

        if self.automix_active:
            cur = self.crossfader.get()
            fraction = min(1.0, max(0.0, (now - self._fade_start) / self._fade_seconds))
            nxt = self._fade_from + (100*self.automix_direction - self._fade_from)*fraction
            if (self.automix_direction == 1 and nxt >= 100) or (self.automix_direction == -1 and nxt <= -100):
                self.crossfader.set(100 if self.automix_direction == 1 else -100)
                self.automix_active = False
                self.automix_btn.config(bg="#2b2b36", fg="#00d4ff")
            else:
                self.crossfader.set(nxt)

        self.get_visible_left_deck().update_visual_progress()
        self.get_visible_right_deck().update_visual_progress()
        self._update_spectrum_analyzer()
        self._update_club_lightshow()
        self.root.after(50, self._ui_loop)


    def sync_decks(self, follower_deck: DJDeck):
        candidates = [d for d in self.all_decks()
                      if d is not follower_deck and d.raw_samples is not None and d.is_playing]
        if not candidates:
            candidates = [d for d in self.all_decks()
                          if d is not follower_deck and d.raw_samples is not None]
        if not candidates or follower_deck.raw_samples is None:
            return
        follower_deck.sync_to_bpm(candidates[0].effective_bpm)


    def on_master_change(self, val):
        self.master_volume = float(val) / 100.0
        self.update_mix()


    def update_mix(self, _=None):
        if not hasattr(self, "crossfader"):
            return
        pos = self.crossfader.get() / 100.0
        if self.scratch_curve:
            factor_left = 1.0 if pos < 0.9 else max(0.0, (1.0 - pos) * 10.0)
            factor_right = 1.0 if pos > -0.9 else max(0.0, (1.0 + pos) * 10.0)
        else:
            factor_left = min(1.0, 1.0 - pos)
            factor_right = min(1.0, 1.0 + pos)

        if self.auto_eq_xfade:
            factor_left *= (1.0 - max(0.0, pos) * 0.35)
            factor_right *= (1.0 - max(0.0, -pos) * 0.35)

        duck_mult = 0.45 if self.mic_duck_active else 1.0

        for deck in self.all_decks():
            factor = factor_left if deck.title[-1] in "ACEG" else factor_right
            deck.set_effective_volume(factor * self.master_volume * duck_mult, self.auto_gain_enabled, self.split_cue_enabled)

