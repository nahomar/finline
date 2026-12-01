"""Places each narration clip at its start time (audio_timeline.json) and writes narration.wav (44.1 kHz mono)."""
import json, wave, sys
import numpy as np
from pathlib import Path
HERE = Path(__file__).parent; SR = 44100
tl = json.load(open(HERE / "audio_timeline.json")); total = float(sys.argv[1])
out = np.zeros(int((total + 1) * SR), np.float32)
for start, name in tl:
    w = wave.open(str(HERE / "audio" / f"{name}.wav")); a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() > 1: a = a.reshape(-1, w.getnchannels()).mean(1)
    i = int(start * SR); out[i:i + len(a)] += a
pk = float(np.abs(out).max()); out *= 0.89 / pk if pk > 0.89 else 1
w = wave.open(str(HERE / "narration.wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes()); w.close(); print("narration.wav", round(len(out) / SR, 1), "s")
