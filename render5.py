"""
Shadow Ritual — Render v5 (Ultimate)
New tools vs v4:
  - dawdreamer FaustProcessor  → synthesized detuned-saw pads (3 voices)
  - dawdreamer FaustProcessor  → square/saw lead melody
  - dawdreamer ReverbProcessor → FreeVerb on pads + snare
  - pyroomacoustics            → real room IR convolution on drums
  - Atmosphere samples         → FX-Storm.wav underneath, Riser-Dark.wav before drops
  - Vocal chop                 → 'shadow ritual' pitched down -10st, reverbed, placed at drops
  - Vinyl crackle              → synthetic lo-fi texture
"""

import os, sys, subprocess
import numpy as np
from collections import defaultdict
from math import gcd
from scipy import signal
from scipy.signal import fftconvolve
from scipy.io import wavfile
import soundfile as sf
from pydub import AudioSegment
import mido
import pedalboard as pb
import dawdreamer as daw
import pyroomacoustics as pra

OUTPUT   = '/Users/ronantakizawa/Documents/WitchHouse_ShadowRitual'
INST     = '/Users/ronantakizawa/Documents/instruments/☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆'
SF2      = '/opt/homebrew/Cellar/fluid-synth/2.5.3/share/fluid-synth/sf2/VintageDreamsWaves-v2.sf2'
FULL_MID = os.path.join(OUTPUT, 'ShadowRitual_FULL.mid')
FIXED_MID= os.path.join(OUTPUT, 'ShadowRitual_FIXED.mid')
VOCAL_AIFF= os.path.join(OUTPUT, 'vocal_raw.aiff')
OUT_WAV  = os.path.join(OUTPUT, 'ShadowRitual_NoMelody.wav')
OUT_MP3  = os.path.join(OUTPUT, 'ShadowRitual_NoMelody.mp3')

SR      = 44100
NYQ     = SR / 2.0
BPM     = 118
BEAT    = 60.0 / BPM          # seconds per beat
BAR     = BEAT * 4            # seconds per bar
NBARS   = 76
SONG    = NBARS * BAR         # total song length in seconds
NSAMP   = int((SONG + 4.0) * SR)   # +4s for reverb tail

rng = np.random.RandomState(42)

# ─── helpers ────────────────────────────────────────────────────────────────

def load_sample(path):
    data, orig_sr = sf.read(path, dtype='float32', always_2d=True)
    mono = data.mean(axis=1)
    if orig_sr != SR:
        g = gcd(SR, orig_sr)
        mono = signal.resample_poly(mono, SR // g, orig_sr // g)
    return mono.astype(np.float32)

def mix_in(L, R, snd, start, vol=1.0, pan=0.0):
    end = min(start + len(snd), NSAMP)
    chunk = snd[:end - start] * vol
    pr = (pan + 1.0) / 2.0
    L[start:end] += chunk * (1 - pr) * 2
    R[start:end] += chunk * pr * 2

def apply_pb(arr2ch, board):
    out = board(arr2ch.T.astype(np.float32), SR)
    return out.T.astype(np.float32)

def midi_to_hz(n):
    return 440.0 * (2 ** ((n - 69) / 12.0))

def parse_track(mid_path, track_idx):
    """Return (start_sec, note, vel, dur_sec) for all notes in a MIDI track."""
    mid = mido.MidiFile(mid_path)
    tpb = mid.ticks_per_beat
    tempo = 500000
    for msg in mid.tracks[0]:
        if msg.type == 'set_tempo':
            tempo = msg.tempo
            break
    active, result = {}, []
    ticks = 0
    for msg in mid.tracks[track_idx]:
        ticks += msg.time
        t = mido.tick2second(ticks, tpb, tempo)
        if msg.type == 'note_on' and msg.velocity > 0:
            active[msg.note] = (t, msg.velocity)
        elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
            if msg.note in active:
                s, v = active.pop(msg.note)
                if t - s > 0:
                    result.append((s, msg.note, v, t - s))
    return result

def make_automation(notes, release_gap=0.015):
    """
    Build sample-rate automation arrays (freq, gate, gain) for a mono FAUST voice.
    A brief gate-off gap before each note triggers the ADSR re-attack.
    freq_arr is forward-filled with the last active note's pitch so the ADSR
    release always decays at the correct pitch (not the 440 Hz default = A4).
    """
    gap = int(release_gap * SR)
    freq_arr = np.zeros(NSAMP, dtype=np.float32)
    gate_arr = np.zeros(NSAMP, dtype=np.float32)
    gain_arr = np.ones(NSAMP, dtype=np.float32)
    for start_sec, note, vel, dur_sec in notes:
        s = int(start_sec * SR)
        e = min(int((start_sec + dur_sec) * SR), NSAMP)
        hz = midi_to_hz(note)
        freq_arr[max(0, s - gap):e] = hz
        gate_arr[s:e] = 1.0
        gain_arr[s:e] = vel / 127.0
    # Forward-fill: carry last note frequency through rests so release
    # decays at the correct pitch instead of snapping to 440 Hz (A4).
    last = midi_to_hz(60)  # fallback C4
    for i in range(NSAMP):
        if freq_arr[i] > 0:
            last = freq_arr[i]
        else:
            freq_arr[i] = last
    return freq_arr, gate_arr, gain_arr


def humanize_notes(notes, timing_ms=12, vel_range=8):
    """Add subtle timing and velocity jitter to melody notes."""
    result = []
    jitter_samp = timing_ms / 1000.0
    for start, note, vel, dur in notes:
        t_jitter = rng.uniform(-jitter_samp, jitter_samp)
        v_jitter = rng.randint(-vel_range, vel_range + 1)
        result.append((max(0, start + t_jitter), note,
                        int(np.clip(vel + v_jitter, 1, 127)), dur))
    return result

def faust_render(dsp_string, freq_arr, gate_arr, gain_arr, vol=1.0):
    """Render a single FAUST voice using audio-rate automation. Returns (NSAMP, 2)."""
    engine = daw.RenderEngine(SR, 512)
    synth = engine.make_faust_processor('s')
    synth.set_dsp_string(dsp_string)
    ok = synth.compile()
    if not ok:
        raise RuntimeError('FAUST compile failed')
    synth.set_automation('/dawdreamer/freq', freq_arr)
    synth.set_automation('/dawdreamer/gate', gate_arr)
    synth.set_automation('/dawdreamer/gain', gain_arr)
    engine.load_graph([(synth, [])])
    engine.render(NSAMP / SR)
    audio = synth.get_audio()  # (2, NSAMP)
    return (audio.T * vol).astype(np.float32)

def separate_voices(notes):
    """Split polyphonic notes into mono voice lines by pitch within each time group."""
    groups = defaultdict(list)
    for n in notes:
        key = round(n[0] * 20) / 20   # 50 ms bucket
        groups[key].append(n)
    voices = [[], [], []]
    for key in sorted(groups):
        chord = sorted(groups[key], key=lambda x: x[1])
        for i, n in enumerate(chord[:3]):
            voices[i].append(n)
    return voices

# ─── FAUST DSP strings ───────────────────────────────────────────────────────

PAD_DSP = """
import("stdfaust.lib");
freq = hslider("freq[unit:Hz]", 440, 0.001, 20000, 0.001);
gain = hslider("gain", 1, 0, 1, 0.01);
gate = button("gate");
osc = (os.sawtooth(freq)
     + os.sawtooth(freq * 1.009)
     + os.sawtooth(freq * 0.991)
     + os.sawtooth(freq * 1.018)
     + os.sawtooth(freq * 0.982)) * 0.2;
env  = en.adsr(0.55, 0.35, 0.60, 2.5, gate);
lfo  = os.osc(0.14) * 0.5 + 0.5;
cutoff = 1300.0 + lfo * 1800.0;
process = osc * env * gain * 0.42 : fi.lowpass(2, cutoff) <: _, _;
"""

LEAD_DSP = """
import("stdfaust.lib");
freq = hslider("freq[unit:Hz]", 440, 0.001, 20000, 0.001);
gain = hslider("gain", 1, 0, 1, 0.01);
gate = button("gate");
osc  = os.osc(freq) * 0.70
     + os.osc(freq * 2.0) * 0.20
     + os.osc(freq * 0.5) * 0.10;
trem = os.osc(4.2) * 0.07 + 0.93;
env  = en.adsr(0.10, 0.30, 0.60, 1.4, gate);
process = osc * trem * env * gain * 0.40 : fi.lowpass(2, 5000.0) <: _, _;
"""

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 0 — Fix MIDI (strip duplicate tempo events)
# ═══════════════════════════════════════════════════════════════════════════════
print('Step 0: Fixing MIDI …')
mid = mido.MidiFile(FULL_MID)
new_t0 = mido.MidiTrack()
seen_tempo = False
for msg in mid.tracks[0]:
    if msg.type == 'set_tempo':
        if not seen_tempo:
            new_t0.append(mido.MetaMessage('set_tempo', tempo=msg.tempo, time=0))
            seen_tempo = True
    else:
        new_t0.append(msg)
mid.tracks[0] = new_t0
mid.save(FIXED_MID)
print(f'  ✓  FIXED_MID saved  ({len(mid.tracks)} tracks)')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 1 — Load Juicy Jules samples
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 1: Loading Juicy Jules samples …')
KICK    = load_sample(f'{INST}/☆ Kicks/Kick - Deep.wav')
SNARE   = load_sample(f'{INST}/☆ Claps/Clap - Slow.wav')
HH_CL   = load_sample(f'{INST}/☆ Closed Hats/HH - 1.wav')
HH_OP   = load_sample(f'{INST}/☆ Open Hats/OH - Long.wav')
CRASH   = load_sample(f'{INST}/☆ Crashes/Crash - Classic.wav')
BASS_808= load_sample(f'{INST}/☆ 808s/808 - Dark.wav')
SHAKER  = load_sample(f'{INST}/☆ Percs/Perc - Flick.wav')
STORM   = load_sample(f'{INST}/☆ FX/FX - Storm.wav')
RISER   = load_sample(f'{INST}/☆ Risers/Riser - Dark.wav')

# pitch hi-hats down
HH_CL = pb.Pedalboard([pb.PitchShift(semitones=-4)])(HH_CL[np.newaxis,:], SR)[0]
HH_OP = pb.Pedalboard([pb.PitchShift(semitones=-3)])(HH_OP[np.newaxis,:], SR)[0]
print(f'  Kick={len(KICK)/SR:.2f}s  Snare={len(SNARE)/SR:.2f}s  808={len(BASS_808)/SR:.2f}s')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 2 — Drums  (real samples + pyroomacoustics room IR)
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 2: Building drum track + room acoustics …')

# Build room IR with pyroomacoustics (small dark room)
room = pra.ShoeBox([4.2, 3.5, 2.6], fs=SR,
                   materials=pra.Material(0.28), max_order=4)
room.add_source([2.0, 1.75, 1.0])
room.add_microphone(np.array([[2.6, 2.0, 1.3]]).T)
room.compute_rir()
room_ir = np.array(room.rir[0][0], dtype=np.float32)
room_ir = room_ir[:int(SR * 0.28)]
room_ir /= (np.abs(room_ir).max() + 1e-9)
print(f'  Room IR: {len(room_ir)/SR*1000:.0f} ms')

drum_L    = np.zeros(NSAMP, dtype=np.float32)
drum_R    = np.zeros(NSAMP, dtype=np.float32)
snare_L   = np.zeros(NSAMP, dtype=np.float32)  # separate snare bus for delay
snare_R   = np.zeros(NSAMP, dtype=np.float32)
kick_env  = np.zeros(NSAMP, dtype=np.float32)

drum_events = parse_track(FIXED_MID, 1)

# Inject ghost-snare fills every 4 bars in drop sections
DROP_SECTIONS = [(12, 28), (28, 44), (52, 68)]
fill_events = []
for s_bar, e_bar in DROP_SECTIONS:
    for bar in range(s_bar, e_bar - 1, 4):
        fb = bar + 3          # last bar of each 4-bar group
        if fb >= e_bar:
            continue
        bt = fb * BAR         # time in seconds of that bar's start
        for off, vbase in [(2.75, 48), (3.25, 55), (3.5, 62), (3.75, 68)]:
            fill_events.append((bt + off * BEAT, 38,
                                int(np.clip(vbase + rng.randint(-5,6), 1, 127)), 0.08))

all_drum_events = sorted(drum_events + fill_events, key=lambda x: x[0])

pan_toggle  = False
snare_count = 0
MAX_JITTER  = int(0.014 * SR)   # ±14 ms humanization for hats/snares

for sec, note, vel, _ in all_drum_events:
    base_start = int(sec * SR)
    if base_start >= NSAMP:
        continue
    g = vel / 127.0

    if note == 36:   # Kick — kept tight, no jitter
        snd = KICK * g
        e = min(base_start + len(snd), NSAMP)
        chunk = snd[:e-base_start]
        kick_env[base_start:e] += np.abs(chunk)
        drum_L[base_start:e]   += chunk * 0.95
        drum_R[base_start:e]   += chunk * 0.95

    elif note == 38:   # Snare — slight jitter, velocity variation
        snare_count += 1
        jitter = rng.randint(-MAX_JITTER // 2, MAX_JITTER // 2 + 1)
        start  = int(np.clip(base_start + jitter, 0, NSAMP - 1))
        v = g * (0.88 if snare_count % 2 == 0 else 0.95) * rng.uniform(0.94, 1.06)
        snd = SNARE * v
        e = min(start + len(snd), NSAMP)
        drum_L[start:e] += snd[:e-start] * 0.95
        drum_R[start:e] += snd[:e-start] * 0.95
        # Also feed dry snare into snare delay bus
        snare_L[start:e] += snd[:e-start] * 0.90
        snare_R[start:e] += snd[:e-start] * 0.90

    elif note == 42:   # Closed HH — pan + jitter
        pan_toggle = not pan_toggle
        jitter = rng.randint(-MAX_JITTER, MAX_JITTER + 1)
        start  = int(np.clip(base_start + jitter, 0, NSAMP - 1))
        v = g * rng.uniform(0.68, 0.96)
        snd = HH_CL * v
        pr  = 0.62 if pan_toggle else 0.38
        e   = min(start + len(snd), NSAMP)
        ch  = snd[:e-start] * 0.60
        drum_L[start:e] += ch * (1-pr)*2
        drum_R[start:e] += ch * pr*2

    elif note == 46:   # Open HH — slight jitter
        jitter = rng.randint(-MAX_JITTER // 2, MAX_JITTER // 2 + 1)
        start  = int(np.clip(base_start + jitter, 0, NSAMP - 1))
        v = g * rng.uniform(0.65, 0.88) * 0.90
        snd = HH_OP * v
        e   = min(start + len(snd), NSAMP)
        drum_L[start:e] += snd[:e-start] * 0.55
        drum_R[start:e] += snd[:e-start] * 0.45

    elif note == 49:   # Crash
        snd = CRASH * g * 0.65
        e   = min(base_start + len(snd), NSAMP)
        drum_L[base_start:e] += snd[:e-base_start] * 0.48
        drum_R[base_start:e] += snd[:e-base_start] * 0.52

# Shaker on 16th notes in drops
sx = BEAT / 4.0
for rs, re in [(12*BAR, 28*BAR), (28*BAR, 44*BAR), (52*BAR, 68*BAR)]:
    t, i = rs, 0
    while t < re:
        v = (0.30 if i%2==0 else 0.20) * rng.uniform(0.88, 1.12)
        snd = SHAKER * v
        s = int(t * SR)
        e = min(s + len(snd), NSAMP)
        pr = 0.50 + rng.uniform(-0.08, 0.08)
        drum_L[s:e] += snd[:e-s] * (1-pr)*2
        drum_R[s:e] += snd[:e-s] * pr*2
        t += sx; i += 1

# Apply room IR to drums (15% wet)
dl_room = fftconvolve(drum_L, room_ir, mode='full')[:NSAMP]
dr_room = fftconvolve(drum_R, room_ir, mode='full')[:NSAMP]
drum_L = drum_L * 0.85 + dl_room * 0.15
drum_R = drum_R * 0.85 + dr_room * 0.15

# Snare delay bus — dotted-8th echo (witch house signature)
dotted_8th = BEAT * 0.75
snare_delay_board = pb.Pedalboard([
    pb.Delay(delay_seconds=dotted_8th, feedback=0.28, mix=1.0),
    pb.Reverb(room_size=0.68, damping=0.60, wet_level=0.45, dry_level=0.55),
    pb.LowpassFilter(cutoff_frequency_hz=8000),
    pb.Gain(gain_db=-4.0),
])
snare_stereo = np.stack([snare_L, snare_R], axis=1)
snare_delay  = apply_pb(snare_stereo, snare_delay_board)
# Mix delay echo back at 32% behind the main drum bus
drum_L += snare_delay[:, 0] * 0.32
drum_R += snare_delay[:, 1] * 0.32

drum_stereo = np.stack([drum_L, drum_R], axis=1)
drum_board = pb.Pedalboard([
    pb.Reverb(room_size=0.32, damping=0.72, wet_level=0.16, dry_level=1.0),
    pb.Compressor(threshold_db=-14, ratio=3.5, attack_ms=4, release_ms=120),
    pb.Gain(gain_db=2.5),
    pb.Limiter(threshold_db=-1.5),
])
drum_stereo = apply_pb(drum_stereo, drum_board)
print(f'  ✓  {len(all_drum_events)} drum events (+fills), room IR, snare delay applied')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 3 — 808 bass
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 3: Building 808 bass …')
CHORD_ROOTS = [('F',17), ('Db',13), ('Eb',15), ('F',17)]
pitched_808 = {}
for name, st in CHORD_ROOTS:
    if st not in pitched_808:
        board = pb.Pedalboard([
            pb.PitchShift(semitones=st),
            pb.LowpassFilter(cutoff_frequency_hz=280),
            pb.Gain(gain_db=3.0),
        ])
        pitched_808[st] = board(BASS_808[np.newaxis,:], SR)[0]
        print(f'  808 +{st}st ({name}): {len(pitched_808[st])/SR:.2f}s')

bass_L = np.zeros(NSAMP, dtype=np.float32)
bass_R = np.zeros(NSAMP, dtype=np.float32)

def place_bass(bar, st, vel=0.88):
    snd = pitched_808[st]
    trim = int(BEAT * 1.6 * SR)
    s = snd[:trim].copy()
    fade_n = len(s) - (len(s) - trim//5)
    s[-(trim//5):] *= np.linspace(1, 0, len(s[-(trim//5):]))
    s1 = int(bar * BAR * SR)
    for offset, v in [(0, vel), (1.5 * BEAT, vel * 0.82)]:
        pos = s1 + int(offset * SR)
        e = min(pos + len(s), NSAMP)
        ch = s[:e-pos] * v
        bass_L[pos:e] += ch * 0.95
        bass_R[pos:e] += ch * 0.95

for bar in range(8, 12):
    place_bass(bar, CHORD_ROOTS[(bar-8)%4][1], vel=0.55)
for bar in range(12, 28):
    place_bass(bar, CHORD_ROOTS[(bar-12)%4][1])
for bar in range(28, 44):
    place_bass(bar, CHORD_ROOTS[(bar-28)%4][1])
for bar in range(52, 68):
    place_bass(bar, CHORD_ROOTS[(bar-52)%4][1])
for i, bar in enumerate(range(68, 73)):
    place_bass(bar, CHORD_ROOTS[(bar-68)%4][1], vel=max(0.2, 0.80-i*0.15))

bass_stereo = np.stack([bass_L, bass_R], axis=1)

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 4 — Sidechain (kick → bass + pads)
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 4: Sidechain …')
smooth = int(SR * 0.012)
sc_env = np.convolve(kick_env, np.ones(smooth)/smooth, mode='same')
sc_env /= sc_env.max() + 1e-9
sc_gain = np.clip(1.0 - sc_env * 0.65, 0.35, 1.0)
bass_stereo[:,0] *= sc_gain
bass_stereo[:,1] *= sc_gain
bass_board = pb.Pedalboard([
    pb.HighpassFilter(cutoff_frequency_hz=35),
    pb.LowpassFilter(cutoff_frequency_hz=220),
    pb.Compressor(threshold_db=-12, ratio=4.0, attack_ms=6, release_ms=200),
    pb.Gain(gain_db=3.0),
    pb.Limiter(threshold_db=-2.0),
])
bass_stereo = apply_pb(bass_stereo, bass_board)
print('  ✓  Bass sidechained')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 4b — Sub bass (pure sine, one octave below 808 roots)
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 4b: Sub bass …')
# F1=43.65 Hz, Db1=34.65 Hz, Eb1=38.89 Hz
SUB_FREQS = {'F': 43.65, 'Db': 34.65, 'Eb': 38.89}
SUB_ROOTS = [('F', 17), ('Db', 13), ('Eb', 15), ('F', 17)]

sub_L = np.zeros(NSAMP, dtype=np.float32)
sub_R = np.zeros(NSAMP, dtype=np.float32)

def place_sub(bar, root_name, vel=0.70):
    freq = SUB_FREQS[root_name]
    dur  = BAR + 0.05           # one bar + small overlap
    n    = int(dur * SR)
    t    = np.linspace(0, dur, n, endpoint=False)
    wave = (np.sin(2 * np.pi * freq * t) * vel).astype(np.float32)
    fade = int(SR * 0.025)      # 25 ms fade in/out to avoid clicks
    wave[:fade]  *= np.linspace(0, 1, fade)
    wave[-fade:] *= np.linspace(1, 0, fade)
    s = int(bar * BAR * SR)
    e = min(s + n, NSAMP)
    sub_L[s:e] += wave[:e-s]
    sub_R[s:e] += wave[:e-s]

for bar in range(12, 28):
    place_sub(bar, SUB_ROOTS[(bar-12)%4][0])
for bar in range(28, 44):
    place_sub(bar, SUB_ROOTS[(bar-28)%4][0])
for bar in range(52, 68):
    place_sub(bar, SUB_ROOTS[(bar-52)%4][0])
for i, bar in enumerate(range(68, 73)):
    place_sub(bar, SUB_ROOTS[(bar-68)%4][0], vel=max(0.15, 0.65-i*0.13))

# Keep only sub frequencies — simple 2nd-order LPF at 90 Hz (stable)
b_sub, a_sub = signal.butter(2, 90/NYQ, 'low')
sub_L = signal.lfilter(b_sub, a_sub, sub_L).astype(np.float32)
sub_R = signal.lfilter(b_sub, a_sub, sub_R).astype(np.float32)
# Clip any numerical runaway before sidechain
sub_L = np.clip(sub_L, -1.0, 1.0)
sub_R = np.clip(sub_R, -1.0, 1.0)
sub_L *= sc_gain * 0.5 + 0.5   # lighter sidechain than 808
sub_R *= sc_gain * 0.5 + 0.5
sub_stereo = np.stack([sub_L, sub_R], axis=1)
print(f'  ✓  Sub bass rendered  max={np.abs(sub_stereo).max():.3f}')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 5 — Synthesize PADS with dawdreamer FAUST (3-voice detuned saws)
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 5: Synthesizing PADS with FAUST (detuned saws) …')
chord_notes = parse_track(FIXED_MID, 3)
voices = separate_voices(chord_notes)

pad_buf = np.zeros((NSAMP, 2), dtype=np.float32)
for vi, voice in enumerate(voices):
    if not voice:
        continue
    freq_a, gate_a, gain_a = make_automation(voice)
    audio = faust_render(PAD_DSP, freq_a, gate_a, gain_a, vol=0.72)
    pad_buf += audio[:NSAMP]
    print(f'  Voice {vi+1}: {len(voice)} notes  max={np.abs(audio).max():.3f}')

# Sidechain pads gently to kick
pad_buf[:,0] *= (sc_gain * 0.35 + 0.65)
pad_buf[:,1] *= (sc_gain * 0.35 + 0.65)

# Pad FX bus: phaser + dawdreamer FreeVerb + pedalboard chain
pad_reverb_board = pb.Pedalboard([
    pb.Phaser(rate_hz=0.25, mix=0.30),
    pb.Reverb(room_size=0.80, damping=0.50, wet_level=0.42, dry_level=0.85, width=0.95),
    pb.LowpassFilter(cutoff_frequency_hz=13000),
    pb.Compressor(threshold_db=-16, ratio=2.5, attack_ms=25, release_ms=400),
    pb.Gain(gain_db=1.5),
])
pad_buf = apply_pb(pad_buf, pad_reverb_board)
print(f'  ✓  Pads rendered  max={np.abs(pad_buf).max():.3f}')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 6 — Synthesize LEAD MELODY with dawdreamer FAUST
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 6: Synthesizing LEAD MELODY with FAUST (square/saw) …')
mel_notes  = parse_track(FIXED_MID, 4)
mel_var    = parse_track(FIXED_MID, 5)
all_mel    = humanize_notes(sorted(mel_notes + mel_var, key=lambda x: x[0]),
                            timing_ms=11, vel_range=7)

freq_a, gate_a, gain_a = make_automation(all_mel)
lead_buf = faust_render(LEAD_DSP, freq_a, gate_a, gain_a, vol=0.80)[:NSAMP]

lead_board = pb.Pedalboard([
    pb.Delay(delay_seconds=BEAT * 0.75, feedback=0.28, mix=0.22),
    pb.Reverb(room_size=0.65, damping=0.60, wet_level=0.35, dry_level=0.90, width=0.85),
    pb.Distortion(drive_db=4.5),
    pb.LowpassFilter(cutoff_frequency_hz=11000),
    pb.Compressor(threshold_db=-14, ratio=2.5, attack_ms=15, release_ms=300),
    pb.Gain(gain_db=2.0),
])
lead_buf = apply_pb(lead_buf, lead_board)
print(f'  ✓  Lead rendered  notes={len(all_mel)}  max={np.abs(lead_buf).max():.3f}')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 7 — Atmosphere: Storm FX + Risers before drops
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 7: Atmosphere samples …')
atmos_L = np.zeros(NSAMP, dtype=np.float32)
atmos_R = np.zeros(NSAMP, dtype=np.float32)

# Storm FX: loop quietly under the entire song
storm_vol = 0.045
storm_len = len(STORM)
for i in range(0, NSAMP, storm_len):
    e = min(i + storm_len, NSAMP)
    chunk = STORM[:e-i] * storm_vol
    # fade in over first 3 seconds
    if i == 0:
        fade_n = min(int(SR * 3), len(chunk))
        chunk[:fade_n] *= np.linspace(0, 1, fade_n)
    atmos_L[i:e] += chunk * 0.52
    atmos_R[i:e] += chunk * 0.48

# Riser - Dark before each drop (bars 12, 28, 52)
riser_vol = 0.55
for drop_bar in [12, 28, 52]:
    drop_start = int(drop_bar * BAR * SR)
    riser_start = max(0, drop_start - len(RISER))
    e = min(riser_start + len(RISER), NSAMP)
    chunk = RISER[:e-riser_start] * riser_vol
    atmos_L[riser_start:e] += chunk * 0.50
    atmos_R[riser_start:e] += chunk * 0.50

print(f'  ✓  Storm looped, 3 risers placed')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 8 — Vocal chops: Juicy Jules FX - Uhh + Ugh, pitched down
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 8: Processing vocal chops (Juicy Jules FX) …')
vocal_buf = np.zeros((NSAMP, 2), dtype=np.float32)

UHH_PATH = f'{INST}/☆ FX/FX - Uhh.wav'
UGH_PATH = f'{INST}/☆ FX/FX - Ugh.wav'

def process_vox(path, semitones, gain_db=3.0):
    raw = load_sample(path)
    board = pb.Pedalboard([
        pb.PitchShift(semitones=semitones),
        pb.Reverb(room_size=0.88, damping=0.50, wet_level=0.65, dry_level=0.45, width=1.0),
        pb.Distortion(drive_db=5.0),
        pb.LowpassFilter(cutoff_frequency_hz=7000),
        pb.Gain(gain_db=gain_db),
    ])
    proc = board(raw[np.newaxis,:], SR)[0].astype(np.float32)
    peak = np.abs(proc).max()
    return (proc / (peak + 1e-9) * 0.32).astype(np.float32)

def place_vox(snd, bar, beat_offset=0.0, pan=0.0, vol=1.0):
    s = int((bar * BAR + beat_offset * BEAT) * SR)
    e = min(s + len(snd), NSAMP)
    ch = snd[:e-s] * vol
    pr = (pan + 1.0) / 2.0
    vocal_buf[s:e, 0] += ch * (1-pr) * 2
    vocal_buf[s:e, 1] += ch * pr * 2

if os.path.exists(UHH_PATH) and os.path.exists(UGH_PATH):
    uhh = process_vox(UHH_PATH, semitones=-8)
    ugh = process_vox(UGH_PATH, semitones=-7)

    # Drop A: Uhh on bar 13 (hard left), Ugh on bar 15 beat 2 (right)
    place_vox(uhh, 13, pan=-0.40)
    place_vox(ugh, 15, beat_offset=1.5, pan=0.35, vol=0.75)

    # Drop B: swap panning, place slightly earlier in bar
    place_vox(ugh, 29, pan=-0.30)
    place_vox(uhh, 31, beat_offset=2.0, pan=0.45, vol=0.70)

    # Drop A Return: both together, center
    place_vox(uhh, 53, pan=-0.20)
    place_vox(ugh, 53, beat_offset=0.5, pan=0.20, vol=0.80)

    # Breakdown: quiet, reversed Uhh as texture
    uhh_rev = uhh[::-1].copy()
    place_vox(uhh_rev, 46, pan=0.0, vol=0.35)

    print(f'  ✓  Uhh+Ugh chops placed (Uhh={len(uhh)/SR:.2f}s  Ugh={len(ugh)/SR:.2f}s)')
else:
    print('  ⚠  Juicy Jules FX samples not found, skipping')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 9 — Vinyl crackle texture
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 9: Vinyl crackle …')
crackle = rng.randn(NSAMP).astype(np.float32) * 0.007
b_cr, a_cr = signal.butter(3, 7000/NYQ, 'low')
crackle = signal.lfilter(b_cr, a_cr, crackle).astype(np.float32)
# Occasional pops
for _ in range(80):
    pos = rng.randint(0, NSAMP - 1000)
    n = int(SR * 0.003)
    crackle[pos:pos+n] += (rng.randn(n) * 0.04).astype(np.float32)
crackle_stereo = np.stack([crackle, crackle], axis=1)
print('  ✓  Crackle generated')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 10 — Final mix
# ═══════════════════════════════════════════════════════════════════════════════
print('\nStep 10: Final mix …')
atmos_stereo = np.stack([atmos_L, atmos_R], axis=1)
mix = (drum_stereo   * 0.80 +
       bass_stereo   * 0.75 +
       sub_stereo    * 0.90 +
       pad_buf       * 0.70 +
       lead_buf      * 0.00 +   # muted — re-record over NoMelody version
       vocal_buf     * 0.90 +
       atmos_stereo  * 0.90 +
       crackle_stereo * 0.85)

# ── Breakdown filter automation (bars 44–52) ────────────────────────────────
# Sweep a LPF from open → 420 Hz as we enter, back out as we exit.
print('  Applying breakdown filter sweep …')
BS = int(44 * BAR * SR)
BE = int(52 * BAR * SR)
fade_n = min(int(SR * 1.8), (BE - BS) // 3)  # 1.8 s crossfade each side

b_dk, a_dk = signal.butter(4, 420 / NYQ, 'low')
ml_filt = signal.lfilter(b_dk, a_dk, mix[BS:BE, 0]).astype(np.float32)
mr_filt = signal.lfilter(b_dk, a_dk, mix[BS:BE, 1]).astype(np.float32)

env = np.ones(BE - BS, dtype=np.float32)
env[:fade_n]  = np.linspace(0, 1, fade_n)   # sweep in
env[-fade_n:] = np.linspace(1, 0, fade_n)   # sweep out
mix[BS:BE, 0] = mix[BS:BE, 0] * (1 - env) + ml_filt * env
mix[BS:BE, 1] = mix[BS:BE, 1] * (1 - env) + mr_filt * env
print('  ✓  Breakdown filter sweep applied')

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 11 — Master chain
# ═══════════════════════════════════════════════════════════════════════════════
print('Step 11: Master chain …')
master_board = pb.Pedalboard([
    pb.HighpassFilter(cutoff_frequency_hz=28),
    pb.LowpassFilter(cutoff_frequency_hz=17000),
    pb.Bitcrush(bit_depth=22),
    pb.Compressor(threshold_db=-10, ratio=2.0, attack_ms=30, release_ms=300),
    pb.Gain(gain_db=2.0),
    pb.Chorus(rate_hz=0.4, mix=0.08),
    pb.Limiter(threshold_db=-0.8),
])
mix = apply_pb(mix, master_board)
trim = int((SONG + 2.0) * SR)
mix = mix[:trim]

# ═══════════════════════════════════════════════════════════════════════════════
# STEP 12 — Export
# ═══════════════════════════════════════════════════════════════════════════════
print('Step 12: Exporting …')
out_i16 = (mix * 32767).clip(-32767, 32767).astype(np.int16)
wavfile.write(OUT_WAV, SR, out_i16)
print(f'  ✓  WAV: {os.path.getsize(OUT_WAV)/1e6:.1f} MB')

seg = AudioSegment.from_wav(OUT_WAV)
seg.export(OUT_MP3, format='mp3', bitrate='192k', tags={
    'title': 'Shadow Ritual', 'artist': 'Claude Code',
    'album': 'Witch House', 'genre': 'Witch House',
})
m, s = divmod(int(len(seg)/1000), 60)
print(f'  ✓  MP3: {os.path.getsize(OUT_MP3)/1e6:.1f} MB  |  {m}:{s:02d}')
print('\nDone!')
