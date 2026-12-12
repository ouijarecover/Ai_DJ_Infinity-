import datetime
import sys
import faulthandler
import queue
import traceback
import tempfile
import json
import math
import os
import threading
import time
import tkinter
import tkinter as tk
from tkinter import filedialog, scrolledtext
import wave
import numpy as np
from types import SimpleNamespace
pygame = SimpleNamespace()
MIDI_AVAILABLE = False
SAMPLE_RATE = 44100
UI_QUEUE = queue.Queue()

CAMELOT_MAJOR = ["8B", "3B", "10B", "5B", "12B", "7B", "2B", "9B", "4B", "11B", "6B", "1B"]
CAMELOT_MINOR = ["5A", "12A", "7A", "2A", "9A", "4A", "11A", "6A", "1A", "8A", "3A", "10A"]
CUE_STORE_FILE = "pydj_cues.json"
SETLIST_LOG_FILE = "PyDJ_Setlist.txt"

THEMES = {
    "CYBERPUNK": {"bg": "#121216", "panel": "#1e1e24", "sub": "#18181d", "a": "#00d4ff", "b": "#ff4d94", "hi": "#00ff88"},
    "CLUB_DARK": {"bg": "#0b0c10", "panel": "#16181f", "sub": "#101218", "a": "#3399ff", "b": "#ff6600", "hi": "#00e676"},
    "BUNKER_RED": {"bg": "#110a0c", "panel": "#1d1114", "sub": "#160d0f", "a": "#ff3355", "b": "#ffcc00", "hi": "#ff6666"},
    "SOLAR_GOLD": {"bg": "#14120e", "panel": "#211d16", "sub": "#191610", "a": "#ffcc00", "b": "#00d4ff", "hi": "#ff9900"},
}


def load_cue_database() -> dict:
    if os.path.exists(CUE_STORE_FILE):
        try:
            with open(CUE_STORE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_cue_database(db: dict):
    try:
        with open(CUE_STORE_FILE, "w", encoding="utf-8") as f:
            json.dump(db, f, indent=2)
    except Exception:
        pass


def are_keys_compatible(key1: str, key2: str) -> bool:
    if not key1 or not key2 or "--" in (key1, key2):
        return False
    try:
        num1, let1 = int(key1[:-1]), key1[-1].upper()
        num2, let2 = int(key2[:-1]), key2[-1].upper()
        if num1 == num2:
            return True
        if let1 == let2 and ((num1 - num2) % 12 in (1, 11)):
            return True
    except Exception:
        return False
    return False


def analyze_track_music(samples: np.ndarray, sample_rate: int = SAMPLE_RATE):
    """Detects BPM, Camelot Key, Auto-Gain, Energy Level (1-10), and Smart Phrase Cues (Intro, Build, Drop, Outro)."""
    if samples is None or len(samples) < sample_rate * 4:
        return 120.0, "8A", 1.0, 5, [0.0, 0.25, 0.50, 0.75]

    norm_s = samples / 32768.0
    rms_all = float(np.sqrt(np.mean(norm_s ** 2)))
    auto_gain = max(0.55, min(1.45, 0.22 / rms_all)) if rms_all > 0.01 else 1.0

    full_mono = samples.mean(axis=1)
    max_len = min(len(samples), sample_rate * 25)
    mono = full_mono[:max_len]

    # 1. First audible downbeat (Intro Cue C1)
    abs_mono = np.abs(mono)
    peak_ref = float(np.percentile(abs_mono, 98)) if len(abs_mono) > 0 else 0.0
    intro_ratio = 0.0
    if peak_ref > 100.0:
        above = np.where(abs_mono > peak_ref * 0.18)[0]
        if len(above) > 0:
            first_idx = max(0, int(above[0]) - int(0.015 * sample_rate))
            intro_ratio = min(0.20, first_idx / float(len(samples)))

    # 2. Smart Phrase Detection (Build-up C2, Main Drop C3, Outro C4) across full track
    seg_bins = 64
    seg_len = max(1, len(full_mono) // seg_bins)
    seg_rms = np.array([
        float(np.sqrt(np.mean((full_mono[i * seg_len:(i + 1) * seg_len] / 32768.0) ** 2)))
        for i in range(seg_bins)
    ])
    # Main Drop: biggest upward energy jump in first 70% of track
    search_end = max(8, int(seg_bins * 0.70))
    energy_jumps = np.diff(seg_rms[:search_end], prepend=seg_rms[0])
    drop_bin = max(4, int(np.argmax(energy_jumps)))
    drop_ratio = round(min(0.75, max(intro_ratio + 0.08, drop_bin / float(seg_bins))), 4)
    build_ratio = round(max(intro_ratio + 0.04, drop_ratio - 0.12), 4)
    outro_ratio = round(max(drop_ratio + 0.12, 0.78), 4)
    smart_cues = [round(intro_ratio, 4), build_ratio, drop_ratio, outro_ratio]

    # 3. Energy Level (1-10)
    k_bass = np.ones(45, dtype=np.float32) / 45.0
    bass_sig = np.convolve(mono, k_bass, mode="same")
    bass_rms = float(np.sqrt(np.mean((bass_sig / 32768.0) ** 2)))
    energy_level = max(1, min(10, int(round((rms_all * 22.0) + (bass_rms * 18.0)))))

    # 4. BPM Detection via onset autocorrelation
    hop = 512
    n_frames = len(mono) // hop
    bpm = 120.0
    if n_frames >= 200:
        frames = mono[:n_frames * hop].reshape(n_frames, hop)
        energy = np.sqrt(np.mean(frames ** 2, axis=1))
        onset = np.maximum(0.0, np.diff(energy))
        if np.max(onset) > 0:
            onset = (onset / np.max(onset)) - np.mean(onset / np.max(onset))
            fps = sample_rate / float(hop)
            min_lag = int(fps * 60.0 / 165.0)
            max_lag = int(fps * 60.0 / 75.0)
            corr = np.correlate(onset, onset, mode="full")[len(onset) - 1:]
            if max_lag < len(corr):
                best_lag = min_lag + int(np.argmax(corr[min_lag:max_lag + 1]))
                bpm = 60.0 * fps / float(best_lag)
                while bpm < 80.0:
                    bpm *= 2.0
                while bpm > 160.0:
                    bpm /= 2.0

    # 5. Camelot Key Detection
    fft_len = min(len(mono), sample_rate * 10)
    spec = np.abs(np.fft.rfft(mono[:fft_len]))
    freqs = np.fft.rfftfreq(fft_len, d=1.0 / sample_rate)

    valid = (freqs >= 65.0) & (freqs <= 1046.5)
    valid_freqs = freqs[valid]
    valid_spec = spec[valid]

    chroma = np.zeros(12, dtype=np.float64)
    if len(valid_freqs) > 0:
        midi = np.round(69.0 + 12.0 * np.log2(valid_freqs / 440.0)).astype(int)
        pitch_classes = midi % 12
        for pc in range(12):
            chroma[pc] = np.sum(valid_spec[pitch_classes == pc])

    major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

    best_score = -1e9
    best_key = "8A"
    for root in range(12) if np.std(chroma) > 1e-12 else ():
        maj_score = np.corrcoef(chroma, np.roll(major_profile, root))[0, 1]
        min_score = np.corrcoef(chroma, np.roll(minor_profile, root))[0, 1]
        if maj_score > best_score:
            best_score = maj_score
            best_key = CAMELOT_MAJOR[root]
        if min_score > best_score:
            best_score = min_score
            best_key = CAMELOT_MINOR[root]

    return round(bpm, 1), best_key, round(auto_gain, 2), energy_level, smart_cues


def time_stretch_ola(data: np.ndarray, speed_ratio: float, pitch_factor: float = 1.0) -> np.ndarray:
    if abs(speed_ratio - 1.0) < 0.002 and abs(pitch_factor - 1.0) < 0.002:
        return data

    effective_stretch = speed_ratio / pitch_factor
    if abs(effective_stretch - 1.0) > 0.002:
        win_size = 2048
        hop_out = 512
        hop_in = max(1, int(hop_out * effective_stretch))
        n_samples = len(data)
        if n_samples > win_size * 2:
            n_frames = max(1, (n_samples - win_size) // hop_in)
            out_len = n_frames * hop_out + win_size
            out = np.zeros((out_len, 2), dtype=np.float32)
            norm = np.zeros((out_len, 1), dtype=np.float32)
            window = np.hanning(win_size).astype(np.float32)[:, None]

            for i in range(n_frames):
                in_pos = i * hop_in
                out_pos = i * hop_out
                frame = data[in_pos:in_pos + win_size] * window
                out[out_pos:out_pos + win_size] += frame
                norm[out_pos:out_pos + win_size] += window

            norm = np.maximum(norm, 1e-4)
            data = out / norm

    if abs(pitch_factor - 1.0) > 0.002:
        new_len = int(len(data) / pitch_factor)
        indices = np.linspace(0, len(data) - 1, new_len)
        idx_floor = np.floor(indices).astype(np.int32)
        idx_ceil = np.minimum(idx_floor + 1, len(data) - 1)
        frac = (indices - idx_floor)[:, None]
        data = data[idx_floor] * (1.0 - frac) + data[idx_ceil] * frac

    return data


def format_time(seconds: float) -> str:
    sec = max(0, int(seconds))
    return f"{sec // 60:02d}:{sec % 60:02d}"


HELP_MANUAL_TEXT = """PyDJ ULTRA-ULTRA SINGULARITY (v11.0) — COMPLETE USER MANUAL

1. QUICK START (WINDOWS & SAMSUNG GALAXY S24)
- Windows: `pip install pygame numpy` -> `python pydj_ultra_infinity_v11.py`
- Samsung Galaxy S24 (Pydroid 3): Rotate to Landscape and tap ` STAGE` for oversized touch controls.

2. NEW IN v11.0 ULTRA-ULTRA SINGULARITY
- SMART AI-MIX ASSISTANT (` AI-MIX`): Automatically picks the harmonically compatible & energy-matched next track from your Crate, loads it into the idle deck, BPM-syncs it, and performs a smooth crossfade!
- SMART PHRASE CUES (`IN`, `BLD`, `DRP`, `OUT`): Automatically detects Intro, Build-Up, Main Drop, and Outro sections on every track.
- BEAT-SYNCED CLUB LIGHTSHOW (` LIGHTS` Tab): Real-time 8-head moving DMX/Strobe lighting rig driven by bass/mid/high energy.
- SYNTH ARPEGGIATOR (`ARP: ON` in ` SYNTH` Tab): Plays beat-locked 1/16th trance/house arpeggios synced to your active deck BPM.
- CRATE SORTER (`SORT`): Sort your DJ Crate by BPM, Camelot Key, or Energy Level (`⚡E1–E10`).
"""



import subprocess
from tkinter import messagebox
