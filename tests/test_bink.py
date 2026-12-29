"""Bink sound track: our encoder against our decoder (checked against ffmpeg on the real movies)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ra2voice import bink                                     # noqa: E402


def test_block_round_trip():
    rng = np.random.default_rng(1)
    for rate, ch in ((22050, 1), (44100, 2)):
        f = bink.Format(rate, ch)
        t = np.arange(f.step * 3 + f.overlap)
        x = 8000 * np.sin(t * 0.02) + rng.normal(0, 300, len(t))
        coded = b''.join(bink.encode_block(x[k * f.step:k * f.step + f.n], f) for k in range(3))
        y = bink.synth(bink.decode_blocks(b'\0\0\0\0' + coded, f), f)
        assert len(y) == 3 * f.step
        err = y - x[:len(y)]
        assert 10 * np.log10((x[:len(y)] ** 2).mean() / (err ** 2).mean()) > 20
