# Shadow Ritual 🖤

A fully programmatic **witch house** beat generated entirely in Python using music21, dawdreamer (FAUST synthesis), real drum samples, and a pedalboard effects chain.

**Key:** F minor | **BPM:** 118 | **Length:** ~2:36

---

## Research

Before writing any code, YouTube video transcripts were fetched from three witch house production tutorials using the `mcp__youtube-transcript` tool. Key takeaways that directly shaped the arrangement:

| Video | Key Insights Applied |
|-------|---------------------|
| [How to Make Witch House](https://www.youtube.com/watch?v=fP1b6a23qXs) | F minor key, 118 BPM, slow trap drum pattern (kick 1+3, snare 2+4), heavy reverb tail, detuned sawtooth pads |
| [Witch House Beat Tutorial](https://www.youtube.com/watch?v=IBWh0SIaW1k) | 808 bass sidechain to kick, pitched-down hi-hats (−4 semitones), open hat on beat 4.5, snare delay (dotted 8th) as signature texture |
| [Making a Witch House Track](https://www.youtube.com/watch?v=3xkAqFPvYhA) | Fm→Dbmaj→Ebmaj→Fm chord progression, every-7th-snare pitch variant (Crim3s technique), tape saturation + bitcrush on master, vocal chops pitched down 7–10 semitones |

---

## Song Structure

| Bars | Section | Description |
|------|---------|-------------|
| 1–8 | Intro | Detuned-saw pads only |
| 9–12 | Pre-Drop | 808 bass enters + snare roll buildup |
| 13–28 | Drop A | Full: drums + bass + lead melody + pads |
| 29–44 | Drop B | 16th hi-hats + melody variation |
| 45–52 | Breakdown | Sparse hi-hat + pads only |
| 53–68 | Drop A Return | Full arrangement |
| 69–76 | Outro | Fade out |

**Chord progression (repeats every 4 bars):** Fm → Dbmaj → Ebmaj → Fm

---

## How to Replicate

### 1. System dependencies

```bash
# macOS (Homebrew)
brew install fluid-synth ffmpeg

# Linux (apt)
sudo apt-get install fluidsynth ffmpeg
```

### 2. Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Drum sample kit

The render script uses the **Juicy Jules – Stardust** sample kit. Update the `INST` path at the top of `render5.py` to point to your copy:

```python
INST = '/path/to/your/☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆'
```

Samples used:
- `☆ Kicks/Kick - Deep.wav`
- `☆ Claps/Clap - Slow.wav`
- `☆ Closed Hats/HH - 1.wav`
- `☆ Open Hats/OH - Long.wav`
- `☆ Crashes/Crash - Classic.wav`
- `☆ 808s/808 - Dark.wav`
- `☆ Percs/Perc - Flick.wav`
- `☆ FX/FX - Storm.wav`
- `☆ Risers/Riser - Dark.wav`

### 4. SoundFont (for FluidSynth — used only if you run older render scripts)

The main render (`render5.py`) uses FAUST synthesis and does **not** require a SoundFont. If you want to run the legacy renders, update `SF2` to a GM SoundFont path (e.g. `FluidR3_GM.sf2`).

### 5. Generate MIDI stems

```bash
python compose.py
```

Outputs:
- `ShadowRitual_FULL.mid` — all 5 tracks
- `ShadowRitual_drums.mid`
- `ShadowRitual_bass.mid`
- `ShadowRitual_chords.mid`
- `ShadowRitual_melody.mid`
- `ShadowRitual_melody_variation.mid`

### 6. Render to WAV + MP3

```bash
python render5.py
```

Outputs `ShadowRitual.wav` (44.1 kHz 16-bit stereo) and `ShadowRitual.mp3` (192 kbps).

### 7. Render instrumental (melody muted) for overdubbing

```python
# In render5.py, find the final mix line and set lead_buf to 0:
mix = (drum_stereo * 0.80 +
       bass_stereo * 0.75 +
       pad_buf     * 0.70 +
       lead_buf    * 0.00 +   # ← muted
       ...)
# Also change OUT_WAV / OUT_MP3 to a _NoMelody filename
```

---

## Signal Chain

```
compose.py  →  ShadowRitual_FULL.mid
                     │
                     ▼
             render5.py
             ├── Drums
             │   ├── Juicy Jules WAV samples (kick/snare/hat/crash)
             │   ├── pyroomacoustics room IR (4.2×3.5×2.6 m)
             │   ├── Ghost-snare fills every 4 bars
             │   ├── ±14 ms humanization jitter on hats/snares
             │   ├── Dotted-8th snare delay (witch house signature)
             │   └── Drum bus: Reverb → Compressor → Limiter
             │
             ├── 808 Bass
             │   ├── 808-Dark.wav pitched via PedalBoard PitchShift
             │   ├── Syncopated: beat 1 + beat 2.5
             │   └── Sidechain ducked by kick envelope (−65%)
             │
             ├── Pads  (dawdreamer FAUST — 3 detuned-saw voices)
             │   ├── 5-oscillator unison (±0.9%, ±1.8% detune)
             │   ├── Slow LFO on filter cutoff (0.14 Hz, 1300–3100 Hz)
             │   ├── ADSR: 0.55s attack / 2.5s release
             │   └── Phaser → FreeVerb (room 0.80) → Compressor
             │
             ├── Lead Melody  (dawdreamer FAUST — square+saw mono)
             │   ├── ±11 ms timing humanization per note
             │   ├── ±7 velocity humanization per note
             │   └── Dotted-8th Delay → FreeVerb → Distortion
             │
             ├── Vocal Chop
             │   ├── macOS `say "shadow ritual"` → AIFF
             │   ├── PitchShift −10 semitones
             │   └── Heavy reverb + distortion, placed at each drop
             │
             └── Atmosphere
                 ├── FX-Storm.wav looped at −27 dB
                 └── Riser-Dark.wav before each drop

Master chain: HPF(28Hz) → LPF(17kHz) → Bitcrush(22-bit) →
              Compressor → Chorus(0.4Hz) → Limiter(−0.8dB)
```

---

## Key Settings

```python
BPM   = 118
KEY   = 'F minor'          # F, G, Ab, Bb, C, Db, Eb
BARS  = 76                 # ~2:36 at 118 BPM
SR    = 44100

# Chord voicings
Fm    = ['F3', 'Ab3', 'C4']
Dbmaj = ['Db3', 'F3', 'Ab3']
Ebmaj = ['Eb3', 'G3', 'Bb3']

# FAUST pad filter LFO
lfo_rate   = 0.14   # Hz
cutoff_min = 1300   # Hz
cutoff_max = 3100   # Hz

# Snare delay
delay_time = BPM_BEAT * 0.75   # dotted 8th note
feedback   = 0.28
mix        = 0.32
```

---

## FL Studio Import

See `README.txt` for detailed FL Studio routing and plugin suggestions (3xOSC/Serum for leads, sidechain with Kickstart 2, Saturn for saturation).

---

## Dependencies Summary

| Package | Purpose |
|---------|---------|
| `music21` | MIDI composition (notes, chords, structure) |
| `mido` | MIDI post-processing (program change, channel routing) |
| `dawdreamer` | FAUST DSP synthesis (pads, lead) + FreeVerb reverb |
| `pedalboard` | Effects (PitchShift, Delay, Reverb, Distortion, Compressor, Limiter, Bitcrush) |
| `pyroomacoustics` | Room impulse response for drum acoustics |
| `soundfile` | WAV sample loading |
| `scipy` | Signal processing (filters, convolution, resampling) |
| `pydub` | MP3 export |
| `numpy` | Audio buffer arithmetic |
