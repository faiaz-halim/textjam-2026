#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║                 ASCII ARENA — TERMINAL FPS                      ║
║  5 Levels · 8-Bit Sound · Door System · Boss Battles            ║
║  Terminal 3D Raycasting FPS — 30 FPS Target                     ║
╚══════════════════════════════════════════════════════════════════╝

Controls:
  Arrow Keys    Look around (left/right/up/down)
  W A S D       Move forward / strafe left / backward / strafe right
  SPACE         Shoot
  R             Reload (10-round magazines, infinite ammo)
  M             Toggle minimap
  Q / ESC       Quit / back to menu

5 Levels:
  1. The Underhalls  — Tech base, brown/green
  2. The Crypt       — Gothic stone, red/orange
  3. The Foundry     — Industrial, yellow/grey
  4. The Void        — Eldritch, purple/cyan
  5. The Inferno     — Hell, lava, BOSS FIGHT
"""

import curses
import math
import time
import sys
import os
import random
import signal
import locale
import struct
import wave
import subprocess
import atexit


# ═══════════════════════════════════════════════════════════════════
#  8-BIT SOUND ENGINE
# ═══════════════════════════════════════════════════════════════════

SND_DIR = "/tmp/hermes_fps_sounds"

def _gen_square(freq, duration, sample_rate=22050, vol=0.5):
    n = int(sample_rate * duration)
    samples = []
    for i in range(n):
        t = i / sample_rate
        val = vol if (t * freq) % 1 < 0.5 else -vol
        samples.append(int(val * 32767 * 0.7))
    return samples

def _gen_noise(duration, sample_rate=22050, vol=0.4):
    n = int(sample_rate * duration)
    return [int((random.random() * 2 - 1) * 32767 * vol) for _ in range(n)]

def _gen_sweep(f_start, f_end, duration, sample_rate=22050, vol=0.5):
    n = int(sample_rate * duration)
    samples = []
    for i in range(n):
        t = i / sample_rate
        freq = f_start + (f_end - f_start) * (t / max(duration, 0.001))
        val = math.sin(2 * math.pi * freq * t)
        env = 1.0 - (t / max(duration, 0.001)) * 0.5
        samples.append(int(val * 32767 * vol * env))
    return samples

def _gen_click(duration=0.02, sample_rate=22050, vol=0.6):
    n = int(sample_rate * duration)
    return [int((random.random() * 2 - 1) * 32767 * vol * (1 - i/n)) for i in range(n)]

def _gen_reload(duration=0.8, sample_rate=22050):
    n = int(sample_rate * duration)
    samples = []
    click_len = int(sample_rate * 0.06)
    gap = (n - click_len * 3) // 4
    for i in range(n):
        phase = i % (click_len + gap) if (click_len + gap) > 0 else 0
        env = 1.0 - phase / max(click_len, 1) if phase < click_len else 0
        val = (random.random() * 2 - 1) * env * 0.5
        if phase < click_len * 0.5:
            freq = 800 + (i % 200)
            val = math.sin(2 * math.pi * freq * phase / max(sample_rate, 1)) * env * 0.6
        samples.append(int(val * 32767 * 0.6))
    return samples

def _gen_fireball(sample_rate=22050):
    n = int(sample_rate * 0.3)
    samples = []
    for i in range(n):
        t = i / max(sample_rate, 1)
        freq = 200 + t * 800
        noise = (random.random() * 2 - 1) * 0.3
        tone = math.sin(2 * math.pi * freq * t) * 0.5
        env = 1.0 - t / 0.3
        samples.append(int((tone + noise) * 32767 * env * 0.5))
    return samples

def _gen_boss_roar(sample_rate=22050):
    n = int(sample_rate * 0.8)
    samples = []
    for i in range(n):
        t = i / max(sample_rate, 1)
        freq = 60 + math.sin(t * 3) * 20
        tone1 = math.sin(2 * math.pi * freq * t) * 0.6
        tone2 = math.sin(2 * math.pi * freq * 1.5 * t) * 0.3
        noise = (random.random() * 2 - 1) * 0.2
        env = 1.0 - t / 0.8
        samples.append(int((tone1 + tone2 + noise) * 32767 * env * 0.7))
    return samples

# ── 8-BIT MUSIC GENERATORS ────────────────────────────────────────
# Each level gets a unique chiptune melody + boss battle theme

def _gen_music_lvl1(sample_rate=22050):
    """Level 1: Tech base — pulsing industrial beat, E minor."""
    duration = 12.0
    n = int(sample_rate * duration)
    bpm = 120
    beat_n = int(sample_rate * 60 / bpm)
    melody = [
        (329, 0), (329, 0), (0, 1), (329, 0), (0, 1), (261, 0), (329, 0),
        (0, 1), (392, 0), (0, 1), (0, 1), (329, 0), (0, 1), (261, 0),
        (0, 1), (293, 0), (329, 0), (0, 1), (0, 1), (329, 0),
    ]
    samples = []
    mpos = 0
    for i in range(n):
        t = i / sample_rate
        beat = (i % beat_n) / beat_n
        # Bass drum on every beat
        kick = math.sin(2 * math.pi * 80 * t) * max(0, 1 - beat * 3) * 0.4
        # Hi-hat on off beats
        hat = (random.random() * 2 - 1) * 0.15 if beat > 0.5 else 0
        # Get current melody note
        mel_idx = int(i / (beat_n * 0.5)) % len(melody)
        note = melody[mel_idx]
        freq, rest = note
        if freq > 0:
            mel = math.sin(2 * math.pi * freq * t) * 0.25 * (0.7 + 0.3 * math.sin(t * 3))
        else:
            mel = 0
        samples.append(int((kick + hat + mel) * 32767 * 0.6))
        mpos += 1
    return samples

def _gen_music_lvl2(sample_rate=22050):
    """Level 2: Crypt — dark gothic drone, A minor with reverb-like swells."""
    duration = 14.0
    n = int(sample_rate * duration)
    bpm = 90
    beat_n = int(sample_rate * 60 / bpm)
    drone_notes = [110, 220, 165, 330, 110, 220, 175, 349]
    melody = [0, 0, 262, 0, 311, 0, 349, 0, 0, 0, 262, 0, 311, 0, 349, 0]
    samples = []
    for i in range(n):
        t = i / sample_rate
        beat = (i % beat_n) / beat_n
        # Drone
        dn = drone_notes[(i // (beat_n * 4)) % len(drone_notes)]
        drone = (math.sin(2 * math.pi * dn * t) * 0.3 +
                 math.sin(2 * math.pi * dn * 2 * t) * 0.15)
        # Slow pad swell
        swell = math.sin(t * math.pi / duration * 2) * 0.5 + 0.5
        drone *= swell
        # Slow arpeggio
        mel_idx = int(i / (beat_n * 1)) % len(melody)
        freq = melody[mel_idx]
        if freq > 0:
            arp = math.sin(2 * math.pi * freq * t) * 0.2 * swell
        else:
            arp = 0
        # Bell-like decay hit on strong beats
        bell = 0
        if beat < 0.05:
            bf = 523 + random.randint(-50, 50)
            bell = math.sin(2 * math.pi * bf * t) * max(0, 1 - beat * 5) * 0.15
        samples.append(int((drone + arp + bell) * 32767 * 0.5))
    return samples

def _gen_music_lvl3(sample_rate=22050):
    """Level 3: Foundry — heavy industrial percussion, G minor."""
    duration = 12.0
    n = int(sample_rate * duration)
    bpm = 140
    beat_n = int(sample_rate * 60 / bpm)
    riff = [
        196, 0, 196, 220, 0, 0, 196, 0, 0, 233, 0, 0,
        196, 0, 196, 220, 0, 0, 233, 0, 0, 196, 0, 0,
    ]
    samples = []
    for i in range(n):
        t = i / sample_rate
        beat = (i % beat_n) / beat_n
        # Metal percussion
        clang = math.sin(2 * math.pi * 800 * t) * max(0, 1 - beat * 8) * 0.2 if beat < 0.1 else 0
        clang += math.sin(2 * math.pi * 1200 * t) * max(0, 1 - beat * 8) * 0.1 if beat < 0.1 else 0
        # Snare on 2 and 4
        snare = 0
        beat_num = (i // beat_n) % 4
        if beat_num in (1, 3) and beat < 0.1:
            snare = (random.random() * 2 - 1) * 0.3 * max(0, 1 - beat * 5)
        # Bass riff
        ri = int(i / (beat_n * 0.5)) % len(riff)
        freq = riff[ri]
        if freq > 0:
            bass = math.sin(2 * math.pi * freq * t) * 0.3
            bass += math.sin(2 * math.pi * freq * 2 * t) * 0.1
        else:
            bass = 0
        samples.append(int((clang + snare + bass) * 32767 * 0.55))
    return samples

def _gen_music_lvl4(sample_rate=22050):
    """Level 4: Void — eerie space ambient, whole-tone scale."""
    duration = 15.0
    n = int(sample_rate * duration)
    bpm = 70
    beat_n = int(sample_rate * 60 / bpm)
    tones = [220, 247, 277, 311, 370, 440, 523, 587, 659, 554, 494, 440]
    samples = []
    for i in range(n):
        t = i / sample_rate
        # Slow sweeping pad
        idx = int(t / duration * len(tones) * 2) % len(tones)
        ft = tones[idx]
        sweep = 0
        for h in range(1, 4):
            sweep += math.sin(2 * math.pi * ft * h * t) * (0.2 / h)
        # Tremolo effect
        trem = 0.5 + 0.5 * math.sin(t * 3)
        sweep *= trem
        # Random chime hits
        chime = 0
        if random.random() < 0.005:
            cf = 880 + random.randint(-200, 200)
            chime = math.sin(2 * math.pi * cf * t) * max(0, 1 - (i % sample_rate) / sample_rate) * 0.2
        # Subtle bass pulse
        bass = math.sin(2 * math.pi * 55 * t) * 0.15 * (0.5 + 0.5 * math.sin(t * 0.5))
        samples.append(int((sweep + chime + bass) * 32767 * 0.45))
    return samples

def _gen_music_lvl5(sample_rate=22050):
    """Level 5: Inferno — aggressive fast battle theme, Phrygian."""
    duration = 14.0
    n = int(sample_rate * duration)
    bpm = 160
    beat_n = int(sample_rate * 60 / bpm)
    riff = [
        165, 0, 196, 0, 220, 0, 196, 0,
        165, 0, 196, 0, 233, 0, 220, 0,
        165, 0, 196, 0, 220, 0, 0, 0,
        165, 0, 0, 0, 196, 0, 0, 0,
    ]
    samples = []
    for i in range(n):
        t = i / sample_rate
        beat = (i % beat_n) / beat_n
        # Fast double-kick
        kick = 0
        half_beat = (i % (beat_n // 2)) / (beat_n // 2)
        if half_beat < 0.08:
            kick = math.sin(2 * math.pi * 60 * t) * max(0, 1 - half_beat * 8) * 0.5
        # Crash cymbal
        crash = 0
        if (i // beat_n) % 4 == 0 and beat < 0.05:
            crash = (random.random() * 2 - 1) * 0.25 * max(0, 1 - beat * 10)
        # Evil bass riff
        ri = int(i / (beat_n * 0.25)) % len(riff)
        freq = riff[ri]
        if freq > 0:
            bass = math.sin(2 * math.pi * freq * t) * 0.35
            bass += math.sin(2 * math.pi * freq * 2 * t) * 0.15
            bass += math.sin(2 * math.pi * freq * 3 * t) * 0.08
        else:
            bass = 0
        samples.append(int((kick + crash + bass) * 32767 * 0.6))
    return samples

def _gen_music_boss(sample_rate=22050):
    """Boss battle: Intense, fast, with dramatic drops."""
    duration = 14.0
    n = int(sample_rate * duration)
    bpm = 180
    beat_n = int(sample_rate * 60 / bpm)
    melody = [
        330, 0, 392, 415, 0, 330, 0, 0,
        330, 0, 392, 415, 0, 330, 0, 392,
        523, 0, 0, 392, 330, 0, 0, 0,
        523, 0, 0, 392, 330, 0, 392, 0,
    ]
    samples = []
    for i in range(n):
        t = i / sample_rate
        beat = (i % beat_n) / beat_n
        # Fast kick pattern
        kick = 0
        for offset in [0, 0.5, 0.75]:
            pos = (beat - offset) % 1.0
            if pos < 0.06:
                env = max(0, 1 - pos * 12)
                kick += math.sin(2 * math.pi * 50 * t) * env * 0.4
        # Snare
        snare = 0
        beat_num = (i // beat_n) % 4
        if beat_num in (1, 3) and beat < 0.08:
            snare = (random.random() * 2 - 1) * 0.35 * max(0, 1 - beat * 6)
        # Melody
        mi = int(i / (beat_n * 0.5)) % len(melody)
        freq = melody[mi]
        if freq > 0:
            lead = math.sin(2 * math.pi * freq * t) * 0.3
            lead += math.sin(2 * math.pi * freq * 2 * t) * 0.1
            # Square wave grit
            sq = 1 if (freq * t) % 1 < 0.5 else -1
            lead += sq * 0.15
        else:
            lead = 0
        samples.append(int((kick + snare + lead) * 32767 * 0.65))
    return samples

def _gen_pickup(sample_rate=22050):
    n = int(sample_rate * 0.25)
    notes = [440, 554, 659, 880]
    note_len = max(n // 4, 1)
    samples = []
    for ni, freq in enumerate(notes):
        for i in range(note_len):
            t = i / max(sample_rate, 1)
            val = math.sin(2 * math.pi * freq * t)
            env = 1.0 - (t * ni * 0.1)
            samples.append(int(val * 32767 * 0.5 * env))
    return samples

def _gen_level_complete(sample_rate=22050):
    n = int(sample_rate * 0.6)
    notes = [523, 659, 784, 1047]
    note_len = max(n // 4, 1)
    samples = []
    for ni, freq in enumerate(notes):
        for i in range(note_len):
            t = i / max(sample_rate, 1)
            val = math.sin(2 * math.pi * freq * t)
            env = 1.0 - (i / max(note_len, 1)) * 0.3
            samples.append(int(val * 32767 * 0.6 * env))
    return samples

def _gen_hurt(sample_rate=22050):
    n = int(sample_rate * 0.2)
    samples = []
    for i in range(n):
        t = i / max(sample_rate, 1)
        freq = 300 - t * 500
        if freq < 50: freq = 50
        val = math.sin(2 * math.pi * freq * t)
        env = 1.0 - t / 0.2
        samples.append(int(val * 32767 * 0.6 * env))
    return samples

def _save_wav(filename, samples, sample_rate=22050):
    try:
        with wave.open(filename, 'w') as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(struct.pack(f'<{len(samples)}h', *samples))
        return True
    except Exception:
        return False

def _init_sounds():
    if not os.path.exists(SND_DIR):
        os.makedirs(SND_DIR, exist_ok=True)
    sounds = {
        'shoot':       _gen_noise(0.12, vol=0.5),
        'shoot_alt':   _gen_noise(0.15, vol=0.4),
        'reload':      _gen_reload(),
        'hit':         _gen_sweep(200, 80, 0.12, vol=0.4),
        'hurt':        _gen_hurt(),
        'pickup':      _gen_pickup(),
        'level_done':  _gen_level_complete(),
        'menu_select': _gen_click(0.03, vol=0.5),
        'menu_move':   _gen_click(0.015, vol=0.3),
        'empty':       _gen_click(0.04, vol=0.3),
        'fireball':    _gen_fireball(),
        'boss_roar':   _gen_boss_roar(),
        'boss_hit':    _gen_sweep(100, 30, 0.2, vol=0.6),
        'player_die':  _gen_sweep(400, 20, 0.6, vol=0.5),
        'win':         _gen_sweep(400, 1200, 0.8, vol=0.5),
    }
    for name, samples in sounds.items():
        _save_wav(os.path.join(SND_DIR, f"{name}.wav"), samples)
    return list(sounds.keys())

class SoundEngine:
    def __init__(self):
        self.sounds = {}
        self.enabled = True
        self.player = self._find_player()
        self._loaded = False

    def _find_player(self):
        for cmd in ['aplay', 'pw-play', 'paplay']:
            try:
                subprocess.run(['which', cmd], capture_output=True, timeout=1)
                return cmd
            except Exception:
                continue
        return None

    def load(self):
        if self._loaded:
            return
        self._loaded = True
        for name in _init_sounds():
            path = os.path.join(SND_DIR, f"{name}.wav")
            if os.path.exists(path):
                self.sounds[name] = path

    def play(self, name):
        if not self.enabled or self.player is None or name not in self.sounds:
            return
        try:
            subprocess.Popen(
                [self.player, '-q', self.sounds[name]],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except Exception:
            pass

    def cleanup(self):
        for f in os.listdir(SND_DIR):
            try:
                os.remove(os.path.join(SND_DIR, f))
            except Exception:
                pass
        try:
            os.rmdir(SND_DIR)
        except Exception:
            pass


class MusicEngine:
    """Background 8-bit music player — unique loop per level."""
    MUSIC_FUNCS = {
        0: _gen_music_lvl1,
        1: _gen_music_lvl2,
        2: _gen_music_lvl3,
        3: _gen_music_lvl4,
        4: _gen_music_lvl5,
    }

    def __init__(self):
        self.player = self._find_player()
        self.process = None
        self.current_track = None
        self.enabled = True

    def _find_player(self):
        for cmd in ['aplay', 'pw-play', 'paplay']:
            try:
                subprocess.run(['which', cmd], capture_output=True, timeout=1)
                return cmd
            except Exception:
                continue
        return None

    def _make_track(self, level_idx, is_boss=False):
        os.makedirs(SND_DIR, exist_ok=True)
        sr = 22050
        if is_boss or level_idx == 4:
            samples = _gen_music_boss(sr)
        else:
            samples = self.MUSIC_FUNCS[level_idx](sr)
        path = os.path.join(SND_DIR, f"music_{level_idx}_{'boss' if is_boss else 'lvl'}.wav")
        _save_wav(path, samples, sr)
        return path

    def play(self, level_idx, is_boss=False):
        self.stop()
        if not self.enabled or self.player is None:
            return
        key = f"{level_idx}_{'boss' if is_boss else 'lvl'}"
        path = os.path.join(SND_DIR, f"music_{key}.wav")
        if not os.path.exists(path):
            path = self._make_track(level_idx, is_boss)
        try:
            self.process = subprocess.Popen(
                [self.player, '-q', '--loop', path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self.current_track = key
        except Exception:
            pass

    def stop(self):
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=0.5)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
            self.process = None
            self.current_track = None

    def cleanup(self):
        self.stop()

# ═══════════════════════════════════════════════════════════════════
#  LEVEL DEFINITIONS — 5 Unique Maps
# ═══════════════════════════════════════════════════════════════════

# Level 1 — The Underhalls (tech base)
MAP1 = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,2,2,2,2,2,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,5,5,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,2,2,1],
    [1,0,0,5,0,5,0,0,0,0,0,3,3,3,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,1,1,1,0,0,0,1,1,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,1,0,1,0,0,0,1,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,1,0,1,0,0,0,1,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,1,1,1,0,0,0,1,1,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,3,3,3,0,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,0,0,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,4,4,4,4,0,0,5,0,0,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,0,0,0,2,2,2,2,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]

# Level 2 — The Crypt (gothic, dark stone, red accents)
MAP2 = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1,0,0,2,2,2,2,2,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,5,0,5,0,0,0,0,0,0,0,0,0,0,0,0,5,0,5,0,0,1],
    [1,0,0,5,5,5,0,0,0,3,3,3,0,3,3,3,0,0,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,3,3,3,0,3,3,3,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,5,0,5,0,0,0,4,4,4,0,4,4,4,0,0,5,0,5,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1,0,0,2,2,2,2,2,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]

# Level 3 — The Foundry (industrial, yellow/orange)
MAP3 = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,0,0,1,1,1,1,0,0,0,0,0,1,1,1,1,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,0,0,0,0,0,1,1,1],
    [1,0,0,2,2,2,0,0,0,0,0,5,0,5,0,0,0,0,0,0,0,1,0,1],
    [1,0,0,2,0,2,0,0,3,3,0,5,0,5,0,0,0,0,0,2,2,1,0,1],
    [1,0,0,2,2,2,0,0,0,0,0,5,5,5,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,4,4,4,4,0,0,0,4,4,4,4,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,4,0,0,4,0,0,0,4,0,0,4,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,4,0,0,4,0,0,0,4,0,0,4,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,4,4,4,4,0,0,0,4,4,4,4,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,2,2,2,0,0,0,0,0,5,0,5,0,0,0,0,0,2,2,2,0,1],
    [1,0,0,2,0,2,0,0,0,0,0,5,0,5,0,0,0,0,0,2,0,2,0,1],
    [1,0,0,2,2,2,0,0,0,0,0,5,5,5,0,0,0,0,0,2,2,2,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,0,0,1,1,1,1,0,0,0,0,0,1,1,1,1,0,0,1,1,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]

# Level 4 — The Void (eldritch, purple/cyan)
MAP4 = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,5,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,5,0,0,5,0,0,3,3,3,3,3,3,0,0,5,0,0,5,0,0,1],
    [1,0,0,5,0,0,5,0,0,0,0,0,0,0,0,0,0,5,0,0,5,0,0,1],
    [1,0,0,5,5,5,5,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,2,2,2,2,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,4,4,4,4,0,0,0,0,0,0,0,0,4,4,4,4,0,0,0,1],
    [1,0,0,0,4,0,0,4,0,0,0,0,0,0,0,0,4,0,0,4,0,0,0,1],
    [1,0,0,0,4,0,0,4,0,0,0,0,0,0,0,0,4,0,0,4,0,0,0,1],
    [1,0,0,0,4,4,4,4,0,0,0,0,0,0,0,0,4,4,4,4,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,5,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,5,0,0,5,0,0,3,3,3,3,3,3,0,0,5,0,0,5,0,0,1],
    [1,0,0,5,0,0,5,0,0,0,0,0,0,0,0,0,0,5,0,0,5,0,0,1],
    [1,0,0,5,5,5,5,0,0,0,0,0,0,0,0,0,0,5,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]

# Level 5 — The Inferno (hell, lava, boss arena)
MAP5 = [
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,5,0,5,0,0,0,0,0,0,0,0,0,0,0,0,5,0,5,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,2,2,2,0,0,0,2,2,2,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,2,0,2,0,0,0,2,0,2,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,2,2,2,0,0,0,2,2,2,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,3,3,3,0,0,0,3,3,3,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,3,0,3,0,0,0,3,0,3,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,3,3,3,0,0,0,3,3,3,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,5,0,5,0,0,0,0,0,0,0,0,0,0,0,0,5,0,5,0,0,1],
    [1,0,0,5,5,5,0,0,0,0,0,0,0,0,0,0,0,0,5,5,5,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
    [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
]

MAP_W = 24
MAP_H = 24

# ── COLOR PAIR IDs ────────────────────────────────────────────────

CP_MENU_TITLE   = 10; CP_MENU_SEL  = 11; CP_MENU_NORM   = 12
CP_HUD          = 13; CP_HP_GREEN  = 14; CP_HP_YELLOW   = 15
CP_HP_RED       = 16; CP_AMMO      = 17; CP_SCORE       = 18
CP_FPS          = 19; CP_CROSSHAIR = 20; CP_WEAPON      = 21
CP_MUZZLE       = 22; CP_GAMEOVER  = 23; CP_WIN         = 24
CP_MINIMAP_PL   = 25; CP_MINIMAP_EN= 26; CP_MINIMAP_HP  = 27
CP_MINIMAP_AM   = 28; CP_MINIMAP_BG= 29; CP_KEYHINT     = 34
CP_WEAPON_DARK  = 35; CP_MAG_EMPTY = 36; CP_MAG_FULL    = 37
CP_TITLE_DECOR  = 38; CP_LEVEL_SEL = 39

# Level-specific wall colors
CP_LV1_WALL1  = 40; CP_LV1_WALL2  = 41; CP_LV1_WALL3  = 42
CP_LV1_WALL4  = 43; CP_LV1_WALL5  = 44; CP_LV1_CEIL   = 45; CP_LV1_FLOOR = 46
CP_LV2_WALL1  = 50; CP_LV2_WALL2  = 51; CP_LV2_WALL3  = 52
CP_LV2_WALL4  = 53; CP_LV2_WALL5  = 54; CP_LV2_CEIL   = 55; CP_LV2_FLOOR = 56
CP_LV3_WALL1  = 60; CP_LV3_WALL2  = 61; CP_LV3_WALL3  = 62
CP_LV3_WALL4  = 63; CP_LV3_WALL5  = 64; CP_LV3_CEIL   = 65; CP_LV3_FLOOR = 66
CP_LV4_WALL1  = 70; CP_LV4_WALL2  = 71; CP_LV4_WALL3  = 72
CP_LV4_WALL4  = 73; CP_LV4_WALL5  = 74; CP_LV4_CEIL   = 75; CP_LV4_FLOOR = 76
CP_LV5_WALL1  = 80; CP_LV5_WALL2  = 81; CP_LV5_WALL3  = 82
CP_LV5_WALL4  = 83; CP_LV5_WALL5  = 84; CP_LV5_CEIL   = 85; CP_LV5_FLOOR = 86

CP_BOSS_HP    = 90; CP_BOSS_NAME = 91; CP_BOSS_PHASE = 92
CP_ENEMY1     = 93; CP_ENEMY2    = 94; CP_ENEMY3     = 95
CP_ENEMY4     = 96; CP_BOSS      = 97; CP_PROJECTILE = 98
CP_DOOR       = 99
CP_DOOR_GLOW  = 100

# ── GAME CONSTANTS ────────────────────────────────────────────────

FOV = math.pi / 3
MOVE_SPEED = 5.0
ROTATE_SPEED = 2.5
PITCH_SPEED = 30.0
PITCH_CLAMP = 20.0

MAX_MAG_SIZE = 10
RELOAD_TIME = 1.2
GUN_DAMAGE = 25

ENEMY_CONFIGS = [
    {'name': 'Zombie',    'hp': 40,  'speed': 1.5, 'damage': 8,  'hit_dist': 0.7, 'chase_dist': 12.0, 'attack_cd': 1.0, 'color': CP_ENEMY1, 'score': 100},
    {'name': 'Knight',    'hp': 75,  'speed': 2.0, 'damage': 12, 'hit_dist': 0.8, 'chase_dist': 14.0, 'attack_cd': 0.9, 'color': CP_ENEMY2, 'score': 150},
    {'name': 'Enforcer',  'hp': 50,  'speed': 2.2, 'damage': 15, 'hit_dist': 1.5, 'chase_dist': 16.0, 'attack_cd': 1.5, 'color': CP_ENEMY3, 'score': 200},
    {'name': 'Shambler',  'hp': 100, 'speed': 1.2, 'damage': 20, 'hit_dist': 0.9, 'chase_dist': 10.0, 'attack_cd': 1.2, 'color': CP_ENEMY4, 'score': 250},
]

BOSS_CONFIG = {
    'name': 'CHTHON', 'hp': 500, 'speed': 1.0, 'damage': 25,
    'hit_dist': 1.5, 'chase_dist': 18.0, 'attack_cd': 1.5,
    'rage_speed': 2.5, 'rage_damage': 35,
    'fireball_speed': 4.0, 'fireball_damage': 15, 'fireball_cd': 2.0,
    'multi_fireball_count': 3, 'score': 1000,
}

SHADE_WALL = "\u2588\u2593\u2592\u2591 "
SHADE_FLOOR = "=#-.. "
SHADE_CEIL = "\u2588\u2593\u2592\u2591\u00b7 "
KNOCKBACK = 2.0
SCORE_PER_PICKUP = 25

# ── LEVEL CONFIGURATIONS ──────────────────────────────────────────

LEVELS = [
    {
        'name': 'The Underhalls', 'subtitle': 'Tech Base \u2014 Brown & Green',
        'map': MAP1, 'start_x': 2.5, 'start_y': 2.5, 'start_angle': 0.0,
        'enemy_spawns': [(6.5, 6.5), (17.5, 5.5), (6.5, 17.5), (17.5, 17.5), (12.5, 12.5)],
        'enemy_type': 0,
        'pickups': [(4.5, 8.5, 'health'), (12.5, 17.5, 'health'), (18.5, 12.5, 'health'), (11.5, 5.5, 'health')],
        'walls': {1: ('#', CP_LV1_WALL1, 1.0), 2: ('&', CP_LV1_WALL2, 1.0), 3: ('%', CP_LV1_WALL3, 1.0), 4: ('@', CP_LV1_WALL4, 1.0), 5: ('=', CP_LV1_WALL5, 0.5)},
        'ceil_fg': CP_LV1_CEIL, 'floor_fg': CP_LV1_FLOOR,
        'door_spawn': (22.5, 14.5),
    },
    {
        'name': 'The Crypt', 'subtitle': 'Gothic \u2014 Dark Stone & Crimson',
        'map': MAP2, 'start_x': 2.5, 'start_y': 11.5, 'start_angle': 0.0,
        'enemy_spawns': [(6.5, 3.5), (17.5, 3.5), (6.5, 19.5), (17.5, 19.5), (12.5, 6.5), (12.5, 17.5), (9.5, 12.5)],
        'enemy_type': 1,
        'pickups': [(4.5, 4.5, 'health'), (19.5, 4.5, 'health'), (4.5, 19.5, 'health'), (12.5, 12.5, 'health')],
        'walls': {1: ('#', CP_LV2_WALL1, 1.0), 2: ('&', CP_LV2_WALL2, 1.0), 3: ('%', CP_LV2_WALL3, 1.0), 4: ('@', CP_LV2_WALL4, 1.0), 5: ('=', CP_LV2_WALL5, 0.5)},
        'ceil_fg': CP_LV2_CEIL, 'floor_fg': CP_LV2_FLOOR,
        'door_spawn': (22.5, 18.5),
    },
    {
        'name': 'The Foundry', 'subtitle': 'Industrial \u2014 Yellow & Grey Steel',
        'map': MAP3, 'start_x': 2.5, 'start_y': 2.5, 'start_angle': 0.0,
        'enemy_spawns': [(11.5, 3.5), (5.5, 8.5), (18.5, 8.5), (5.5, 15.5), (18.5, 15.5), (11.5, 20.5), (9.5, 11.5), (15.5, 11.5)],
        'enemy_type': 2,
        'pickups': [(11.5, 5.5, 'health'), (11.5, 18.5, 'health'), (5.5, 11.5, 'health'), (18.5, 11.5, 'health'), (11.5, 11.5, 'ammo')],
        'walls': {1: ('#', CP_LV3_WALL1, 1.0), 2: ('&', CP_LV3_WALL2, 1.0), 3: ('%', CP_LV3_WALL3, 1.0), 4: ('@', CP_LV3_WALL4, 1.0), 5: ('=', CP_LV3_WALL5, 0.5)},
        'ceil_fg': CP_LV3_CEIL, 'floor_fg': CP_LV3_FLOOR,
        'door_spawn': (22.5, 14.5),
    },
    {
        'name': 'The Void', 'subtitle': 'Eldritch \u2014 Purple & Cyan',
        'map': MAP4, 'start_x': 2.5, 'start_y': 11.5, 'start_angle': 0.0,
        'enemy_spawns': [(6.5, 4.5), (17.5, 4.5), (6.5, 19.5), (17.5, 19.5), (11.5, 8.5), (11.5, 15.5), (3.5, 11.5), (20.5, 11.5), (11.5, 3.5)],
        'enemy_type': 3,
        'pickups': [(6.5, 6.5, 'health'), (17.5, 6.5, 'health'), (6.5, 17.5, 'health'), (17.5, 17.5, 'health'), (11.5, 11.5, 'health')],
        'walls': {1: ('#', CP_LV4_WALL1, 1.0), 2: ('&', CP_LV4_WALL2, 1.0), 3: ('%', CP_LV4_WALL3, 1.0), 4: ('@', CP_LV4_WALL4, 1.0), 5: ('=', CP_LV4_WALL5, 0.5)},
        'ceil_fg': CP_LV4_CEIL, 'floor_fg': CP_LV4_FLOOR,
        'door_spawn': (22.5, 10.5),
    },
    {
        'name': 'The Inferno', 'subtitle': 'Hell \u2014 Lava & Obsidian [BOSS]',
        'map': MAP5, 'start_x': 2.5, 'start_y': 11.5, 'start_angle': 0.0,
        'enemy_spawns': [(6.5, 8.5), (17.5, 8.5), (6.5, 15.5), (17.5, 15.5), (11.5, 5.5), (11.5, 18.5), (3.5, 3.5), (20.5, 20.5)],
        'enemy_type': 3,
        'pickups': [(11.5, 2.5, 'health'), (11.5, 20.5, 'health'), (2.5, 11.5, 'health'), (20.5, 11.5, 'health'), (11.5, 11.5, 'health'), (6.5, 11.5, 'health')],
        'walls': {1: ('#', CP_LV5_WALL1, 1.0), 2: ('&', CP_LV5_WALL2, 1.0), 3: ('%', CP_LV5_WALL3, 1.0), 4: ('@', CP_LV5_WALL4, 1.0), 5: ('=', CP_LV5_WALL5, 0.5)},
        'ceil_fg': CP_LV5_CEIL, 'floor_fg': CP_LV5_FLOOR,
        'is_boss_level': True, 'boss_spawn': (11.5, 11.5),
        'door_spawn': (22.5, 11.5),
    },
]


# ═══════════════════════════════════════════════════════════════════
#  UTILITY
# ═══════════════════════════════════════════════════════════════════

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def load_map(map_data):
    return [row[:] for row in map_data]

# ═══════════════════════════════════════════════════════════════════
#  SCREEN BUFFER
# ═══════════════════════════════════════════════════════════════════

class ScreenBuf:
    """Character + color-pair 2D buffer for flicker-free rendering."""
    def __init__(self, h, w):
        self.h = h
        self.w = w
        self.chars = [[' ']*w for _ in range(h)]
        self.colors = [[0]*w for _ in range(h)]

    def resize(self, h, w):
        if self.h == h and self.w == w:
            return
        new_chars = [[' ']*w for _ in range(h)]
        new_colors = [[0]*w for _ in range(h)]
        for y in range(min(h, self.h)):
            for x in range(min(w, self.w)):
                new_chars[y][x] = self.chars[y][x]
                new_colors[y][x] = self.colors[y][x]
        self.chars = new_chars
        self.colors = new_colors
        self.h = h
        self.w = w

    def set(self, y, x, ch, cp=0):
        if 0 <= y < self.h and 0 <= x < self.w:
            self.chars[y][x] = ch
            self.colors[y][x] = cp

    def clear(self):
        for y in range(self.h):
            for x in range(self.w):
                self.chars[y][x] = ' '
                self.colors[y][x] = 0

    def draw(self, stdscr):
        for y in range(self.h):
            try:
                stdscr.move(y, 0)
            except curses.error:
                continue
            row = self.chars[y]
            cps = self.colors[y]
            i = 0
            while i < self.w:
                ch = row[i]
                cp = cps[i]
                j = i
                while j < self.w and cps[j] == cp and row[j] == ch:
                    j += 1
                for k in range(i, j):
                    if y < self.h - 1 or k < self.w - 1:
                        try:
                            stdscr.addch(y, k, ch, curses.color_pair(cp))
                        except curses.error:
                            pass
                i = j


# ═══════════════════════════════════════════════════════════════════
#  GAME OBJECTS
# ═══════════════════════════════════════════════════════════════════

class Player:
    def __init__(self, x, y, angle):
        self.x = x
        self.y = y
        self.z = 0.0
        self.vz = 0.0
        self.pitch = 0.0
        self.angle = angle
        self.health = 100
        self.max_health = 100
        self.magazine = MAX_MAG_SIZE
        self.is_reloading = False
        self.reload_timer = 0.0
        self.shoot_timer = 0.0
        self.muzzle_flash = 0
        self.headbob = 0.0
        self.score = 0
        self.recoil = 0.0
        self.screen_shake = 0.0

    def alive(self):
        return self.health > 0

    def can_shoot(self):
        return (self.shoot_timer <= 0 and not self.is_reloading
                and self.magazine > 0 and self.alive())

    def start_reload(self):
        if not self.is_reloading and self.magazine < MAX_MAG_SIZE and self.alive():
            self.is_reloading = True
            self.reload_timer = RELOAD_TIME

    def update_reload(self, dt):
        if self.is_reloading:
            self.reload_timer -= dt
            if self.reload_timer <= 0:
                self.magazine = MAX_MAG_SIZE
                self.is_reloading = False
                self.reload_timer = 0.0
                return True
        return False


class Enemy:
    def __init__(self, x, y, enemy_type=0):
        self.x = x
        self.y = y
        self.z = 0.0
        self.type = enemy_type
        config = ENEMY_CONFIGS[enemy_type]
        self.max_health = config['hp']
        self.health = self.max_health
        self.alive = True
        self.attack_timer = 0.0
        self.hurt_timer = 0.0
        self.speed = config['speed']
        self.damage = config['damage']
        self.hit_dist = config['hit_dist']
        self.chase_dist = config['chase_dist']
        self.attack_cd = config['attack_cd']
        self.color = config['color']
        self.score_value = config['score']
        self.name = config['name']

    def hurt(self, damage):
        self.health -= damage
        self.hurt_timer = 0.15
        return self.health <= 0


class Boss:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.z = 0.0
        self.max_health = BOSS_CONFIG['hp']
        self.health = self.max_health
        self.alive = True
        self.hurt_timer = 0.0
        self.attack_timer = 0.0
        self.fireball_timer = 0.0
        self.speed = BOSS_CONFIG['speed']
        self.damage = BOSS_CONFIG['damage']
        self.hit_dist = BOSS_CONFIG['hit_dist']
        self.chase_dist = BOSS_CONFIG['chase_dist']
        self.attack_cd = BOSS_CONFIG['attack_cd']
        self.name = BOSS_CONFIG['name']
        self.score_value = BOSS_CONFIG['score']
        self.phase = 1
        self.rage_active = False
        self.roar_timer = 2.0
        self.has_roared = False

    def update_phase(self):
        hp_pct = self.health / self.max_health
        if hp_pct <= 0.3:
            self.phase = 3
            self.speed = BOSS_CONFIG['rage_speed']
            self.damage = BOSS_CONFIG['rage_damage']
            self.rage_active = True
        elif hp_pct <= 0.6:
            self.phase = 2
            self.speed = BOSS_CONFIG['speed'] * 1.5

    def hurt(self, damage):
        self.health -= damage
        self.hurt_timer = 0.2
        self.update_phase()
        if self.health <= 0:
            self.alive = False
            return True
        return False


class Pickup:
    def __init__(self, x, y, typ):
        self.x = x
        self.y = y
        self.z = 0.0
        self.type = typ
        self.active = True
        self.bob_offset = random.random() * math.pi * 2


class Projectile:
    def __init__(self, x, y, dx, dy, speed, damage, from_boss=False):
        self.x = x
        self.y = y
        self.z = 0.0
        self.dx = dx
        self.dy = dy
        self.speed = speed
        self.damage = damage
        self.from_boss = from_boss
        self.alive = True
        self.dist_traveled = 0.0
        self.max_dist = 30.0

    def update(self, dt, level_map):
        if not self.alive:
            return
        move = self.speed * dt
        nx = self.x + self.dx * move
        ny = self.y + self.dy * move
        self.dist_traveled += move

        if self.dist_traveled > self.max_dist:
            self.alive = False
            return

        if (int(ny) < 0 or int(ny) >= MAP_H or
            int(nx) < 0 or int(nx) >= MAP_W or
            level_map[int(ny)][int(nx)] > 0):
            self.alive = False
            return

        self.x = nx
        self.y = ny

# ═══════════════════════════════════════════════════════════════════
#  MAIN GAME CLASS
# ═══════════════════════════════════════════════════════════════════

class Game:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self._init_terminal()
        self._init_colors()
        self.screen = ScreenBuf(self.h, self.w)
        self.sound = SoundEngine()
        self.sound.load()
        self.music = MusicEngine()

        self.state = "menu"
        self.menu_idx = 0
        self.menu_items = ["NEW GAME", "SELECT LEVEL", "HOW TO PLAY", "QUIT"]
        self.selected_level = 0
        self.current_level = 0
        self.frame_count = 0
        self.last_time = time.time()
        self.dt = 1.0 / 30.0
        self.fps = 30
        self.fps_acc = 0.0
        self.fps_cnt = 0
        self.show_minimap = True
        self.level_select_idx = 0
        self.completed_levels = [False] * len(LEVELS)
        self.game_won = False

        self.player = None
        self.enemies = []
        self.pickups = []
        self.level_map = None
        self.boss = None
        self.projectiles = []
        self.door = None  # {x, y, active} — exit door after enemies cleared
        self._depth_buf = []
        self.shake_x = 0
        self.shake_y = 0

        # Viewport — target 1080p terminal resolution
        # At ~5px per char width, 2x height, 384x216 chars ≈ 1920x1080
        self.target_w = 384
        self.target_h = 216
        self.view_off_x = 0
        self.view_off_y = 0
        self.view_w = 0
        self.view_h = 0

    def reset_for_level(self, level_idx):
        lvl = LEVELS[level_idx]
        self.current_level = level_idx
        self.player = Player(lvl['start_x'], lvl['start_y'], lvl['start_angle'])
        self.enemies = []
        self.pickups = []
        self.level_map = load_map(lvl['map'])
        self.boss = None
        self.projectiles = []
        self.door = None
        self.shake_x = 0
        self.shake_y = 0

        for spawn in lvl['enemy_spawns']:
            self.enemies.append(Enemy(spawn[0], spawn[1], lvl['enemy_type']))

        for p in lvl['pickups']:
            self.pickups.append(Pickup(p[0], p[1], p[2]))

        if lvl.get('is_boss_level'):
            bs = lvl['boss_spawn']
            self.boss = Boss(bs[0], bs[1])

        # Start level music
        self.music.play(level_idx)

    def _init_terminal(self):
        curses.curs_set(0)
        curses.noecho()
        curses.cbreak()
        self.stdscr.keypad(True)
        self.stdscr.nodelay(True)
        self.h, self.w = self.stdscr.getmaxyx()
        if self.h < 24 or self.w < 80:
            self.stdscr.addstr(0, 0, "Terminal too small! Need at least 80x24.")
            self.stdscr.refresh()
            time.sleep(2)
            sys.exit(1)

    def _init_colors(self):
        if not curses.has_colors():
            return
        curses.start_color()
        curses.use_default_colors()

        # Base wall colors
        curses.init_pair(1, curses.COLOR_WHITE,   -1)
        curses.init_pair(2, curses.COLOR_RED,     -1)
        curses.init_pair(3, curses.COLOR_YELLOW,  -1)
        curses.init_pair(4, curses.COLOR_CYAN,    -1)
        curses.init_pair(5, curses.COLOR_GREEN,   -1)

        # Menu / HUD
        curses.init_pair(CP_MENU_TITLE,  curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_MENU_SEL,    curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_MENU_NORM,   curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_HUD,         curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_HP_GREEN,    curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_HP_YELLOW,   curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_HP_RED,      curses.COLOR_RED,     -1)
        curses.init_pair(CP_AMMO,        curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_SCORE,       curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_FPS,         curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_CROSSHAIR,   curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_WEAPON,      curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_WEAPON_DARK, curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_MUZZLE,      curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_GAMEOVER,    curses.COLOR_RED,     -1)
        curses.init_pair(CP_WIN,         curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_MINIMAP_PL,  curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_MINIMAP_EN,  curses.COLOR_RED,     -1)
        curses.init_pair(CP_MINIMAP_HP,  curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_MINIMAP_AM,  curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_MINIMAP_BG,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_KEYHINT,     curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_MAG_EMPTY,   curses.COLOR_RED,     -1)
        curses.init_pair(CP_MAG_FULL,    curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_TITLE_DECOR, curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_LEVEL_SEL,   curses.COLOR_CYAN,    -1)

        # Enemy colors
        curses.init_pair(CP_ENEMY1,      curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_ENEMY2,      curses.COLOR_RED,     -1)
        curses.init_pair(CP_ENEMY3,      curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_ENEMY4,      curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_BOSS,        curses.COLOR_RED,     -1)
        curses.init_pair(CP_PROJECTILE,  curses.COLOR_RED,     -1)
        curses.init_pair(CP_BOSS_HP,     curses.COLOR_RED,     -1)
        curses.init_pair(CP_BOSS_NAME,   curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_BOSS_PHASE,  curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_DOOR,        curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_DOOR_GLOW,   curses.COLOR_GREEN,   -1)

        # Level 1: Underhalls
        curses.init_pair(CP_LV1_WALL1, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV1_WALL2, curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_LV1_WALL3, curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_LV1_WALL4, curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_LV1_WALL5, curses.COLOR_GREEN,   -1)
        curses.init_pair(CP_LV1_CEIL,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_LV1_FLOOR, curses.COLOR_WHITE,   -1)

        # Level 2: Crypt
        curses.init_pair(CP_LV2_WALL1, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV2_WALL2, curses.COLOR_RED,     -1)
        curses.init_pair(CP_LV2_WALL3, curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_LV2_WALL4, curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_LV2_WALL5, curses.COLOR_RED,     -1)
        curses.init_pair(CP_LV2_CEIL,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_LV2_FLOOR, curses.COLOR_WHITE,   -1)

        # Level 3: Foundry
        curses.init_pair(CP_LV3_WALL1, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV3_WALL2, curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_LV3_WALL3, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV3_WALL4, curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_LV3_WALL5, curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_LV3_CEIL,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_LV3_FLOOR, curses.COLOR_WHITE,   -1)

        # Level 4: Void
        curses.init_pair(CP_LV4_WALL1, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV4_WALL2, curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_LV4_WALL3, curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_LV4_WALL4, curses.COLOR_CYAN,    -1)
        curses.init_pair(CP_LV4_WALL5, curses.COLOR_MAGENTA, -1)
        curses.init_pair(CP_LV4_CEIL,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_LV4_FLOOR, curses.COLOR_WHITE,   -1)

        # Level 5: Inferno
        curses.init_pair(CP_LV5_WALL1, curses.COLOR_WHITE,   -1)
        curses.init_pair(CP_LV5_WALL2, curses.COLOR_RED,     -1)
        curses.init_pair(CP_LV5_WALL3, curses.COLOR_YELLOW,  -1)
        curses.init_pair(CP_LV5_WALL4, curses.COLOR_RED,     -1)
        curses.init_pair(CP_LV5_WALL5, curses.COLOR_RED,     -1)
        curses.init_pair(CP_LV5_CEIL,  curses.COLOR_BLACK,   -1)
        curses.init_pair(CP_LV5_FLOOR, curses.COLOR_WHITE,   -1)

    # ═══════════════════════════════════════════════════════════════
    #  INPUT
    # ═══════════════════════════════════════════════════════════════

    def handle_input(self):
        keys = []
        while True:
            try:
                key = self.stdscr.getch()
                if key == -1:
                    break
                keys.append(key)
            except curses.error:
                break

        if not keys:
            return

        keys_set = set(keys)
        q_down = ord('q') in keys_set or ord('Q') in keys_set

        if self.state == "menu":
            self._handle_menu(keys_set)
        elif self.state == "level_select":
            self._handle_level_select(keys_set)
        elif self.state == "howto":
            if 27 in keys_set:
                self.state = "menu"
        elif self.state == "playing":
            self._handle_game(keys_set)
        elif self.state == "gameover":
            if any(k in keys_set for k in (ord('\n'), ord(' '))):
                self.state = "menu"
            elif 27 in keys_set:
                self.state = "menu"
        elif self.state == "win":
            if any(k in keys_set for k in (ord('\n'), ord(' '))):
                if self.current_level < len(LEVELS) - 1:
                    self.reset_for_level(self.current_level + 1)
                    self.state = "playing"
                else:
                    self.state = "menu"
            elif 27 in keys_set:
                self.state = "menu"
        elif self.state == "all_complete":
            if any(k in keys_set for k in (ord('\n'), ord(' '), 27)):
                self.state = "menu"

    def _handle_menu(self, keys):
        for key in keys:
            if key in (ord('w'), ord('W'), curses.KEY_UP):
                self.menu_idx = (self.menu_idx - 1) % len(self.menu_items)
                self.sound.play('menu_move')
            elif key in (ord('s'), ord('S'), curses.KEY_DOWN):
                self.menu_idx = (self.menu_idx + 1) % len(self.menu_items)
                self.sound.play('menu_move')
            elif key in (ord('\n'), ord(' ')):
                self.sound.play('menu_select')
                sel = self.menu_items[self.menu_idx]
                if sel == "NEW GAME":
                    self.selected_level = 0
                    self.reset_for_level(0)
                    self.state = "playing"
                elif sel == "SELECT LEVEL":
                    self.state = "level_select"
                    self.level_select_idx = 0
                elif sel == "HOW TO PLAY":
                    self.state = "howto"
                elif sel == "QUIT":
                    sys.exit(0)
            elif key in (ord('q'), ord('Q')):
                sys.exit(0)

    def _handle_level_select(self, keys):
        for key in keys:
            if key in (ord('w'), ord('W'), curses.KEY_UP):
                self.level_select_idx = (self.level_select_idx - 1) % len(LEVELS)
                self.sound.play('menu_move')
            elif key in (ord('s'), ord('S'), curses.KEY_DOWN):
                self.level_select_idx = (self.level_select_idx + 1) % len(LEVELS)
                self.sound.play('menu_move')
            elif key in (ord('\n'), ord(' ')):
                self.sound.play('menu_select')
                self.selected_level = self.level_select_idx
                self.reset_for_level(self.selected_level)
                self.state = "playing"
            elif 27 in keys:
                self.state = "menu"
            elif key in (ord('q'), ord('Q')):
                self.state = "menu"

    def _handle_game(self, keys):
        dt = self.dt
        p = self.player
        if not p:
            return

        # Camera: Arrow keys
        if curses.KEY_LEFT in keys:
            p.angle -= ROTATE_SPEED * dt
            if p.angle < 0: p.angle += 2*math.pi
        if curses.KEY_RIGHT in keys:
            p.angle += ROTATE_SPEED * dt
            if p.angle >= 2*math.pi: p.angle -= 2*math.pi
        if curses.KEY_UP in keys:
            p.pitch -= PITCH_SPEED * dt
        if curses.KEY_DOWN in keys:
            p.pitch += PITCH_SPEED * dt
        p.pitch = clamp(p.pitch, -PITCH_CLAMP, PITCH_CLAMP)

        # Movement: WASD
        dx = math.cos(p.angle)
        dy = math.sin(p.angle)
        move_fwd = 0.0
        move_strafe = 0.0

        if ord('w') in keys or ord('W') in keys:
            move_fwd += MOVE_SPEED * dt
        if ord('s') in keys or ord('S') in keys:
            move_fwd -= MOVE_SPEED * dt
        if ord('a') in keys or ord('A') in keys:
            move_strafe -= MOVE_SPEED * dt
        if ord('d') in keys or ord('D') in keys:
            move_strafe += MOVE_SPEED * dt

        if move_fwd != 0:
            nx = p.x + dx * move_fwd
            ny = p.y + dy * move_fwd
            if self.level_map[int(ny)][int(nx)] == 0:
                p.x = nx
                p.y = ny
            else:
                if self.level_map[int(p.y)][int(nx)] == 0:
                    p.x = nx
                if self.level_map[int(ny)][int(p.x)] == 0:
                    p.y = ny

        if move_strafe != 0:
            sx = -dy * move_strafe
            sy = dx * move_strafe
            nx = p.x + sx
            ny = p.y + sy
            if self.level_map[int(ny)][int(nx)] == 0:
                p.x = nx
                p.y = ny
            else:
                if self.level_map[int(p.y)][int(nx)] == 0:
                    p.x = nx
                if self.level_map[int(ny)][int(p.x)] == 0:
                    p.y = ny

        p.x = clamp(p.x, 0.5, MAP_W - 1.5)
        p.y = clamp(p.y, 0.5, MAP_H - 1.5)

        moving = (move_fwd != 0 or move_strafe != 0)
        if moving:
            p.headbob = math.sin(time.time() * 12) * 0.06
        else:
            p.headbob *= 0.9

        # Shoot: SPACE
        if ord(' ') in keys:
            if p.can_shoot():
                self._shoot()
            elif p.magazine <= 0 and not p.is_reloading and p.alive():
                p.start_reload()
                self.sound.play('empty')

        # Reload: R
        if ord('r') in keys or ord('R') in keys:
            if not p.is_reloading and p.magazine < MAX_MAG_SIZE and p.alive():
                p.start_reload()
                self.sound.play('reload')

        # Toggle minimap: M
        if ord('m') in keys or ord('M') in keys:
            self.show_minimap = not self.show_minimap

        # Quit: ESC
        if 27 in keys:
            self.state = "level_select"
            self.music.stop()

    def _shoot(self):
        p = self.player
        if p.magazine <= 0 or p.is_reloading or not p.alive():
            return

        p.magazine -= 1
        p.shoot_timer = 0.3
        p.muzzle_flash = 4
        p.recoil = 0.3
        p.screen_shake = 0.08
        self.sound.play('shoot')

        self._shoot_hitscan(FOV / 6, 25.0, GUN_DAMAGE)

        if p.magazine <= 0 and p.alive():
            p.start_reload()
            self.sound.play('reload')

    def _shoot_hitscan(self, spread_angle, max_dist, damage):
        p = self.player
        best_enemy = None
        best_dist = max_dist

        for e in self.enemies:
            if not e.alive:
                continue
            edx = e.x - p.x
            edy = e.y - p.y
            dist = math.hypot(edx, edy)
            if dist < 0.3:
                continue
            angle_to = math.atan2(edy, edx)
            diff = angle_to - p.angle
            while diff > math.pi: diff -= 2*math.pi
            while diff < -math.pi: diff += 2*math.pi

            if abs(diff) < spread_angle and dist < max_dist:
                if not self._ray_intersect_wall(p.x, p.y, edx/dist, edy/dist, dist):
                    if dist < best_dist:
                        best_dist = dist
                        best_enemy = e

        # Check boss hit
        if self.boss and self.boss.alive:
            edx = self.boss.x - p.x
            edy = self.boss.y - p.y
            dist = math.hypot(edx, edy)
            if dist < max_dist and dist > 0.3:
                angle_to = math.atan2(edy, edx)
                diff = angle_to - p.angle
                while diff > math.pi: diff -= 2*math.pi
                while diff < -math.pi: diff += 2*math.pi
                boss_spread = spread_angle * 2.5
                if abs(diff) < boss_spread and not self._ray_intersect_wall(p.x, p.y, edx/dist, edy/dist, dist):
                    if dist < best_dist:
                        best_enemy = None
                    boss_killed = self.boss.hurt(damage)
                    self.sound.play('boss_hit')
                    self.boss.x += (edx / dist) * KNOCKBACK * 0.5
                    self.boss.y += (edy / dist) * KNOCKBACK * 0.5
                    self.boss.x = clamp(self.boss.x, 2.0, MAP_W - 3.0)
                    self.boss.y = clamp(self.boss.y, 2.0, MAP_H - 3.0)
                    if boss_killed:
                        p.score += self.boss.score_value
                        self.sound.play('level_done')

        if best_enemy:
            e = best_enemy
            killed = e.hurt(damage)
            self.sound.play('hit')
            edx = e.x - p.x
            edy = e.y - p.y
            ed = math.hypot(edx, edy)
            if ed > 0.01:
                e.x += (edx / ed) * KNOCKBACK
                e.y += (edy / ed) * KNOCKBACK
            e.x = clamp(e.x, 1.0, MAP_W - 2.0)
            e.y = clamp(e.y, 1.0, MAP_H - 2.0)
            if killed:
                e.alive = False
                p.score += e.score_value

    def _ray_intersect_wall(self, ox, oy, dx, dy, max_dist):
        map_x = int(ox)
        map_y = int(oy)
        delta_x = abs(1.0 / dx) if dx != 0 else 1e30
        delta_y = abs(1.0 / dy) if dy != 0 else 1e30
        step_x = 1 if dx > 0 else -1
        step_y = 1 if dy > 0 else -1
        sd_x = (map_x + 1.0 - ox) * delta_x if dx > 0 else (ox - map_x) * delta_x
        sd_y = (map_y + 1.0 - oy) * delta_y if dy > 0 else (oy - map_y) * delta_y

        for _ in range(64):
            if sd_x < sd_y:
                sd_x += delta_x
                map_x += step_x
            else:
                sd_y += delta_y
                map_y += step_y
            dist = min(sd_x, sd_y)
            if dist > max_dist:
                return False
            if map_x < 0 or map_x >= MAP_W or map_y < 0 or map_y >= MAP_H:
                return True
            if self.level_map[map_y][map_x] > 0:
                return True
        return False

    # ═══════════════════════════════════════════════════════════════
    #  UPDATE
    # ═══════════════════════════════════════════════════════════════

    def update(self):
        if self.state != "playing":
            return

        p = self.player
        dt = self.dt

        # Gravity
        p.z += p.vz * dt
        if p.z > 0:
            p.vz -= 5.0 * dt
        else:
            p.z = 0.0
            p.vz = 0.0

        # Reload
        p.update_reload(dt)

        # Cooldowns
        if p.shoot_timer > 0:
            p.shoot_timer -= dt
        if p.muzzle_flash > 0:
            p.muzzle_flash -= 1
        if p.recoil > 0:
            p.recoil -= dt * 2
        if p.screen_shake > 0:
            p.screen_shake -= dt * 4
            self.shake_x = int((random.random() - 0.5) * p.screen_shake * 40)
            self.shake_y = int((random.random() - 0.5) * p.screen_shake * 40)
        else:
            self.shake_x = 0
            self.shake_y = 0

        # Update enemies
        for e in self.enemies:
            if not e.alive:
                continue
            if e.hurt_timer > 0:
                e.hurt_timer -= dt
            if e.attack_timer > 0:
                e.attack_timer -= dt

            edx = p.x - e.x
            edy = p.y - e.y
            dist = math.hypot(edx, edy)

            if dist < e.chase_dist and dist > e.hit_dist:
                speed = e.speed * dt
                nx = e.x + (edx / dist) * speed
                ny = e.y + (edy / dist) * speed
                if self.level_map[int(ny)][int(nx)] == 0:
                    e.x = nx
                    e.y = ny
                else:
                    if self.level_map[int(e.y)][int(nx)] == 0:
                        e.x = nx
                    elif self.level_map[int(ny)][int(e.x)] == 0:
                        e.y = ny
                e.x = clamp(e.x, 1.0, MAP_W - 2.0)
                e.y = clamp(e.y, 1.0, MAP_H - 2.0)

            if dist < e.hit_dist and e.attack_timer <= 0 and p.alive():
                p.health -= e.damage
                e.attack_timer = e.attack_cd
                p.screen_shake = 0.15
                self.sound.play('hurt')
                if p.health <= 0:
                    p.health = 0
                    self.state = "gameover"
                    self.sound.play('player_die')
                    self.music.stop()

        # Update boss
        if self.boss and self.boss.alive:
            if self.music.current_track != f"{self.current_level}_boss":
                self.music.play(self.current_level, is_boss=True)
            self._update_boss(dt)

        # Update projectiles
        self._update_projectiles(dt)

        # Pickups
        for pk in self.pickups:
            if not pk.active:
                continue
            dist = math.hypot(p.x - pk.x, p.y - pk.y)
            if dist < 0.6:
                pk.active = False
                if pk.type == 'health':
                    p.health = min(p.max_health, p.health + 30)
                elif pk.type == 'ammo':
                    p.magazine = MAX_MAG_SIZE
                p.score += SCORE_PER_PICKUP
                self.sound.play('pickup')

        # Spawn exit door when all enemies are dead
        all_enemies_dead = all(not e.alive for e in self.enemies)
        boss_dead = not self.boss or not self.boss.alive

        if all_enemies_dead and boss_dead and self.door is None:
            ds = LEVELS[self.current_level].get('door_spawn', (self.w//2, self.h//2))
            self.door = {'x': ds[0], 'y': ds[1], 'active': True, 'timer': 0.0}
            self.sound.play('level_done')
            self.music.stop()

        # Check door touch
        if self.door and self.door['active']:
            self.door['timer'] += self.dt
            dx = self.door['x'] - self.player.x
            dy = self.door['y'] - self.player.y
            if math.hypot(dx, dy) < 0.8:
                self.door = None
                self.music.stop()
                if self.current_level < len(LEVELS) - 1:
                    self.completed_levels[self.current_level] = True
                    self.state = "win"
                else:
                    self.completed_levels[self.current_level] = True
                    self.game_won = True
                    self.state = "all_complete"
                    self.sound.play('win')

    def _update_boss(self, dt):
        p = self.player
        boss = self.boss

        if not boss.has_roared:
            boss.roar_timer -= dt
            if boss.roar_timer <= 0:
                self.sound.play('boss_roar')
                boss.has_roared = True

        if boss.hurt_timer > 0:
            boss.hurt_timer -= dt
        if boss.attack_timer > 0:
            boss.attack_timer -= dt
        if boss.fireball_timer > 0:
            boss.fireball_timer -= dt

        edx = p.x - boss.x
        edy = p.y - boss.y
        dist = math.hypot(edx, edy)

        if dist < boss.chase_dist and dist > boss.hit_dist:
            speed = boss.speed * dt
            nx = boss.x + (edx / dist) * speed
            ny = boss.y + (edy / dist) * speed
            if self.level_map[int(ny)][int(nx)] == 0:
                boss.x = nx
                boss.y = ny
            else:
                if self.level_map[int(boss.y)][int(nx)] == 0:
                    boss.x = nx
                elif self.level_map[int(ny)][int(boss.x)] == 0:
                    boss.y = ny
            boss.x = clamp(boss.x, 2.0, MAP_W - 3.0)
            boss.y = clamp(boss.y, 2.0, MAP_H - 3.0)

        # Melee
        if dist < boss.hit_dist and boss.attack_timer <= 0 and p.alive():
            p.health -= boss.damage
            boss.attack_timer = boss.attack_cd
            p.screen_shake = 0.25
            self.sound.play('hurt')
            if p.health <= 0:
                p.health = 0
                self.state = "gameover"
                self.sound.play('player_die')
                self.music.stop()

        # Fireballs (phase 2+)
        if boss.phase >= 2 and boss.fireball_timer <= 0 and p.alive():
            if dist < boss.chase_dist:
                num_fireballs = 1
                if boss.phase >= 3:
                    num_fireballs = BOSS_CONFIG['multi_fireball_count']

                for i in range(num_fireballs):
                    spread = (i - (num_fireballs - 1) / 2) * 0.15
                    angle = math.atan2(edy, edx) + spread
                    fdx = math.cos(angle)
                    fdy = math.sin(angle)
                    proj = Projectile(
                        boss.x + fdx * 1.0,
                        boss.y + fdy * 1.0,
                        fdx, fdy,
                        BOSS_CONFIG['fireball_speed'],
                        BOSS_CONFIG['fireball_damage'],
                        from_boss=True
                    )
                    self.projectiles.append(proj)

                boss.fireball_timer = BOSS_CONFIG['fireball_cd']
                self.sound.play('fireball')

    def _update_projectiles(self, dt):
        p = self.player
        for proj in self.projectiles[:]:
            if not proj.alive:
                continue
            proj.update(dt, self.level_map)

            if not proj.alive:
                continue

            dx = p.x - proj.x
            dy = p.y - proj.y
            dist = math.hypot(dx, dy)
            if dist < 0.5 and p.alive():
                p.health -= proj.damage
                p.screen_shake = 0.15
                self.sound.play('hurt')
                proj.alive = False
                if p.health <= 0:
                    p.health = 0
                    self.state = "gameover"
                    self.sound.play('player_die')
                    self.music.stop()

        self.projectiles = [p for p in self.projectiles if p.alive]

    # ═══════════════════════════════════════════════════════════════
    #  RENDER
    # ═══════════════════════════════════════════════════════════════

    def render(self):
        self.h, self.w = self.stdscr.getmaxyx()
        if self.h < 24 or self.w < 80:
            return

        # 1080p viewport centering: cap effective resolution and center
        self.view_w = min(self.w, self.target_w)
        self.view_h = min(self.h, self.target_h)
        self.view_off_x = max(0, (self.w - self.target_w) // 2) if self.w > self.target_w else 0
        self.view_off_y = max(0, (self.h - self.target_h) // 2) if self.h > self.target_h else 0

        self.screen.resize(self.h, self.w)

        if self.state == "menu":
            self._render_menu()
        elif self.state == "level_select":
            self._render_level_select()
        elif self.state == "howto":
            self._render_howto()
        elif self.state in ("playing", "gameover", "win", "all_complete"):
            self._render_3d()
            self._render_enemy_sprites()
            self._render_projectiles()
            self._render_door()
            self._render_weapon()
            self._render_crosshair()
            if self.show_minimap and self.w >= 110:
                self._render_minimap()
            self._render_hud()
            if self.boss and self.boss.alive:
                self._render_boss_hp()
            if self.state == "gameover":
                self._render_overlay("GAME OVER", CP_GAMEOVER)
            elif self.state == "win":
                self._render_overlay("LEVEL COMPLETE!", CP_WIN)
            elif self.state == "all_complete":
                self._render_game_complete()

        self.screen.draw(self.stdscr)
        try:
            self.stdscr.move(0, 0)
            self.stdscr.noutrefresh()
            curses.doupdate()
        except curses.error:
            pass

    # ═══════════════════════════════════════════════════════════════
    #  3D RAYCASTING
    # ═══════════════════════════════════════════════════════════════

    def _render_3d(self):
        h = self.h
        w = self.w
        view_h = self.view_h - 1
        half_h = view_h // 2
        p = self.player

        lvl = LEVELS[self.current_level]
        wall_defs = lvl['walls']
        ceil_fg = lvl['ceil_fg']
        floor_fg = lvl['floor_fg']

        off_x = self.view_off_x
        off_y = self.view_off_y
        vw = self.view_w
        vh = self.view_h

        self._depth_buf = [1e30] * vw

        for col in range(vw):
            ray_angle = p.angle - FOV/2 + (FOV * col / max(vw-1, 1))
            dx = math.cos(ray_angle)
            dy = math.sin(ray_angle)

            map_x = int(p.x)
            map_y = int(p.y)
            delta_x = abs(1.0 / dx) if dx != 0 else 1e30
            delta_y = abs(1.0 / dy) if dy != 0 else 1e30
            step_x = 1 if dx > 0 else -1
            step_y = 1 if dy > 0 else -1
            sd_x = (map_x + 1.0 - p.x) * delta_x if dx > 0 else (p.x - map_x) * delta_x
            sd_y = (map_y + 1.0 - p.y) * delta_y if dy > 0 else (p.y - map_y) * delta_y
            side = 0
            hit = False
            wall_type = 0

            for _ in range(64):
                if sd_x < sd_y:
                    sd_x += delta_x
                    map_x += step_x
                    side = 0
                else:
                    sd_y += delta_y
                    map_y += step_y
                    side = 1

                if map_x < 0 or map_x >= MAP_W or map_y < 0 or map_y >= MAP_H:
                    break

                wall_type = self.level_map[map_y][map_x]
                if wall_type > 0:
                    hit = True
                    break

            if not hit:
                for row in range(vh):
                    self.screen.set(row + off_y, col + off_x, ' ')
                self._depth_buf[col] = 1e30
                continue

            if side == 0:
                perp_dist = (map_x - p.x + (1 - step_x) / 2) / dx
            else:
                perp_dist = (map_y - p.y + (1 - step_y) / 2) / dy

            if perp_dist < 0.001:
                perp_dist = 0.001

            wall_char, color_pair, h_scale = wall_defs.get(wall_type, ('#', 1, 1.0))
            wall_height = int((vh / perp_dist) * h_scale)

            horizon = half_h + int(p.pitch) + self.shake_y + off_y
            z_offset = int((p.z + p.headbob) * vh / max(perp_dist, 0.01))

            base_wall_height = int(vh / perp_dist)
            wall_bot = horizon + base_wall_height // 2 + z_offset
            wall_top = wall_bot - wall_height

            if wall_top < 0:
                wall_top = 0
            if wall_bot >= vh:
                wall_bot = vh - 1

            shade_idx = int(perp_dist * 0.4)
            if shade_idx > len(SHADE_WALL) - 1:
                shade_idx = len(SHADE_WALL) - 1
            if side == 1:
                shade_idx = min(shade_idx + 1, len(SHADE_WALL) - 1)

            shade_char = SHADE_WALL[shade_idx]
            self._depth_buf[col] = perp_dist
            scr_x = col + off_x

            # Ceiling — textured gradient with per-level color
            for row in range(wall_top, -1, -1):
                dy_row = (horizon + z_offset) - (row + off_y)
                if dy_row > 0:
                    depth = 1.0 - (dy_row / max(vh, 1))
                    depth = clamp(depth, 0.0, 1.0)
                    ci = int((1.0 - depth) * len(SHADE_CEIL))
                    if ci >= len(SHADE_CEIL):
                        ci = len(SHADE_CEIL) - 1
                    if ci < 0: ci = 0
                    self.screen.set(row + off_y, scr_x, SHADE_CEIL[ci], ceil_fg)
                else:
                    self.screen.set(row + off_y, scr_x, ' ', ceil_fg)
                if row == 0:
                    break

            # Wall
            for row in range(wall_top, wall_bot + 1):
                self.screen.set(row + off_y, scr_x, shade_char, color_pair)

            # Floor — textured gradient
            for row in range(wall_bot + 1, vh):
                dy_row = (row + off_y) - (horizon + z_offset)
                if dy_row > 0:
                    depth = 1.0 - (dy_row / max(vh, 1))
                    depth = clamp(depth, 0.0, 1.0)
                    fi = int((1.0 - depth) * len(SHADE_FLOOR))
                    if fi >= len(SHADE_FLOOR):
                        fi = len(SHADE_FLOOR) - 1
                    if fi < 0: fi = 0
                    self.screen.set(row + off_y, scr_x, SHADE_FLOOR[fi], floor_fg)
                else:
                    self.screen.set(row + off_y, scr_x, ' ', floor_fg)

    # ═══════════════════════════════════════════════════════════════
    #  SPRITE RENDERING
    # ═══════════════════════════════════════════════════════════════

    def _render_enemy_sprites(self):
        h = self.view_h - 1
        w = self.view_w
        off_x = self.view_off_x
        off_y = self.view_off_y
        if h <= 0 or w <= 0:
            return
        half_h = h // 2
        p = self.player

        sprites = []
        for e in self.enemies:
            if not e.alive:
                continue
            dx = e.x - p.x
            dy = e.y - p.y
            dist = math.hypot(dx, dy)
            if dist < 0.3:
                continue
            sprites.append((dist, e, dx, dy, False))

        if self.boss and self.boss.alive:
            dx = self.boss.x - p.x
            dy = self.boss.y - p.y
            dist = math.hypot(dx, dy)
            if dist >= 0.3:
                sprites.append((dist, self.boss, dx, dy, True))

        sprites.sort(key=lambda s: -s[0])

        for dist, entity, edx, edy, is_boss in sprites:
            if dist < 0.3:
                continue

            angle_to = math.atan2(edy, edx)
            angle_diff = angle_to - p.angle
            while angle_diff > math.pi: angle_diff -= 2*math.pi
            while angle_diff < -math.pi: angle_diff += 2*math.pi

            fov_margin = 0.3 if is_boss else 0.2
            if abs(angle_diff) > FOV / 2 + fov_margin:
                continue

            screen_x = int((angle_diff / max(FOV, 0.01)) * w + w / 2)
            if screen_x < 0 or screen_x >= w:
                continue

            if is_boss:
                s_h = int(h / max(dist, 0.01) * 3.0)
                if s_h < 14: s_h = 14
                if s_h > h - 2: s_h = h - 2
                s_w = int(s_h * 0.7)
                if s_w < 10: s_w = 10

                boss_sprite = [
                    '    ▄▄ ██ ▄▄      ',
                    '  ▄██████████▄    ',
                    ' ███████████████  ',
                    ' ██ ████████ ██   ',
                    ' ██ ████████ ██   ',
                    '███████████████   ',
                    '███████████████   ',
                    '  ███████████     ',
                    ' ███████████████  ',
                    '████ ████ ██████  ',
                    '███   ██   █████  ',
                    '█ █   ██   █ ███  ',
                    '   █   ██   █   ██',
                    ]
                s_rows = len(boss_sprite)
                s_cols = len(boss_sprite[0])
                cp = CP_BOSS
                if entity.hurt_timer > 0:
                    cp = CP_BOSS_PHASE
                elif entity.phase >= 3:
                    cp = CP_BOSS_PHASE
            else:
                s_h = int(h / max(dist, 0.01) * 1.5)
                if s_h < 8: s_h = 8
                if s_h > h - 2: s_h = h - 2
                s_w = int(s_h * 0.55)
                if s_w < 5: s_w = 5

                et = entity.type
                if et == 0:
                    enemy_sprite = [
                    '  ▄▄▄▄▄     ',
                    ' ███████    ',
                    '█ █████ █   ',
                    ' ███████    ',
                    ' █ ███ █    ',
                    ' ███████    ',
                    '██ ███ ███  ',
                    '█         ██',
                    '█         ██',
                    ]
                elif et == 1:
                    enemy_sprite = [
                    ' ▄▄████▄    ',
                    '█████████   ',
                    '██ ███ ██   ',
                    '█████████   ',
                    ' ███████    ',
                    '█████████   ',
                    '███   ███   ',
                    '███   ███   ',
                    ' █       █  ',
                    ]
                elif et == 2:
                    enemy_sprite = [
                    '  █████  ',
                    ' ███████ ',
                    '███ █████',
                    '█████████',
                    '█████████',
                    ' ███████ ',
                    '███   ███',
                    '██     ██',
                    '█       █',
                    ]
                else:
                    enemy_sprite = [
                    '  ▄█████▄    ',
                    ' █████████   ',
                    '████████████ ',
                    '███ ███ ████ ',
                    '████████████ ',
                    ' ██████████  ',
                    '████████████ ',
                    '███     ████ ',
                    ' █         █ ',
                    ' █         █ ',
                    ]
                s_rows = len(enemy_sprite)
                s_cols = len(enemy_sprite[0])
                cp = CP_BOSS_PHASE if entity.hurt_timer > 0 else entity.color

            horizon = half_h + int(p.pitch) + self.shake_y
            z_offset = int((p.z + p.headbob - entity.z) * h / max(dist, 0.01))
            sprite_top = horizon - s_h // 2 + z_offset
            sprite_left = screen_x - s_w // 2

            for sy in range(s_h):
                for sx in range(s_w):
                    scr_y = sprite_top + sy
                    scr_x = sprite_left + sx
                    if scr_y < 0 or scr_y >= h or scr_x < 0 or scr_x >= w:
                        continue

                    scr_x_buf = scr_x + off_x
                    scr_y_buf = scr_y + off_y
                    if scr_y_buf >= self.h - 1 or scr_x_buf >= self.w:
                        continue

                    if scr_x < len(self._depth_buf) and dist >= self._depth_buf[scr_x]:
                        continue

                    ci_y = int(sy * s_rows / max(s_h, 1))
                    ci_x = int(sx * s_cols / max(s_w, 1))
                    if ci_y >= s_rows: ci_y = s_rows - 1
                    if ci_x >= s_cols: ci_x = s_cols - 1

                    if is_boss:
                        ch = boss_sprite[ci_y][ci_x]
                    else:
                        ch = enemy_sprite[ci_y][ci_x]

                    if ch == ' ':
                        continue
                    self.screen.set(scr_y_buf, scr_x_buf, ch, cp)

    def _render_projectiles(self):
        h = self.view_h - 1
        w = self.view_w
        off_x = self.view_off_x
        off_y = self.view_off_y
        if h <= 0 or w <= 0:
            return
        half_h = h // 2
        p = self.player

        for proj in self.projectiles[:]:
            if not proj.alive:
                continue
            dx = proj.x - p.x
            dy = proj.y - p.y
            dist = math.hypot(dx, dy)
            if dist < 0.3:
                continue

            angle_to = math.atan2(dy, dx)
            angle_diff = angle_to - p.angle
            while angle_diff > math.pi: angle_diff -= 2*math.pi
            while angle_diff < -math.pi: angle_diff += 2*math.pi

            if abs(angle_diff) > FOV / 2 + 0.1:
                continue

            screen_x = int((angle_diff / max(FOV, 0.01)) * w + w / 2)
            if screen_x < 0 or screen_x >= w:
                continue

            p_h = int(h / max(dist, 0.01) * 0.5)
            if p_h < 2: p_h = 2
            p_w = p_h

            horizon = half_h + int(p.pitch) + self.shake_y + off_y
            z_offset = int((p.z + p.headbob) * h / max(dist, 0.01))
            p_top = horizon - p_h // 2 + z_offset
            p_left = screen_x - p_w // 2

            for py in range(p_h):
                for px in range(p_w):
                    scr_y = p_top + py
                    scr_x = p_left + px
                    if scr_y < 0 or scr_y >= h or scr_x < 0 or scr_x >= w:
                        continue
                    scr_x_buf = scr_x + off_x
                    scr_y_buf = scr_y + off_y
                    if scr_y_buf >= self.h - 1 or scr_x_buf >= self.w:
                        continue
                    if scr_x < len(self._depth_buf) and dist >= self._depth_buf[scr_x]:
                        continue

                    cx, cy = px - p_w//2, py - p_h//2
                    if cx*cx + cy*cy <= (p_w//2)*(p_w//2):
                        if random.random() < 0.3:
                            self.screen.set(scr_y_buf, scr_x_buf, '*', CP_PROJECTILE)
                        else:
                            self.screen.set(scr_y_buf, scr_x_buf, '\u25c9', CP_PROJECTILE)

    def _render_door(self):
        if not self.door or not self.door['active']:
            return
        h = self.view_h - 1
        w = self.view_w
        off_x = self.view_off_x
        off_y = self.view_off_y
        if h <= 0 or w <= 0:
            return
        half_h = h // 2
        p = self.player

        dx = self.door['x'] - p.x
        dy = self.door['y'] - p.y
        dist = math.hypot(dx, dy)
        if dist < 0.3:
            return

        angle_to = math.atan2(dy, dx)
        angle_diff = angle_to - p.angle
        while angle_diff > math.pi: angle_diff -= 2*math.pi
        while angle_diff < -math.pi: angle_diff += 2*math.pi

        if abs(angle_diff) > FOV / 2 + 0.3:
            return

        screen_x = int((angle_diff / max(FOV, 0.01)) * w + w / 2)
        if screen_x < 0 or screen_x >= w:
            return

        s_h = int(h / max(dist, 0.01) * 2.5)
        if s_h < 8: s_h = 8
        if s_h > h - 2: s_h = h - 2
        s_w = int(s_h * 0.6)
        if s_w < 5: s_w = 5

        door_sprite = [
            "\u2588\u2588\u2550\u2550\u2550\u2550\u2588\u2588",
            "\u2588\u2591\u2591\u2591\u2591\u2591\u2591\u2588",
            "\u2591\u2591\u2591\u2591\u2591\u2591\u2591\u2591",
            "\u2591\u2591\u2591\u2591\u2591\u2591\u2591\u2591",
            "\u2591\u2591\u2591\u2591\u2591\u2591\u2591\u2591",
            "\u2591\u2591\u2591\u2591\u2591\u2591\u2591\u2591",
            "\u2591\u2591\u2591\u2591\u2591\u2591\u2591\u2591",
            "\u2588\u2591\u2591\u2591\u2591\u2591\u2591\u2588",
            "\u2588\u2588\u2550\u2550\u2550\u2550\u2588\u2588",
        ]
        s_rows = len(door_sprite)
        s_cols = len(door_sprite[0])

        glow = int(self.door['timer'] * 4) % 2 == 0
        cp = CP_DOOR_GLOW if glow else CP_DOOR

        horizon = half_h + int(p.pitch) + self.shake_y + off_y
        z_offset = int((p.z + p.headbob) * h / max(dist, 0.01))
        sprite_top = horizon - s_h // 2 + z_offset
        sprite_left = screen_x - s_w // 2

        for sy in range(s_h):
            for sx in range(s_w):
                scr_y = sprite_top + sy
                scr_x = sprite_left + sx
                if scr_y < 0 or scr_y >= h or scr_x < 0 or scr_x >= w:
                    continue
                scr_x_buf = scr_x + off_x
                scr_y_buf = scr_y + off_y
                if scr_y_buf >= self.h - 1 or scr_x_buf >= self.w:
                    continue
                if scr_x < len(self._depth_buf) and dist >= self._depth_buf[scr_x]:
                    continue
                ci_y = int(sy * s_rows / max(s_h, 1))
                ci_x = int(sx * s_cols / max(s_w, 1))
                if ci_y >= s_rows: ci_y = s_rows - 1
                if ci_x >= s_cols: ci_x = s_cols - 1
                ch = door_sprite[ci_y][ci_x]
                if ch == ' ':
                    continue
                self.screen.set(scr_y_buf, scr_x_buf, ch, cp)

    def _render_crosshair(self):
        h = self.view_h - 1
        w = self.view_w
        off_x = self.view_off_x
        off_y = self.view_off_y
        cx = w // 2 + self.shake_x
        cy = h // 2 + self.shake_y

        if 0 <= cy < h:
            if cx - 2 >= 0:
                self.screen.set(cy + off_y, cx - 2 + off_x, '\u00b7', CP_CROSSHAIR)
            if cx + 2 < w:
                self.screen.set(cy + off_y, cx + 2 + off_x, '\u00b7', CP_CROSSHAIR)
        if 0 <= cx < w:
            if cy - 2 >= 0:
                self.screen.set(cy - 2 + off_y, cx + off_x, '\u00b7', CP_CROSSHAIR)
            if cy + 2 < h:
                self.screen.set(cy + 2 + off_y, cx + off_x, '\u00b7', CP_CROSSHAIR)
        if 0 <= cy < h and 0 <= cx < w:
            self.screen.set(cy + off_y, cx + off_x, '\u25c7', CP_CROSSHAIR)

    def _render_weapon(self):
        """Side-angle view of a pump-action shotgun — readable profile."""
        vh = self.view_h - 1
        vw = self.view_w
        off_x = self.view_off_x
        off_y = self.view_off_y
        p = self.player
        recoil_off = int(p.recoil * 12) if p.recoil > 0 else 0

        def make_art(barrel_ext=0, flash=False):
            e = barrel_ext
            bo = '\u2588' * e if e > 0 else ''
            if flash:
                return [
                    f"   \u2591\u2593\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                    f"   \u2593\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                    f"\u2584\u2584\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                    f"\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                    f" \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                    "  \\\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\\ ",
                    "  /  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588  /  ",
                    "  |   \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588  |   ",
                    "  |   \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588  |   ",
                    "  |   \u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593  |   ",
                    "  |  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588  |   ",
                    "  |  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588  |   ",
                    "  |  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                    "  |  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                    "  |  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                ]
            return [
                f"     \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"     \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2550\u2550\u2566\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593\u2593{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588{bo}",
                f"  \u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                f"  \u2551 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                f"  \u2551 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588     ",
                f" \u2551\u2551 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588       ",
                f" \u2551\u2551 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588         ",
                f" \u2551\u2551  \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588           ",
                f" \u2551\u2551   \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588             ",
                f"\u2551\u2551\u2551    \u2588\u2588\u2588\u2588\u2588               ",
                f"\u2551\u2551\u2551     \u2588\u2588\u2588                 ",
                f"\u2551\u2551\u2551      \u2588\u2588                  ",
            ]

        if p.muzzle_flash > 0:
            gun_art = make_art(barrel_ext=4, flash=True)
        elif p.is_reloading:
            frame = int((RELOAD_TIME - p.reload_timer) / RELOAD_TIME * 8) % 8
            if frame < 3:
                gun_art = make_art()
            elif frame < 6:
                gen = make_art()
                gun_art = [line.replace('\u2588', '\u2591') if i > 6 else line for i, line in enumerate(gen)]
            else:
                gun_art = make_art()
        else:
            gun_art = make_art()

        cp = CP_MUZZLE if (p.muzzle_flash > 0) else CP_WEAPON
        start_y = off_y + vh - len(gun_art) - 1 + recoil_off
        start_x = off_x + vw // 2 - 9

        for i, line in enumerate(gun_art):
            y = start_y + i
            if y >= self.h - 1 or y < 0:
                continue
            for j, ch in enumerate(line):
                x = start_x + j
                if 0 <= x < self.w and ch != ' ':
                    self.screen.set(y, x, ch, cp)

        if p.muzzle_flash > 0:
            flash_cx = off_x + vw // 2 + 10
            flash_cy = start_y + 2
            for dy in range(-3, 4):
                for dx in range(-2, 6):
                    fy = flash_cy + dy
                    fx = flash_cx + dx
                    if 0 <= fy < self.h - 1 and 0 <= fx < self.w:
                        d = math.hypot(dx, dy)
                        if d < 3.5 and random.random() < 0.6 - d * 0.08:
                            ch = '\u2591' if d > 2.0 else '\u2593' if d > 1.0 else '\u2588'
                            self.screen.set(fy, fx, ch, CP_MUZZLE)

    # ═══════════════════════════════════════════════════════════════
    #  MINIMAP
    # ═══════════════════════════════════════════════════════════════

    def _render_minimap(self):
        mm_w = 14
        mm_h = 14
        mm_x = self.w - mm_w - 2
        mm_y = 1
        if mm_x < 0:
            return

        p = self.player
        lvl = LEVELS[self.current_level]
        wall_defs = lvl['walls']
        border_cp = CP_LV1_WALL2 + self.current_level

        for my in range(mm_h):
            for mx in range(mm_w):
                sy = mm_y + my
                sx = mm_x + mx
                if sy >= self.h - 1 or sx >= self.w:
                    continue
                map_gy = int(p.y - mm_h//2 + my)
                map_gx = int(p.x - mm_w//2 + mx)
                if map_gy < 0 or map_gy >= MAP_H or map_gx < 0 or map_gx >= MAP_W:
                    self.screen.set(sy, sx, ' ', CP_MINIMAP_BG)
                elif self.level_map[map_gy][map_gx] > 0:
                    wt = self.level_map[map_gy][map_gx]
                    ch, cp, _ = wall_defs.get(wt, ('#', 1, 1.0))
                    self.screen.set(sy, sx, ch, cp)
                else:
                    self.screen.set(sy, sx, '.', CP_MINIMAP_BG)

        # Pickups
        for pk in self.pickups:
            if not pk.active:
                continue
            dx = int(pk.x - p.x + mm_w//2)
            dy = int(pk.y - p.y + mm_h//2)
            if 0 <= dx < mm_w and 0 <= dy < mm_h:
                sx, sy = mm_x + dx, mm_y + dy
                if sy < self.h - 1:
                    cp = CP_MINIMAP_HP if pk.type == 'health' else CP_MINIMAP_AM
                    ch = '+' if pk.type == 'health' else '='
                    self.screen.set(sy, sx, ch, cp)

        # Enemies
        for e in self.enemies:
            if not e.alive:
                continue
            dx = int(e.x - p.x + mm_w//2)
            dy = int(e.y - p.y + mm_h//2)
            if 0 <= dx < mm_w and 0 <= dy < mm_h:
                sx, sy = mm_x + dx, mm_y + dy
                if sy < self.h - 1:
                    self.screen.set(sy, sx, 'E', CP_MINIMAP_EN)

        # Boss
        if self.boss and self.boss.alive:
            dx = int(self.boss.x - p.x + mm_w//2)
            dy = int(self.boss.y - p.y + mm_h//2)
            if 0 <= dx < mm_w and 0 <= dy < mm_h:
                sx, sy = mm_x + dx, mm_y + dy
                if sy < self.h - 1:
                    self.screen.set(sy, sx, '\u25b6', CP_BOSS)

        # Door
        if self.door and self.door['active']:
            ddx = int(self.door['x'] - p.x + mm_w//2)
            ddy = int(self.door['y'] - p.y + mm_h//2)
            if 0 <= ddx < mm_w and 0 <= ddy < mm_h:
                dsx, dsy = mm_x + ddx, mm_y + ddy
                if dsy < self.h - 1:
                    self.screen.set(dsy, dsx, '\u2566', CP_DOOR_GLOW)

        # Player
        dx, dy = int(mm_w//2), int(mm_h//2)
        sx, sy = mm_x + dx, mm_y + dy
        if sy < self.h - 4:
            self.screen.set(sy, sx, '@', CP_MINIMAP_PL)

        # Border
        for bx in range(mm_w + 1):
            for by in range(mm_h + 1):
                bx_abs = mm_x + bx
                by_abs = mm_y + by
                if by_abs < self.h - 1:
                    if bx == 0 or bx == mm_w:
                        ch = '+' if by == 0 or by == mm_h else '\u2502'
                        self.screen.set(by_abs, bx_abs, ch, border_cp)
                    elif by == 0 or by == mm_h:
                        self.screen.set(by_abs, bx_abs, '\u2500', border_cp)

    # ═══════════════════════════════════════════════════════════════
    #  HUD
    # ═══════════════════════════════════════════════════════════════

    def _render_hud(self):
        h = self.h
        w = self.w
        p = self.player

        for col in range(w):
            self.screen.set(h - 1, col, ' ')

        # Health
        hp_pct = p.health / max(p.max_health, 1)
        bar_w = 8
        filled = int(bar_w * hp_pct)
        filled = clamp(filled, 0, bar_w)
        hp_color = CP_HP_GREEN
        if hp_pct <= 0.3: hp_color = CP_HP_RED
        elif hp_pct <= 0.6: hp_color = CP_HP_YELLOW

        hp_bar = "\u2588" * filled + "\u2591" * (bar_w - filled)
        hp_str = f"HP:{p.health:3d} [{hp_bar}]"
        col = 1
        for ch in hp_str:
            self.screen.set(h - 1, col, ch, hp_color)
            col += 1

        # Magazine
        col = 22
        for ch in "MAG:":
            self.screen.set(h - 1, col, ch, CP_HUD)
            col += 1

        mag_bar = ""
        for i in range(MAX_MAG_SIZE):
            mag_bar += "|" if i < p.magazine else "\u00b7"

        if p.is_reloading:
            mag_cp = CP_MAG_EMPTY
            if int(time.time() * 6) % 2:
                rel_str = f" [{mag_bar}] RELOAD"
            else:
                rel_str = f" [{mag_bar}] reload"
        elif p.magazine == 0:
            mag_cp = CP_MAG_EMPTY
            rel_str = f" [{mag_bar}] EMPTY"
        else:
            mag_cp = CP_AMMO
            rel_str = f" [{mag_bar}]"

        for ch in rel_str:
            self.screen.set(h - 1, col, ch, mag_cp)
            col += 1

        # Score
        score_str = f"SCR:{p.score}"
        col = 48
        for ch in score_str:
            self.screen.set(h - 1, col, ch, CP_SCORE)
            col += 1

        # Level
        lvl_name = LEVELS[self.current_level]['name'][:10]
        lvl_str = f"LVL:{self.current_level + 1} {lvl_name}"
        col = 58
        for ch in lvl_str:
            self.screen.set(h - 1, col, ch, CP_LEVEL_SEL)
            col += 1

        # Enemy count
        alive = sum(1 for e in self.enemies if e.alive)
        boss_alive = self.boss and self.boss.alive
        e_str = f"ENM:{alive}{'+BOSS' if boss_alive else ''}"
        col = 72 if w >= 80 else 60
        for ch in e_str:
            if col < w:
                self.screen.set(h - 1, col, ch, CP_HUD)
                col += 1

        # FPS
        fps_str = f"FPS:{self.fps}"
        col = w - 8
        for ch in fps_str:
            if 0 <= col < w:
                self.screen.set(h - 1, col, ch, CP_FPS)
                col += 1

    def _render_boss_hp(self):
        if not self.boss or not self.boss.alive:
            return

        w = self.w
        boss = self.boss
        bar_width = min(40, w - 4)
        hp_pct = boss.health / max(boss.max_health, 1)
        filled = int(bar_width * hp_pct)
        filled = clamp(filled, 0, bar_width)

        phase_names = {1: "PHASE 1", 2: "PHASE 2", 3: "RAGE!!!"}
        phase_str = phase_names.get(boss.phase, "")

        y = 0
        x = max(0, (w - bar_width - 4) // 2)

        name_str = f" {boss.name} "
        col = x
        for ch in name_str:
            self.screen.set(y, col, ch, CP_BOSS_NAME)
            col += 1

        bar = "[" + "\u2588" * filled + "\u2591" * (bar_width - filled) + "]"
        for ch in bar:
            self.screen.set(y, col, ch, CP_BOSS_HP)
            col += 1

        if phase_str:
            col += 1
            for ch in phase_str:
                self.screen.set(y, col, ch, CP_BOSS_PHASE)
                col += 1

        pct_str = f" {int(hp_pct * 100)}%"
        for ch in pct_str:
            self.screen.set(y, col, ch, CP_HUD)
            col += 1

    # ═══════════════════════════════════════════════════════════════
    #  OVERLAYS
    # ═══════════════════════════════════════════════════════════════

    def _render_overlay(self, text, color_pair):
        h = self.h
        w = self.w
        bw = len(text) + 8
        bx = max(0, (w - bw) // 2)
        by = max(0, (h - 6) // 2)
        bh = 5

        for row in range(by, by + bh):
            for col in range(bx, bx + bw):
                if 0 <= row < h - 1 and 0 <= col < w:
                    if row == by:
                        if col == bx:
                            self.screen.set(row, col, '\u2554', color_pair)
                        elif col == bx + bw - 1:
                            self.screen.set(row, col, '\u2557', color_pair)
                        else:
                            self.screen.set(row, col, '\u2550', color_pair)
                    elif row == by + bh - 1:
                        if col == bx:
                            self.screen.set(row, col, '\u255a', color_pair)
                        elif col == bx + bw - 1:
                            self.screen.set(row, col, '\u255d', color_pair)
                        else:
                            self.screen.set(row, col, '\u2550', color_pair)
                    elif col == bx or col == bx + bw - 1:
                        self.screen.set(row, col, '\u2551', color_pair)
                    elif row == by + 1:
                        tcol = col - bx - 4
                        if 0 <= tcol < len(text):
                            self.screen.set(row, col, text[tcol], color_pair)

        hint = "Press ENTER or SPACE to continue"
        x = bx + 2
        for i, ch in enumerate(hint):
            self.screen.set(by + 3, x + i, ch, CP_KEYHINT)

    def _render_game_complete(self):
        h = self.h
        w = self.w
        p = self.player

        lines = [
            "\u2554\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557",
            "\u2551                                              \u2551",
            "\u2551          YOU HAVE WON THE GAME!             \u2551",
            "\u2551                                              \u2551",
            "\u2551          All 5 levels complete!              \u2551",
            "\u2551                                              \u2551",
            f"\u2551          FINAL SCORE: {p.score:<6d}              \u2551",
            "\u2551                                              \u2551",
            "\u2551    \"The realm is saved...\"                   \u2551",
            "\u2551                                              \u2551",
            "\u255a\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u255d",
        ]

        sy = max(0, (h - len(lines)) // 2)
        for i, line in enumerate(lines):
            x = max(0, (w - len(line)) // 2)
            if "WON THE GAME" in line:
                cp = CP_WIN
            elif "FINAL SCORE" in line:
                cp = CP_SCORE
            elif "complete" in line:
                cp = CP_LEVEL_SEL
            else:
                cp = CP_TITLE_DECOR
            for j, ch in enumerate(line):
                if 0 <= sy + i < h - 1 and 0 <= x + j < w:
                    self.screen.set(sy + i, x + j, ch, cp)

        hint = "Press ENTER or ESC to return to menu"
        x = max(0, (w - len(hint)) // 2)
        for i, ch in enumerate(hint):
            self.screen.set(sy + len(lines) + 2, x + i, ch, CP_KEYHINT)

    # ═══════════════════════════════════════════════════════════════
    #  MENU
    # ═══════════════════════════════════════════════════════════════

    def _render_menu(self):
        self.screen.clear()
        h = self.h
        w = self.w

        title_art = [
            "\u2554\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557",
            "\u2551                                              \u2551",
            "\u2551       █████╗ ███████╗ ██████╗██╗██╗        \u2551",
            "\u2551      ██╔══██╗██╔════╝██╔════╝██║██║        \u2551",
            "\u2551      ███████║███████╗██║     ██║██║        \u2551",
            "\u2551      ██╔══██║╚════██║██║     ██║██║        \u2551",
            "\u2551      ██║  ██║███████║╚██████╗██║███████╗   \u2551",
            "\u2551      ╚═╝  ╚═╝╚══════╝ ╚═════╝╚═╝╚══════╝   \u2551",
            "\u2551                                              \u2551",
            "\u2551      TERMINAL 3D RAYCASTING FPS              \u2551",
            "\u2551      8-Bit Sound \u00b7 Door System \u00b7 Boss Battle      \u2551",
            "\u2551                                              \u2551",
            "\u255a\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u255d",
        ]

        ty = max(0, h // 2 - 10)
        for i, line in enumerate(title_art):
            x = max(0, (w - len(line)) // 2)
            for j, ch in enumerate(line):
                if ch in ('\u2554', '\u2557', '\u255a', '\u255d', '\u2550', '\u2551'):
                    self.screen.set(ty + i, x + j, ch, CP_TITLE_DECOR)
                elif ch == '\u2588':
                    self.screen.set(ty + i, x + j, ch, CP_MENU_TITLE)
                elif ch != ' ':
                    self.screen.set(ty + i, x + j, ch, CP_MENU_NORM)

        # Menu items
        my = ty + len(title_art) + 2
        for i, item in enumerate(self.menu_items):
            x = max(0, (w - len(item)) // 2)
            if i == self.menu_idx:
                display = f"> {item} <"
                cp = CP_MENU_SEL
            else:
                display = f"  {item}  "
                cp = CP_MENU_NORM
            for j, ch in enumerate(display):
                self.screen.set(my + i, x - 1 + j, ch, cp)

        # Version
        ver = "Ascii Arena \u2014 Terminal FPS"
        x = max(0, (w - len(ver)) // 2)
        for i, ch in enumerate(ver):
            self.screen.set(my + len(self.menu_items) + 2, x + i, ch, CP_KEYHINT)

        controls = "W/S or \u2191/\u2193 navigate  |  Enter select  |  Q quit"
        x = max(0, (w - len(controls)) // 2)
        for i, ch in enumerate(controls):
            self.screen.set(h - 1, x + i, ch, CP_KEYHINT)

    def _render_level_select(self):
        self.screen.clear()
        h = self.h
        w = self.w

        header = "\u2554\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550 SELECT LEVEL \u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557"
        x = max(0, (w - len(header)) // 2)
        for i, ch in enumerate(header):
            self.screen.set(h // 2 - 6, x + i, ch, CP_TITLE_DECOR)

        for li, lvl in enumerate(LEVELS):
            comp = "\u2713" if self.completed_levels[li] else " "
            boss_tag = " [BOSS]" if lvl.get('is_boss_level') else ""
            name = f"{comp}  Level {li + 1}: {lvl['name']}{boss_tag}"
            sub = f"     {lvl['subtitle']}"

            y = h // 2 - 4 + li * 2
            x_name = max(0, (w - len(name)) // 2)

            if li == self.level_select_idx:
                display = f"> {name} <"
                for j, ch in enumerate(display):
                    self.screen.set(y, x_name - 1 + j, ch, CP_MENU_SEL)
                for j, ch in enumerate(sub):
                    self.screen.set(y + 1, x_name + 3 + j, ch, CP_KEYHINT)
            else:
                cp = CP_SCORE if self.completed_levels[li] else CP_MENU_NORM
                display = f"  {name}  "
                for j, ch in enumerate(display):
                    self.screen.set(y, x_name + j, ch, cp)
                for j, ch in enumerate(sub):
                    self.screen.set(y + 1, x_name + 3 + j, ch, CP_KEYHINT)

        controls = "\u2191/\u2193 navigate  |  Enter select  |  ESC back"
        x = max(0, (w - len(controls)) // 2)
        for i, ch in enumerate(controls):
            self.screen.set(h - 1, x + i, ch, CP_KEYHINT)

    def _render_howto(self):
        self.screen.clear()
        h = self.h
        w = self.w

        lines = [
            "\u2554\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550 HOW TO PLAY \u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557",
            "\u2551                                               \u2551",
            "\u2551  --- MOVEMENT ---                             \u2551",
            "\u2551  W A S D         Move forward/strafe/back     \u2551",
            "\u2551  \u2191 \u2192 \u2190 \u2193        Look around (camera)          \u2551",
            "\u2551                                               \u2551",
            "\u2551  --- COMBAT ---                               \u2551",
            "\u2551  SPACE           Shoot                        \u2551",
            "\u2551  R               Reload (10-round magazines)   \u2551",
            "\u2551                 (Infinite ammo, 10 per mag)   \u2551",
            "\u2551                                               \u2551",
            "\u2551  --- INTERFACE ---                            \u2551",
            "\u2551  M               Toggle minimap               \u2551",
            "\u2551  Q / ESC         Back to level select / quit  \u2551",
            "\u2551                                               \u2551",
            "\u2551  --- OBJECTIVES ---                           \u2551",
            "\u2551  Kill all enemies in each level to advance.   \u2551",
            "\u2551  Collect health pickups to survive.           \u2551",
            "\u2551  Level 5 features a BOSS \u2014 defeat Chthon!     \u2551",
            "\u2551                                               \u2551",
            "\u255a\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u255d",
        ]

        sy = max(0, (h - len(lines)) // 2)
        for i, line in enumerate(lines):
            x = max(0, (w - len(line)) // 2)
            for j, ch in enumerate(line):
                if ch in ('\u2554', '\u2557', '\u255a', '\u255d', '\u2550', '\u2551'):
                    self.screen.set(sy + i, x + j, ch, CP_TITLE_DECOR)
                elif ch == 'B' and 'BOSS' in line:
                    self.screen.set(sy + i, x + j, ch, CP_BOSS)
                else:
                    self.screen.set(sy + i, x + j, ch, CP_MENU_NORM)

        footer = "Press ESC to return"
        x = max(0, (w - len(footer)) // 2)
        for i, ch in enumerate(footer):
            self.screen.set(sy + len(lines) + 2, x + i, ch, CP_KEYHINT)

    # ═══════════════════════════════════════════════════════════════
    #  MAIN LOOP
    # ═══════════════════════════════════════════════════════════════

    def run(self):
        target_dt = 1.0 / 30.0
        prev = time.time()

        while True:
            now = time.time()
            self.dt = now - prev
            if self.dt > 0.1:
                self.dt = 0.1
            prev = now

            self.fps_cnt += 1
            self.fps_acc += self.dt
            if self.fps_acc >= 1.0:
                self.fps = self.fps_cnt
                self.fps_cnt = 0
                self.fps_acc -= 1.0

            self.handle_input()
            self.update()

            if self.state in ("playing", "gameover", "win", "all_complete", "menu", "level_select", "howto"):
                self.render()

            elapsed = time.time() - now
            sleep = target_dt - elapsed
            if sleep > 0:
                time.sleep(sleep)

            self.frame_count += 1


def main(stdscr):
    signal.signal(signal.SIGWINCH, lambda s, a: None)
    game = Game(stdscr)
    try:
        game.run()
    except KeyboardInterrupt:
        pass
    finally:
        game.sound.cleanup()
        game.music.cleanup()


if __name__ == "__main__":
    locale.setlocale(locale.LC_ALL, '')
    curses.wrapper(main)
