"""Clips in which two people speak: cut the original into one part per speaker, and join the dubbed parts again.

  python -X utf8 tools/join_parts.py split     original/yr/<name>a.wav, <name>b.wav
  python -X utf8 tools/join_parts.py join      voices/<name>a.wav + <name>b.wav -> voices/<name>.wav
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
from dub import orig                                          # noqa: E402
from ra2voice import audio_io                                 # noqa: E402

SR = 22050
CUT = {'maaei01': 2.48, 'maaei02': 3.10, 'maaei03': 2.75, 'maaei04': 2.05}      # seconds; Einstein, then Eva
GAP = 0.15


def main(mode):
    for n, t in CUT.items():
        if mode == 'split':
            x = audio_io.load_mono(orig(n), SR)
            for k, y in (('a', x[:int(t * SR)]), ('b', x[int(t * SR):])):
                audio_io.save_wav(os.path.join(ROOT, 'original', 'yr', n + k + '.wav'), audio_io.to_int16(y), SR)
        else:
            a, b = (audio_io.load_mono(os.path.join(ROOT, 'voices', n + k + '.wav'), SR) for k in 'ab')
            audio_io.save_wav(os.path.join(ROOT, 'voices', n + '.wav'), audio_io.to_int16(np.r_[a, np.zeros(int(GAP * SR)), b]), SR)


if __name__ == '__main__':
    main(sys.argv[1])
