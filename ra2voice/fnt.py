"""Westwood unicode bitmap font (game.fnt): 'fonT' header, 65536-entry index table, then fixed-size glyph records."""
import struct


class Font:
    def __init__(self, data):
        self.magic, self.ideo, self.stride, self.lines, self.height, self.count, self.size = struct.unpack_from('<4s6I', data)
        assert self.magic == b'fonT', self.magic
        self.index = list(struct.unpack_from('<65536H', data, 28))
        p = 28 + 131072
        self.glyphs = [data[p + i * self.size:p + (i + 1) * self.size] for i in range(self.count)]
        self.rest = data[p + self.count * self.size:]

    def has(self, ch):
        return bool(self.index[ord(ch)])

    def show(self, ch):
        g = self.glyphs[self.index[ord(ch)] - 1]
        w = g[0]
        rows = [g[1 + r * self.stride:1 + (r + 1) * self.stride] for r in range(self.lines)]
        return w, [''.join('#' if row[x // 8] >> (7 - x % 8) & 1 else '.' for x in range(w)) for row in rows]
