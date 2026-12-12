from common import *

def extra_effects(data, effects, bpm):
    if not effects:
        return data
    x = data.astype(np.float32, copy=False) / 32768.0
    for name, amount in effects.items():
        if amount <= 0:
            continue
        a = float(amount)
        n = len(x)
        t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
        if name in ("Chorus", "Phaser", "Granular"):
            delay = (0.008 + 0.005 * np.sin(2*np.pi*0.7*t)) if name == "Chorus" else (0.001 + 0.0008*np.sin(2*np.pi*0.4*t))
            if name == "Granular":
                grain = 2048
                idx = np.minimum(n-1, (np.arange(n)//grain)*grain + (grain-1-np.arange(n)%grain))
            else:
                idx = np.maximum(0, np.arange(n) - (delay*SAMPLE_RATE).astype(int))
            x = x*(1-a*0.5) + x[idx]*a*0.5*(-1 if name == "Phaser" else 1)
        elif name in ("Pingpong", "Tape delay", "Vocal doubler"):
            delay = int(SAMPLE_RATE * (0.025 if name == "Vocal doubler" else 30/max(40,bpm)))
            if 0 < delay < n:
                y = x.copy()
                y[delay:] += x[:-delay, ::-1] * a * 0.65
                x = y/(1+a*0.3)
        elif name in ("Distortion", "Overdrive"):
            drive = 1+a*(12 if name == "Distortion" else 4)
            x = np.tanh(x*drive)/np.tanh(drive)
        elif name == "Compressor":
            level = np.max(np.abs(x), axis=1, keepdims=True)
            x *= np.minimum(1, (0.35+0.65*(1-a))/np.maximum(level,1e-6))**0.75
        elif name in ("Sidechain", "Tremolo", "Glitch"):
            phase = (t*max(40,bpm)/60) % 1
            env = phase**0.5 if name == "Sidechain" else (0.5+0.5*np.sin(2*np.pi*4*t) if name == "Tremolo" else (phase*8%1 < 0.55))
            x *= (1-a+a*env[:,None])
        elif name == "Auto pan":
            pan = np.sin(2*np.pi*0.5*t)*a
            x *= np.column_stack((1-pan,1+pan))*0.5+0.5
        elif name == "Resonance":
            k = np.ones(24,dtype=np.float32)/24
            low = np.column_stack([np.convolve(x[:,i],k,mode="same") for i in range(2)])
            x += a*(x-low)*0.8
    return np.clip(x*32768,-32768,32767).astype(np.float32)

