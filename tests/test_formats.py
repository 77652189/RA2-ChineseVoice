import io
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ra2voice import bank, mix                      # noqa: E402
from ra2voice.blowfish import Blowfish              # noqa: E402


def test_blowfish_vector():
    assert Blowfish(bytes(8)).encrypt(bytes(8)).hex() == '4ef997456198dd78'
    assert Blowfish(b'key').decrypt(Blowfish(b'key').encrypt(b'12345678')) == b'12345678'


def test_mix_id_and_round_trip():
    assert mix.file_id('local mix database.dat') == 0x366e051f
    m = mix.Mix(io.BytesIO(mix.build({'a.wav': b'1', 'ceva001.wav': b'22', 'audio.idx': b'333', 'nested.mix': mix.build({'x.ini': b'z'})})))
    assert m.read('A.WAV') == b'1' and m.read('audio.idx') == b'333' and m.sub('nested.mix').read('x.ini') == b'z'
    signed = [i - (1 << 32) if i >> 31 else i for i in m.entries]
    assert signed == sorted(signed)


def test_ima_round_trip():
    t = np.arange(22050) / 22050
    x = (12000 * np.sin(2 * np.pi * 300 * t)).astype(np.int16)
    b = bank.ima_encode(x)
    y = bank.ima_decode(b, 512)[:len(x)].astype(float)
    assert len(b) % 512 == 0 and 10 * np.log10((x.astype(float) ** 2).mean() / ((x - y) ** 2).mean()) > 25
