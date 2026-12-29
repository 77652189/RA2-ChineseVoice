def _pi_words(n):
    bits = 32*n + 64; one = 1 << bits
    def atan(x):
        t = s = one//x; k = 1; x2 = x*x; sg = -1
        while t:
            t //= x2; k += 2; s += sg*(t//k); sg = -sg
        return s
    fr = (4*(4*atan(5) - atan(239))) - 3*one
    return [(fr >> (bits - 32*(i+1))) & 0xffffffff for i in range(n)]
_W = _pi_words(18 + 1024)
class Blowfish:
    def __init__(s, key):
        s.P = _W[:18]; s.S = [_W[18+256*i:18+256*(i+1)] for i in range(4)]
        for i in range(18):
            s.P[i] ^= int.from_bytes(bytes(key[(4*i+j) % len(key)] for j in range(4)), 'big')
        l = r = 0
        for i in range(0, 18, 2): l, r = s._c(l, r, s.P); s.P[i], s.P[i+1] = l, r
        for b in s.S:
            for i in range(0, 256, 2): l, r = s._c(l, r, s.P); b[i], b[i+1] = l, r
    def _c(s, l, r, P):
        S = s.S
        for i in range(16):
            l ^= P[i]
            r ^= (((S[0][l >> 24] + S[1][l >> 16 & 255]) ^ S[2][l >> 8 & 255]) + S[3][l & 255]) & 0xffffffff
            l, r = r, l
        l, r = r, l
        return l ^ P[17], r ^ P[16]
    def encrypt(s, d): return s._run(d, s.P)
    def decrypt(s, d): return s._run(d, s.P[::-1])
    def _run(s, d, P):
        o = b''
        for i in range(0, len(d), 8):
            l, r = s._c(int.from_bytes(d[i:i+4], 'big'), int.from_bytes(d[i+4:i+8], 'big'), P)
            o += l.to_bytes(4, 'big') + r.to_bytes(4, 'big')
        return o
# published test vector: zero key, zero block
assert Blowfish(bytes(8)).encrypt(bytes(8)).hex() == '4ef997456198dd78'
