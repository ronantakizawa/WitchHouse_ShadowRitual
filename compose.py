"""
Shadow Ritual - Witch House Song
Key: F minor | BPM: 118 | 76 bars (~3 min)

Song Structure:
  Intro      bars  1- 8  (0-indexed  0- 7): Pad only
  Pre-Drop   bars  9-12  (0-indexed  8-11): Bass enters + snare roll
  Drop A     bars 13-28  (0-indexed 12-27): Full arrangement
  Drop B     bars 29-44  (0-indexed 28-43): Melody variation + 16th hi-hats
  Breakdown  bars 45-52  (0-indexed 44-51): Sparse hi-hat + pad only
  Drop A     bars 53-68  (0-indexed 52-67): Full arrangement return
  Outro      bars 69-76  (0-indexed 68-75): Fade out
"""

import os
import random
from music21 import stream, note, chord, tempo, meter
from mido import MidiFile, Message

random.seed(42)

OUTPUT_DIR = '/Users/ronantakizawa/Documents/WitchHouse_ShadowRitual'
os.makedirs(OUTPUT_DIR, exist_ok=True)

BPM = 118
BPB = 4  # beats per bar

# Section boundaries (0-indexed bars)
INTRO_S,    INTRO_E    =  0,  8
PREDROP_S,  PREDROP_E  =  8, 12
DROPA_S,    DROPA_E    = 12, 28
DROPB_S,    DROPB_E    = 28, 44
BREAK_S,    BREAK_E    = 44, 52
DROPA2_S,   DROPA2_E   = 52, 68
OUTRO_S,    OUTRO_E    = 68, 76


def bb(bar, beat=0.0):
    """Absolute offset from bar (0-indexed) + beat (0-indexed)."""
    return float(bar * BPB + beat)


# ─────────────────────────────────────────────────────────────
# DRUMS
# ─────────────────────────────────────────────────────────────
def create_drums():
    part = stream.Part()
    part.partName = 'Drums'
    part.insert(0, tempo.MetronomeMark(number=BPM))
    part.insert(0, meter.TimeSignature('4/4'))

    def hit(offset, note_num, vel=90):
        n = note.Note(note_num, quarterLength=0.25)
        n.volume.velocity = min(127, max(1, vel))
        part.insert(offset, n)

    def drop_a_bar(bar, crash=False):
        o = bb(bar)
        hit(o + 0.0, 36, 100)   # kick beat 1
        hit(o + 2.0, 36, 95)    # kick beat 3
        hit(o + 1.0, 38, 90)    # snare beat 2
        hit(o + 3.0, 38, 85)    # snare beat 4
        # 8th-note closed HH
        hit(o + 0.0, 42, 70); hit(o + 0.5, 42, 50)
        hit(o + 1.0, 42, 65); hit(o + 1.5, 42, 45)
        hit(o + 2.0, 42, 70); hit(o + 2.5, 42, 50)
        hit(o + 3.0, 42, 60)
        hit(o + 3.5, 46, 55)    # open HH
        if crash:
            hit(o + 0.0, 49, 80)

    def drop_b_bar(bar, crash=False):
        o = bb(bar)
        hit(o + 0.0, 36, 100); hit(o + 2.0, 36, 95)
        hit(o + 1.0, 38, 90);  hit(o + 3.0, 38, 85)
        # 16th-note hi-hats
        for s in range(16):
            vel = 65 if s % 4 == 0 else (50 if s % 2 == 0 else 35)
            hit(o + s * 0.25, 42, vel)
        hit(o + 1.5, 46, 55); hit(o + 3.5, 46, 55)
        if crash:
            hit(o + 0.0, 49, 80)

    # Pre-Drop snare roll (bars 8-11)
    hit(bb(8) + 2.0, 38, 80)                              # bar 9: 1 snare
    hit(bb(9) + 1.0, 38, 82); hit(bb(9) + 3.0, 38, 84)   # bar 10: 2 snares
    for b in range(4):
        hit(bb(10) + b, 38, 85 + b * 2)                   # bar 11: 4 snares
    for h in range(8):
        hit(bb(11) + h * 0.5, 38, 88 + h)                 # bar 12: 8 snares (roll)
    hit(bb(11) + 3.5, 49, 90)                              # crash end of bar 12

    # Drop A (bars 12-27)
    for bar in range(DROPA_S, DROPA_E):
        drop_a_bar(bar, crash=((bar - DROPA_S) % 4 == 0))

    # Drop B (bars 28-43)
    for bar in range(DROPB_S, DROPB_E):
        drop_b_bar(bar, crash=((bar - DROPB_S) % 4 == 0))

    # Breakdown (bars 44-51): sparse hi-hat only
    for bar in range(BREAK_S, BREAK_E):
        o = bb(bar)
        hit(o + 1.0, 42, 40); hit(o + 3.0, 42, 40)

    # Drop A Return (bars 52-67)
    for bar in range(DROPA2_S, DROPA2_E):
        drop_a_bar(bar, crash=((bar - DROPA2_S) % 4 == 0))

    # Outro (bars 68-75): fading drums
    for bar in range(OUTRO_S, OUTRO_E):
        o = bb(bar)
        fade = max(30, 90 - (bar - OUTRO_S) * 10)
        hit(o + 0.0, 36, fade); hit(o + 2.0, 36, max(20, fade - 10))
        hit(o + 1.0, 38, fade); hit(o + 3.0, 38, max(20, fade - 10))
        hit(o + 1.0, 42, max(20, fade - 20)); hit(o + 3.0, 42, max(15, fade - 25))

    return part


# ─────────────────────────────────────────────────────────────
# BASS
# ─────────────────────────────────────────────────────────────
def create_bass():
    part = stream.Part()
    part.partName = 'Bass'
    part.insert(0, tempo.MetronomeMark(number=BPM))

    # F minor chord roots (music21 uses - for flat)
    roots = ['F2', 'D-2', 'E-2', 'F2']

    def bass_bar(bar, root, vel=85):
        o = bb(bar)
        n1 = note.Note(root, quarterLength=1.0)
        n1.volume.velocity = vel
        part.insert(o + 0.0, n1)
        n2 = note.Note(root, quarterLength=1.5)
        n2.volume.velocity = vel - 8
        part.insert(o + 1.5, n2)

    # Pre-Drop: bass enters quietly (bars 8-11)
    for bar in range(PREDROP_S, PREDROP_E):
        root = roots[(bar - PREDROP_S) % 4]
        n = note.Note(root, quarterLength=2.0)
        n.volume.velocity = 65
        part.insert(bb(bar), n)

    # Drop A (bars 12-27)
    for bar in range(DROPA_S, DROPA_E):
        bass_bar(bar, roots[(bar - DROPA_S) % 4])

    # Drop B (bars 28-43)
    for bar in range(DROPB_S, DROPB_E):
        bass_bar(bar, roots[(bar - DROPB_S) % 4])

    # Breakdown: bass silent

    # Drop A Return (bars 52-67)
    for bar in range(DROPA2_S, DROPA2_E):
        bass_bar(bar, roots[(bar - DROPA2_S) % 4])

    # Outro: bass fades, stops at bar 73 (index)
    for bar in range(OUTRO_S, OUTRO_S + 5):
        root = roots[(bar - OUTRO_S) % 4]
        fade = max(30, 80 - (bar - OUTRO_S) * 14)
        n = note.Note(root, quarterLength=4.0)
        n.volume.velocity = fade
        part.insert(bb(bar), n)

    return part


# ─────────────────────────────────────────────────────────────
# CHORDS / PAD
# ─────────────────────────────────────────────────────────────
def create_chords():
    part = stream.Part()
    part.partName = 'Chords Pad'
    part.insert(0, tempo.MetronomeMark(number=BPM))

    voicings = [
        ['F3',  'A-3', 'C4'],   # Fm
        ['D-3', 'F3',  'A-3'],  # Dbmaj
        ['E-3', 'G3',  'B-3'],  # Ebmaj
        ['F3',  'A-3', 'C4'],   # Fm
    ]

    def pad(bar, idx, vel=58):
        c = chord.Chord(voicings[idx % 4], quarterLength=4.0)
        c.volume.velocity = vel
        part.insert(bb(bar), c)

    for bar in range(INTRO_S, INTRO_E):
        pad(bar, bar, 52)
    for bar in range(PREDROP_S, PREDROP_E):
        pad(bar, bar - PREDROP_S, 56)
    for bar in range(DROPA_S, DROPA_E):
        pad(bar, bar - DROPA_S, 60)
    for bar in range(DROPB_S, DROPB_E):
        pad(bar, bar - DROPB_S, 60)
    for bar in range(BREAK_S, BREAK_E):
        pad(bar, bar - BREAK_S, 46)
    for bar in range(DROPA2_S, DROPA2_E):
        pad(bar, bar - DROPA2_S, 60)
    for bar in range(OUTRO_S, OUTRO_E):
        fade = max(18, 52 - (bar - OUTRO_S) * 6)
        pad(bar, bar - OUTRO_S, fade)

    return part


# ─────────────────────────────────────────────────────────────
# LEAD MELODY A  (Drop A + Drop A Return)
#
# Hook concept: ascending arpeggio into peak → space → chromatic descent
# 4-bar phrase:
#   Bar 1: [silence 1 beat] Ab3(16th) C4(16th) Eb4(16th) → F4(2.5 beats) — the "peak"
#   Bar 2: [silence 1 beat] Eb4(1.0) [silence 0.5] C4(1.5)
#   Bar 3: [silence 1.5]    F4(0.5) Eb4(1.0) Db4(2.0) — chromatic descent
#   Bar 4: [full silence — let reverb breathe]
# ─────────────────────────────────────────────────────────────
def create_melody():
    part = stream.Part()
    part.partName = 'Melody Lead'
    part.insert(0, tempo.MetronomeMark(number=BPM))

    def n(pitch, dur, vel):
        nd = note.Note(pitch, quarterLength=dur)
        nd.volume.velocity = int(vel)
        return nd

    def hook_a(start_bar, vel=78):
        """Main Drop A hook — ascending arpeggio to peak F4, chromatic resolve."""
        o = bb(start_bar)
        # Bar 1: quick 3-note run then peak
        part.insert(o + 1.00, n('A-3', 0.25, vel - 15))  # grace notes
        part.insert(o + 1.25, n('C4',  0.25, vel - 10))
        part.insert(o + 1.50, n('E-4', 0.25, vel - 5))
        part.insert(o + 1.75, n('F4',  2.25, vel))        # PEAK — held
        # Bar 2: answer phrase
        part.insert(o + 5.00, n('E-4', 1.00, vel - 8))
        part.insert(o + 6.50, n('C4',  1.50, vel - 12))
        # Bar 3: chromatic descent — the eerie witch house moment
        part.insert(o + 9.50, n('F4',  0.50, vel - 5))
        part.insert(o + 10.0, n('E-4', 1.00, vel - 8))
        part.insert(o + 11.0, n('D-4', 1.00, vel - 12))  # Db — chromatic step
        part.insert(o + 12.0, n('C4',  2.00, vel - 6))
        # Bar 4: silence (reverb tail)

    def hook_a_resolve(start_bar, vel=74):
        """Variant: same rhythm, resolves to Ab instead of C (feels more open/dark)."""
        o = bb(start_bar)
        part.insert(o + 1.00, n('A-3', 0.25, vel - 15))
        part.insert(o + 1.25, n('C4',  0.25, vel - 10))
        part.insert(o + 1.50, n('E-4', 0.25, vel - 5))
        part.insert(o + 1.75, n('F4',  2.25, vel))        # same peak
        # Bar 2: different answer — falls lower
        part.insert(o + 5.00, n('C4',  1.00, vel - 8))
        part.insert(o + 6.50, n('A-3', 1.50, vel - 12))
        # Bar 3: descend further
        part.insert(o + 9.50, n('E-4', 0.50, vel - 5))
        part.insert(o + 10.0, n('D-4', 1.00, vel - 8))
        part.insert(o + 11.0, n('C4',  1.00, vel - 12))
        part.insert(o + 12.0, n('A-3', 3.00, vel - 4))   # long Ab resolution
        # Bar 4: silence

    # Drop A: 4 × 4-bar phrase (bars 12–27)
    hook_a(        DROPA_S +  0, random.randint(75, 82))
    hook_a_resolve(DROPA_S +  4, random.randint(70, 78))
    hook_a(        DROPA_S +  8, random.randint(75, 82))
    hook_a_resolve(DROPA_S + 12, random.randint(70, 78))

    # Drop A Return (bars 52–67)
    hook_a(        DROPA2_S +  0, random.randint(75, 82))
    hook_a_resolve(DROPA2_S +  4, random.randint(70, 78))
    hook_a(        DROPA2_S +  8, random.randint(75, 82))
    hook_a_resolve(DROPA2_S + 12, random.randint(70, 78))

    return part


# ─────────────────────────────────────────────────────────────
# MELODY VARIATION B  (Drop B)
#
# Same rhythmic skeleton as Hook A but:
#   - Transposed down a minor 3rd (starts on F3 → Db4 peak)
#   - Bar 3 has an octave-drop surprise (F3 instead of F4)
#   - Ends unresolved on Db (darker, more tension)
# ─────────────────────────────────────────────────────────────
def create_melody_var():
    part = stream.Part()
    part.partName = 'Melody Variation'
    part.insert(0, tempo.MetronomeMark(number=BPM))

    def n(pitch, dur, vel):
        nd = note.Note(pitch, quarterLength=dur)
        nd.volume.velocity = int(vel)
        return nd

    def hook_b(start_bar, vel=76):
        """Drop B — same rhythm as hook_a, peak is Db4, octave-drop surprise."""
        o = bb(start_bar)
        # Bar 1: quick run up to Db4 peak
        part.insert(o + 1.00, n('F3',  0.25, vel - 15))  # octave lower start
        part.insert(o + 1.25, n('A-3', 0.25, vel - 10))
        part.insert(o + 1.50, n('C4',  0.25, vel - 5))
        part.insert(o + 1.75, n('D-4', 2.25, vel))        # PEAK — Db4
        # Bar 2: answer
        part.insert(o + 5.00, n('C4',  1.00, vel - 8))
        part.insert(o + 6.50, n('A-3', 1.50, vel - 12))
        # Bar 3: octave-drop surprise then climb back
        part.insert(o + 9.50, n('F3',  0.50, vel - 3))   # ← drops an octave!
        part.insert(o + 10.0, n('D-4', 1.00, vel - 6))   # jump back up
        part.insert(o + 11.0, n('C4',  1.00, vel - 10))
        part.insert(o + 12.0, n('D-4', 2.00, vel - 5))   # unresolved on Db
        # Bar 4: silence

    def hook_b_resolve(start_bar, vel=72):
        """Variant: resolves down to F3 — contrast with hook_b's tension."""
        o = bb(start_bar)
        part.insert(o + 1.00, n('F3',  0.25, vel - 15))
        part.insert(o + 1.25, n('A-3', 0.25, vel - 10))
        part.insert(o + 1.50, n('C4',  0.25, vel - 5))
        part.insert(o + 1.75, n('D-4', 2.25, vel))
        # Bar 2
        part.insert(o + 5.00, n('C4',  1.00, vel - 8))
        part.insert(o + 6.00, n('B-3', 0.50, vel - 14))  # Bb passing note
        part.insert(o + 6.50, n('A-3', 1.50, vel - 12))
        # Bar 3: resolve all the way down to F3
        part.insert(o + 9.50, n('E-4', 0.50, vel - 8))
        part.insert(o + 10.0, n('D-4', 0.75, vel - 10))
        part.insert(o + 10.75,n('C4',  0.75, vel - 12))
        part.insert(o + 11.5, n('A-3', 0.50, vel - 14))
        part.insert(o + 12.0, n('F3',  3.00, vel - 4))   # resolution to tonic
        # Bar 4: silence

    # Drop B: 4 × 4-bar phrase (bars 28–43)
    hook_b(        DROPB_S +  0, random.randint(72, 80))
    hook_b_resolve(DROPB_S +  4, random.randint(68, 76))
    hook_b(        DROPB_S +  8, random.randint(72, 80))
    hook_b_resolve(DROPB_S + 12, random.randint(68, 76))

    return part


# ─────────────────────────────────────────────────────────────
# MIDI EXPORT HELPERS
# ─────────────────────────────────────────────────────────────
def insert_program(track, program):
    pos = 0
    for j, msg in enumerate(track):
        if msg.type == 'track_name':
            pos = j + 1
            break
    track.insert(pos, Message('program_change', program=program, time=0))


def fix_instruments(mid, part_names):
    """Apply correct MIDI channels and programs based on part names."""
    for i, track in enumerate(mid.tracks):
        if i == 0:
            continue
        pidx = i - 1
        if pidx >= len(part_names):
            break
        name = part_names[pidx].lower()
        if 'drum' in name:
            for msg in track:
                if hasattr(msg, 'channel'):
                    msg.channel = 9
        elif 'bass' in name:
            insert_program(track, 38)   # Synth Bass 1
        elif 'chord' in name or 'pad' in name:
            insert_program(track, 89)   # Pad 2 (warm)
        elif 'variation' in name:
            insert_program(track, 81)   # Sawtooth Lead
        elif 'melody' in name or 'lead' in name:
            insert_program(track, 81)   # Sawtooth Lead


def save(score, filename):
    path = os.path.join(OUTPUT_DIR, filename)
    score.write('midi', fp=path)
    mid = MidiFile(path)
    names = [p.partName or '' for p in score.parts]
    fix_instruments(mid, names)
    mid.save(path)
    print(f'  ✓  {filename}')
    return path


# ─────────────────────────────────────────────────────────────
# COMPOSE & SAVE
# ─────────────────────────────────────────────────────────────
print('Composing Shadow Ritual (Witch House) …')
print(f'  Key: F minor  |  BPM: {BPM}  |  76 bars\n')

drums    = create_drums()
bass     = create_bass()
chords   = create_chords()
melody   = create_melody()
mel_var  = create_melody_var()

print('Saving individual stems …')
save(stream.Score([stream.Part(drums.flatten().notes)]),   'ShadowRitual_drums.mid')

# Individual saves need a fresh Score per part to avoid duplication
def solo(part):
    s = stream.Score()
    s.append(part)
    return s

save(solo(drums),   'ShadowRitual_drums.mid')
save(solo(bass),    'ShadowRitual_bass.mid')
save(solo(chords),  'ShadowRitual_chords.mid')
save(solo(melody),  'ShadowRitual_melody.mid')
save(solo(mel_var), 'ShadowRitual_melody_variation.mid')

print('\nSaving full arrangement …')
full = stream.Score()
full.append(drums)
full.append(bass)
full.append(chords)
full.append(melody)
full.append(mel_var)
save(full, 'ShadowRitual_FULL.mid')

# ─────────────────────────────────────────────────────────────
# README
# ─────────────────────────────────────────────────────────────
readme = """\
SHADOW RITUAL — Witch House Beat
Key: F minor | BPM: 118 | 76 bars (~3 min)
Generated by Claude Code  |  March 2026
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SONG STRUCTURE
  Bars  1– 8   Intro       Pad chords only
  Bars  9–12   Pre-Drop    Bass enters + snare roll build
  Bars 13–28   Drop A      Full arrangement (melody A)
  Bars 29–44   Drop B      16th-note hi-hats + melody variation
  Bars 45–52   Breakdown   Sparse hi-hat + pad only
  Bars 53–68   Drop A      Full arrangement return
  Bars 69–76   Outro       Fade out

CHORD PROGRESSION (repeats every 4 bars)
  Fm  →  Dbmaj  →  Ebmaj  →  Fm

MIDI FILES
  ShadowRitual_FULL.mid            — All 5 tracks combined
  ShadowRitual_drums.mid           — Drum MIDI (GM channel 10)
  ShadowRitual_bass.mid            — Bass MIDI (program 38)
  ShadowRitual_chords.mid          — Pad/chords MIDI (program 89)
  ShadowRitual_melody.mid          — Lead melody Drop A (program 81)
  ShadowRitual_melody_variation.mid— Lead melody Drop B (program 81)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FL STUDIO IMPORT GUIDE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STEP 1 — Import MIDI
  File → Import → MIDI  →  select ShadowRitual_FULL.mid
  Set BPM to 118 in the transport bar.

STEP 2 — Drum Sampler (FPC or Fruity Sampler)
  Map the drum MIDI track to an FPC or individual Fruity Sampler channels:

  Kick  (MIDI note 36) →
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ Kicks/Kick - Deep.wav

  Snare (MIDI note 38) →
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ Claps/Clap - Slow.wav

  Closed HH (MIDI note 42) →
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ Closed Hats/HH - 1.wav
    → Pitch it down -2 to -4 semitones for darker feel

  Open HH (MIDI note 46) →
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ Open Hats/OH - Long.wav

  Crash (MIDI note 49) →
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ Crashes/Crash - Classic.wav

STEP 3 — 808 Bass
  Load the bass MIDI into a Fruity Sampler channel:
    /Users/ronantakizawa/Documents/instruments/\
☆ Juicy Jules - Stardust ☆/☆ Juicy Jules - Stardust ☆/☆ 808s/808 - Dark.wav
  → Use "Long Hold" envelope preset from the Mixer Presets folder
  → Sidechain to kick using Kickstart 2

STEP 4 — Pad / Chords
  Load chords MIDI into a synth (3xOSC or Serum):
  → Two oscillators: Saw wave + Sub (octave -2)
  → Add convolution reverb (decay ~2 sec)
  → High-pass at ~80 Hz, low-pass at ~8 kHz
  → Long release (1.5 sec+)
  → Add Crystallizer or shimmer reverb on send channel

STEP 5 — Lead Melody
  Load melody MIDI into a Serum/3xOSC patch:
  → Unison: 6-8 voices, detune ~25-30 cents
  → Enable MONO + LEGATO for smooth glides
  → Add distortion, phaser (30% wet), ping-pong delay
  → Hall reverb on send channel
  → EQ: dip at 600 Hz, high-pass at 200 Hz

STEP 6 — Mixer / FX Chain
  Per bus:
    Drums bus  →  Compression  →  Saturn (light sat.)  →  Standard Clip
    Synth bus  →  OTT (~5%)   →  Kickstart 2 (sidechain kick)

  Reverb send channel:
    →  Fruity Reverb 2 (use "Long Tail" preset from Juicy Jules Mixer Presets)
    →  Route snare, open hat, crash, and pad to this send
    →  Add Decapitator / distortion on reverb bus for "dirty" witch house feel

  Master chain:
    Pro-Q  →  Virtual Tape Machine  →  OTT  →  Saturn (~5%)  →  Standard Clip

STEP 7 — Breakdown Transition Effect
  At bars 45-52 (Breakdown), automate:
    →  Low-pass filter cutoff down to ~400 Hz
    →  Volume fade on bass and drums
    →  Bit-crusher effect (SAT-20) for underwater feel
  Reverse this automation coming into Drop A Return at bar 53.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ALSO AVAILABLE (from MCP generation)
  /Users/ronantakizawa/Music/DAW/Claude_MIDI/
    chord_progression_Fm_*.mid
    bass_F_syncopated_*.mid
    melody_minor_F_*.mid
    melody_minor_Db_*.mid
    drums_trap_*.mid
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

readme_path = os.path.join(OUTPUT_DIR, 'README.txt')
with open(readme_path, 'w') as f:
    f.write(readme)
print(f'\n  ✓  README.txt\n')
print('Done! All files saved to:')
print(f'  {OUTPUT_DIR}')
