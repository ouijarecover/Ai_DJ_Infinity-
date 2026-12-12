"""English offline help, displayed inside the selected skin."""
import tkinter as tk
from skin_panel import open_panel

SECTIONS = [
('Info / About', 'PyDJ ULTRA INFINITY AI\n(c) copyright By Ouija Recover.\nAll rights reserved.'),
('Ultimate Studio v15', 'Open SETTINGS > ULTIMATE STUDIO v15 for 64 cues, 128-track arrangement export, 256-step drums, offline restoration effects, algorithmic melody and bass generation, and diagnostics. The additional effects are offline approximations. The Android audio engine and existing skins are unchanged.'),
('Professional Studio Edition', 'Open SETTINGS, then PROFESSIONAL STUDIO v14 for 64 cues, estimated beat alignment, piano roll, sample editing, offline FX chains, master visualization and playlist tools.'),
('Settings and studio tools', 'Tap SETTINGS > Production Studio for the 128-track offline arrangement exporter, 256-step beat generator, smart library, model inventory, and diagnostics. The SKINS menu contains 13 palettes. Production exports are WAV; beat generation and mastering are algorithmic, not neural AI.'),
('Extensions', 'Tap EXTENSIONS on the main screen. To install your own tool, choose Install from file... and select a trusted single-file Python extension. Installed tools persist across restarts. Press Open beside a tool to run it with the same permissions as PyDJ. Remove deletes the installed copy and keeps the original file. To create a tool, define open_extension(app) in a UTF-8 .py file. Use app.root as the parent window. Dependencies must already be installed.'),
('Quick start', '1. Tap AUDIO and wait for the active stereo status.\n2. Tap LOAD on a deck and choose a music file. PCM WAV is the most reliable format.\n3. Tap PLAY. Use the master volume and crossfader to hear the selected deck.\n4. Open SAMPLER and tap AIRHORN to test sound independently of tracks.'),
('Decks and mixer', 'Select A, C, E or G for the left deck; B, D, F or H for the right deck. LOAD selects a track. PLAY toggles playback and pause; STOP resets playback. Drag the jog wheel or waveform to seek. SYNC matches the tempo to another loaded deck. Turn HIGH, MID, LOW and FILTER to adjust the sound. Use vertical faders for individual deck volume, the horizontal crossfader to blend left and right, and MASTER for overall volume.'),
('Hot cues and loops', 'Enable STORE CUE, seek to a position and tap a numbered cue pad to save it. Disable STORE CUE to recall positions. PRO FX provides 16 cues (Professional Studio offers 32) per deck, manual BPM correction, reverse and additional effects. 4 BEAT starts a loop; EXIT LOOP returns to normal playback. PFL requires a suitable independent output for separate monitoring; Android currently opens stereo.'),
('Library and automatic mixing', 'Use + TRACKS to add files or FOLDER to import a directory and subdirectories. Select a track in LIBRARY and tap LOAD LEFT or LOAD RIGHT. UP and DOWN browse the list. AI MIX chooses another track using available tempo, key and energy data. MASTER includes CONT, FADE, TAP, CURVE and save/load controls for sets and crates.'),
('Sampler, synthesizer and drums', 'SAMPLER contains eight sound pads, NOISE, custom sample loading and loop grabbing from the left or right deck. SYNTH contains playable notes, waveform selection, octave controls and an arpeggiator. DRUMS provides a 16-step sequencer, editable steps and presets. LIGHTS displays a simulated light show, not external DMX control.'),
('Recording and effects', 'Tap REC, choose a WAV destination and tap REC STOP when finished. The live engine records the digital master mix. MASTER includes automatic gain, limiter, stereo width and sub enhancement. FX / PRO FX opens the effects controls. Key lock is not implemented in the live engine.'),
('Offline and online AI', 'Open AI CHAT. Analyze scans available tracks locally; Plan set creates a suggested order; Apply updates the library; M3U export saves the playlist. No internet or language model is needed for these analysis functions. Offline local model chat requires a running local OpenAI-compatible GGUF server and its model name. Online mode requires an OpenAI API key and a valid model name. Online requests send questions, chat context and up to 80 track names with BPM, key and energy, not audio. API charges may apply. The key is not permanently saved.'),
('AI stems and remix', 'AI STEMS opens the local model tools. Load a track first. Demucs HTDemucs separates vocals, drums, bass and other instruments. MusicGen Melody generates a short 15-second variation, not a full remix. These features require compatible Demucs/AudioCraft, PyTorch dependencies and model files; they may be unavailable on Android.'),
('Skins and troubleshooting', 'Tap SKINS to choose Dark Studio, Cyberpunk Neon, Premium White, Inferno Red or Titanium Metal. The selection is saved locally. BACK TO DJ closes this help panel without changing your skin. If there is no sound, tap AUDIO, check the status, raise media/master volume and test AIRHORN. Android uses AAudio first; SoundDevice is a fallback and requires PortAudio. Try PCM WAV if decoding fails. PANIC stops decks, samples and automatic performance. For startup errors, check PyDJ_startup.log beside main.py.')]

def open_help(app):
    about = next(section for section in SECTIONS if section[0] == 'Info / About')
    body = open_panel(app, 'PyDJ Help - User Guide', fixed_info=about)
    for heading, content in SECTIONS:
        if heading == 'Info / About':
            continue
        tk.Label(body, text=heading, font=('Arial', 12, 'bold'), anchor='w').pack(fill='x', padx=12, pady=(12,3))
        label = tk.Label(body, text=content, justify='left', anchor='w', wraplength=650, font=('Arial', 10))
        label.pack(fill='x', padx=12, pady=(0,8))
        label.bind('<Configure>', lambda e, w=label: w.configure(wraplength=max(100,e.width-12)))
    tk.Button(body, text='BACK TO DJ', command=body.close_panel).pack(fill='x', padx=12, pady=12)
    return body
