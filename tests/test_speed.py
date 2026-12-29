import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ra2voice import speed                          # noqa: E402

GAME = r'C:\Program Files (x86)\Steam\steamapps\common\Command & Conquer Red Alert II'


@pytest.mark.parametrize('exe', ['gamemd.exe', 'game.exe'])
def test_patch_and_restore(exe):
    p = os.path.join(GAME, exe)
    if not os.path.exists(p):
        pytest.skip('game not installed')
    d = open(p, 'rb').read()
    on = speed.patch(d, True)
    assert on != d and len(on) == len(d) and sum(a != b for a, b in zip(on, d)) < 600
    assert speed.patch(on, True) == on and speed.patch(on, False) == d


def test_other_exe_is_refused():
    with pytest.raises(Exception):
        speed.patch(open(sys.executable, 'rb').read(), True)
