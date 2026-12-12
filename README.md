PyDJ Infinity v12 user guide

Getting sound
Open main.py with Python and Tkinter, or with Pydroid 3 on Android. Install NumPy. Desktop audio uses sounddevice. On Android, turn the screen to landscape and tap START / RETRY AUDIO. Wait for the stereo output status.

Your first transition
Choose Load on deck A, select a track and press Play. Move the crossfader left to hear A. Load another track on B, press Sync on B to match its tempo, and start B. Move the crossfader gradually to the right. VOL adjusts one deck and MST adjusts the whole mix. Use PANIC to stop playback, drums and automatic mixing.

Tracks and the DJ Crate
Use + Tracks to add individual files or FOLDER to include music from a folder and its subfolders. Select a row and use the left or right arrow button to load it onto the visible deck on that side. Type part of a name in Search, cycle SORT to change the order, or enable KEY MATCH to filter for compatible keys. Save and Open store and restore a crate as JSON. Keep the referenced audio files in place.

Decks, tempo and cues
A, C, E and G share the left side. B, D, F and H share the right. Selecting a letter changes which deck you control. A hidden deck can keep playing. The waveform shows position, the BPM readout shows tempo, the key badge uses Camelot notation and E indicates estimated energy. Tap TAP repeatedly to estimate tempo. Use the BPM slider for speed and the -1 and +1 buttons for semitone steps. Speed changes also affect pitch in the live audio engine.
Use IN, BLD, DRP and OUT to jump to estimated intro, buildup, drop and outro positions. Use SET and a cue button to replace that cue at the current position. In PRO FX / CUES, choose a deck, enable Store cue and press a numbered cue. Clear Store cue to recall saved positions. Use SET ANALYZED BPM for a known tempo between 30 and 300 and ALIGN ESTIMATED BEAT PHASE to adjust beat alignment.

Loops and deck effects
Choose a beat length to loop a passage. Use ½ or 2x to resize it and X to exit. The 4B arrows jump four beats. Hold a ROLL button for a temporary repeat. SLIP lets the underlying timeline advance during supported performance actions. GRAB sends a loop to the sampler. Try the slicer buttons, BUILD, BRK for a vinyl brake, SPN for a spinback or ECHO-OUT for an exit.
Adjust low, mid and high EQ or sweep the filter. KILL B cuts the bass. Toggle echo, reverb, gate, flange and crush on the deck. For additional effects, select a deck in PRO FX / CUES, adjust the sliders and press APPLY EFFECTS. REVERSE changes playback direction.

Mixing and performance
CURVE changes the crossfader response. AUTO-EQ adjusts the blend during transitions. FADE moves the crossfader automatically. CONT enables continuous mixing, and AI-MIX uses crate metadata to choose a transition. Analyze the crate first for better tempo, key and energy estimates. DUCK reduces deck level for performance sounds. PFL selects a deck for cue monitoring. Available monitoring outputs depend on the audio backend.

Performance tabs
8-PAD SAMPLER triggers one-shot sounds. Use + Load on an editable pad to assign a sample. In 16-STEP DRUMS, select a preset or toggle individual steps for kick, snare, hi-hat and clap. Adjust SWING and tap the drums switch to start or stop the pattern.
In SYNTH & ARP, select a waveform and octave, adjust cutoff and play the keys. Enable ARP for rhythmic notes. Drag across XY TOUCH FX to change the filter horizontally and effect intensity vertically. Center / Reset XY restores the pad. CLUB LIGHTS displays the light show and offers a strobe switch. STAGE MODE provides larger transport, sync, crossfader and sample buttons. THEME cycles the interface colors.

Master, recording and sessions
In MASTER & SNAPSHOT, use AUTO-GAIN to balance track levels, LIMITER to control peaks, WIDE to adjust stereo width and SUB+ for additional bass. SAVE SNAPSHOT writes session settings to JSON. LOAD SNAPSHOT restores them. Played tracks appear in the setlist history and PyDJ_Setlist.txt.
To record the mix, start audio, press REC and choose a WAV destination. Press STOP REC to finish writing the file. The recorder reports the path and any dropped audio blocks.

Analyze music and plan a set
Open OFFLINE / ONLINE AI. Add tracks to the crate or load them onto decks, then press Analyze. Review the BPM, key and energy estimates. Plan set suggests a sequence using those estimates. Apply order updates the crate. Export M3U saves the sequence as an M3U8 playlist. Analysis and planning run locally without a chat model.

Ask the AI
For offline chat, start an OpenAI-compatible chat server on this device. Choose Offline local model, enter its HTTP loopback chat endpoint and exact model name, type a question and press ASK AI or Enter. For online chat, select Online and enter an available OpenAI model and your own API key. Online requests send your question, recent conversation and metadata for up to 80 analyzed tracks. Audio stays local. The key is held in memory and API charges may apply.

Separate stems or generate a remix
Open AI STUDIO or select Stems/remix in the AI window. Choose a deck with a loaded track. AI STEMS runs Demucs and writes vocals, drums, bass and other parts to the folder you choose. Use Load vocals, drums, bass or other to play a separated part on the selected deck. AI REMIX uses MusicGen to generate a 15-second variation in the chosen folder. These tools require their respective packages and models. The first model download requires internet access.

Keyboard shortcuts
Q and P toggle playback on the visible left and right decks. Keys 1–4 recall the left cues and 7, 8, 9 and 0 recall the right cues. Left and Right arrows move the crossfader. F1–F8 trigger sampler pads. Z, X, C, V, B, N and M play synth notes.

Troubleshooting
If both decks are silent, check the audio status, system output, deck volume, MST and crossfader position. Press START / RETRY AUDIO if output failed to start. For decoding errors, try a PCM WAV file. Other formats may need soundfile or FFmpeg. For startup failures, check PyDJ_startup.log beside main.py. If local chat fails, check that the server is running, its endpoint ends in the correct chat route and the model name matches the server.

(c) Copyright  Ouija Recover.
