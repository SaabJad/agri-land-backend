"""
Process-wide lock serializing the heavy ML inference calls (YOLO detection + the
symptom/insect classifiers, and Whisper transcription).

Each of these alone fits comfortably; the container has repeatedly crashed (Railway-level 502,
not a catchable Python exception) specifically when two of them ran at the same moment and their
combined memory footprint spiked past the container's limit. Forcing them to run one at a time —
rather than needing more memory — removes that overlap entirely. A short queue delay under real
concurrent load is a much better failure mode than a crash.
"""

import threading

ml_inference_lock = threading.Lock()
