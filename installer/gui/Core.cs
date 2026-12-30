// 红警2 / 尤里的复仇 中文配音：安装逻辑。语音包、过场动画都用玩家自己的游戏文件现场拼出来，安装包里不带原版素材。
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using Microsoft.Win32;

namespace CNVoice
{
    static class Bin
    {
        public static byte[] Read(Stream f, long at, int n)
        {
            f.Position = at;
            var b = new byte[n];
            int got = 0, k;
            while (got < n && (k = f.Read(b, got, n - got)) > 0) got += k;
            if (got < n) throw new EndOfStreamException("文件不完整");
            return b;
        }
        public static uint U32(byte[] b, int at) { return BitConverter.ToUInt32(b, at); }
    }

    // ---------------------------------------------------------------- MIX
    class Blowfish
    {
        static readonly uint[] W = PiWords(18 + 1024);
        readonly uint[] P = new uint[18];
        readonly uint[][] S = new uint[4][];

        static uint[] PiWords(int n)
        {
            int bits = 32 * n + 64;
            var one = BigInteger.One << bits;
            Func<int, BigInteger> atan = x =>
            {
                BigInteger t = one / x, s = t; int k = 1, sg = -1;
                while (!t.IsZero) { t /= x * x; k += 2; s += sg * (t / k); sg = -sg; }
                return s;
            };
            var fr = 4 * (4 * atan(5) - atan(239)) - 3 * one;
            var o = new uint[n];
            for (int i = 0; i < n; i++) o[i] = (uint)((fr >> (bits - 32 * (i + 1))) & 0xffffffff);
            return o;
        }

        public Blowfish(byte[] key)
        {
            for (int i = 0; i < 4; i++) { S[i] = new uint[256]; Array.Copy(W, 18 + 256 * i, S[i], 0, 256); }
            for (int i = 0; i < 18; i++)
            {
                uint k = 0;
                for (int j = 0; j < 4; j++) k = k << 8 | key[(4 * i + j) % key.Length];
                P[i] = W[i] ^ k;
            }
            uint l = 0, r = 0;
            for (int i = 0; i < 18; i += 2) { Run(ref l, ref r, false); P[i] = l; P[i + 1] = r; }
            foreach (var b in S)
                for (int i = 0; i < 256; i += 2) { Run(ref l, ref r, false); b[i] = l; b[i + 1] = r; }
        }

        void Run(ref uint l, ref uint r, bool dec)
        {
            uint t;
            for (int i = 0; i < 16; i++)
            {
                l ^= P[dec ? 17 - i : i];
                r ^= ((S[0][l >> 24] + S[1][l >> 16 & 255]) ^ S[2][l >> 8 & 255]) + S[3][l & 255];
                t = l; l = r; r = t;
            }
            t = l; l = r; r = t;
            r ^= P[dec ? 1 : 16];
            l ^= P[dec ? 0 : 17];
        }

        static uint Be(byte[] d, int i) { return (uint)(d[i] << 24 | d[i + 1] << 16 | d[i + 2] << 8 | d[i + 3]); }
        static void Put(byte[] d, int i, uint v) { d[i] = (byte)(v >> 24); d[i + 1] = (byte)(v >> 16); d[i + 2] = (byte)(v >> 8); d[i + 3] = (byte)v; }

        public byte[] Decrypt(byte[] d)
        {
            var o = new byte[d.Length];
            for (int i = 0; i < d.Length; i += 8)
            {
                uint l = Be(d, i), r = Be(d, i + 4);
                Run(ref l, ref r, true);
                Put(o, i, l); Put(o, i + 4, r);
            }
            return o;
        }
    }

    class Mix
    {
        public readonly Stream F;
        public readonly Dictionary<uint, KeyValuePair<long, int>> Entries = new Dictionary<uint, KeyValuePair<long, int>>();

        static readonly uint[] Crc = MakeCrc();
        static uint[] MakeCrc()
        {
            var t = new uint[256];
            for (uint i = 0; i < 256; i++) { uint c = i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ c >> 1 : c >> 1; t[i] = c; }
            return t;
        }
        public static uint Id(string name)
        {
            var n = Encoding.GetEncoding(28591).GetBytes(name.ToUpperInvariant()).ToList();
            int tail = n.Count & 3;
            if (tail != 0) { byte first = n[n.Count - tail]; n.Add((byte)tail); for (int i = 0; i < 3 - tail; i++) n.Add(first); }
            uint c = 0xffffffff;
            foreach (var b in n) c = Crc[(c ^ b) & 255] ^ c >> 8;
            return ~c;
        }

        static byte[] Key(byte[] src)
        {
            var kb = Convert.FromBase64String("AihRvNoIbTn85FZRYNZRcT+i6KpU+maCsEqr3Q5q+LDB5tH7Tz2qQ38V").Skip(2).Reverse().Concat(new byte[] { 0 }).ToArray();
            var mod = new BigInteger(kb);
            var o = new List<byte>();
            foreach (int i in new[] { 0, 40 })
            {
                var v = BigInteger.ModPow(new BigInteger(src.Skip(i).Take(40).Concat(new byte[] { 0 }).ToArray()), 65537, mod).ToByteArray();
                o.AddRange(v.Concat(new byte[64]).Take(39));
            }
            return o.Take(56).ToArray();
        }

        public Mix(Stream f, long at = 0)
        {
            F = f;
            var head = Bin.Read(f, at, 10);
            uint flags = Bin.U32(head, 0);
            byte[] raw; long start; int count;
            if ((flags & 0xffff) != 0 || (flags & ~0x30000u) != 0)
            {
                count = BitConverter.ToUInt16(head, 0); start = at + 6 + 12 * count; raw = Bin.Read(f, at + 6, 12 * count);
            }
            else if ((flags & 0x20000) != 0)
            {
                var bf = new Blowfish(Key(Bin.Read(f, at + 4, 80)));
                count = BitConverter.ToUInt16(bf.Decrypt(Bin.Read(f, at + 84, 8)), 0);
                int n = (6 + 12 * count + 7) / 8 * 8;
                raw = bf.Decrypt(Bin.Read(f, at + 84, n)).Skip(6).Take(12 * count).ToArray();
                start = at + 84 + n;
            }
            else { count = BitConverter.ToUInt16(head, 4); start = at + 10 + 12 * count; raw = Bin.Read(f, at + 10, 12 * count); }
            for (int i = 0; i < count; i++)
                Entries[Bin.U32(raw, 12 * i)] = new KeyValuePair<long, int>(start + Bin.U32(raw, 12 * i + 4), (int)Bin.U32(raw, 12 * i + 8));
        }
        public bool Has(string n) { return Entries.ContainsKey(Id(n)); }
        public byte[] Get(uint id) { var e = Entries[id]; return Bin.Read(F, e.Key, e.Value); }
        public byte[] Get(string n) { return Get(Id(n)); }
        public Mix Sub(string n) { return new Mix(F, Entries[Id(n)].Key); }

        // 游戏按“有符号编号”二分查找，顺序不能乱
        public static void Write(string path, Dictionary<uint, Func<byte[]>> files)
        {
            var order = files.Keys.OrderBy(i => (int)i).ToList();
            using (var o = File.Create(path))
            using (var w = new BinaryWriter(o))
            {
                var size = new List<int>();
                o.Position = 10 + 12 * order.Count;
                foreach (var i in order) { var b = files[i](); size.Add(b.Length); w.Write(b); }
                long total = size.Sum(x => (long)x);
                if (total > uint.MaxValue) throw new Exception("合成的文件太大");
                o.Position = 0;
                w.Write(0u); w.Write((ushort)order.Count); w.Write((uint)total);
                uint at = 0;
                for (int k = 0; k < order.Count; k++) { w.Write(order[k]); w.Write(at); w.Write((uint)size[k]); at += (uint)size[k]; }
            }
        }
    }

    // ---------------------------------------------------------------- 语音包 voice.pak
    class Clip { public string Name, Comp, File; public int Samples, Size; public long At; }

    class VoicePak
    {
        public readonly List<Clip> Clips = new List<Clip>();
        public VoicePak(string pak, string patch)                 // patch：在线更新里的同名句子替换包里的
        {
            Load(pak);
            if (patch == null) return;
            var old = Clips.ToList(); Clips.Clear(); Load(patch);
            var now = new HashSet<string>(Clips.Select(c => c.Name));
            Clips.InsertRange(0, old.Where(c => !now.Contains(c.Name)));
        }
        void Load(string p)
        {
            using (var r = new BinaryReader(File.OpenRead(p), Encoding.ASCII))
            {
                if (new string(r.ReadChars(4)) != "CNV1") throw new Exception("voice.pak 损坏");
                int n = r.ReadInt32();
                for (int i = 0; i < n; i++)
                    Clips.Add(new Clip { File = p, Name = Encoding.ASCII.GetString(r.ReadBytes(16)).TrimEnd('\0'), Comp = Encoding.ASCII.GetString(r.ReadBytes(8)).TrimEnd('\0'),
                                         Samples = r.ReadInt32(), At = r.ReadUInt32(), Size = r.ReadInt32() });
            }
        }
        public static byte[] Read(Clip c) { using (var f = File.OpenRead(c.File)) return Bin.Read(f, c.At, c.Size); }

        public static byte[] Wav(byte[] data, int samples)      // 和游戏自带的一样：IMA ADPCM 单声道 22050 Hz
        {
            const int block = 512, per = 1 + (block - 4) * 2, rate = 22050;
            var m = new MemoryStream();
            var w = new BinaryWriter(m);
            w.Write(Encoding.ASCII.GetBytes("RIFF")); w.Write(4 + 8 + 20 + 8 + 4 + 8 + data.Length); w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
            w.Write(20); w.Write((short)17); w.Write((short)1); w.Write(rate); w.Write((int)((long)rate * block / per)); w.Write((short)block); w.Write((short)4);
            w.Write((short)2); w.Write((short)per);
            w.Write(Encoding.ASCII.GetBytes("fact")); w.Write(4); w.Write(samples);
            w.Write(Encoding.ASCII.GetBytes("data")); w.Write(data.Length); w.Write(data);
            return m.ToArray();
        }
    }

    // ---------------------------------------------------------------- 4.5 速补丁（和 ra2voice/speed.py 逐字节一致）
    static class Speed
    {
        static readonly Encoding L1 = Encoding.GetEncoding(28591);
        const RegexOptions O = RegexOptions.Singleline;
        static readonly Regex Site = new Regex(@"(?:\x8b\x35(....)|\xe8(....)\x90)\x8d\x4c\x24.\xe8....\x8b\x4c\x24.\xa3....\x89\x0d....\x89\x35....", O);
        static readonly Regex Frame = new Regex(@"\xa1(....)\x83\xe0\x07\x3c\x07\x75", O);
        static readonly Regex Lock = new Regex(@"\xa0(....)\x84\xc0\x75\x2e(.{46})", O);
        static readonly Regex Hold = new Regex(@"\A\x8d\x4c\x24\x14\xc7\x05(....)\x02\x00\x00\x00\xe8", O);
        static readonly Regex Open = new Regex(@"\A\xc6\x05....\x01\xc7\x05(....)\x02\x00\x00\x00\xeb", O);
        static readonly Regex Say = new Regex(@"\x68\x46\x40\x00\x00\x8d\x94\x24....\x51\x52\x6a\x00\x6a\x00\xb9(....)\xe8(....)", O);
        static readonly string[] Names = { "6（最快）", "5", "4.5", "3", "2", "1", "0（最慢）" };
        static readonly byte[] Mark = L1.GetBytes("CNVSPEED2\0\0\0");
        const int Saved = 19;

        static T One<T>(IEnumerable<T> it) { var l = it.ToList(); if (l.Count != 1) throw new Exception("这个版本的游戏程序不支持 4.5 速补丁"); return l[0]; }
        static byte[] B(params byte[] b) { return b; }
        static byte[] P(uint v) { return BitConverter.GetBytes(v); }
        static byte[] P(int v) { return BitConverter.GetBytes(v); }
        static byte[] Cat(params byte[][] a) { return a.SelectMany(x => x).ToArray(); }
        static uint U(string s) { return BitConverter.ToUInt32(L1.GetBytes(s), 0); }

        static List<uint[]> Sections(byte[] d)
        {
            int pe = (int)Bin.U32(d, 0x3c), n = BitConverter.ToUInt16(d, pe + 6), opt = BitConverter.ToUInt16(d, pe + 20);
            uint b = Bin.U32(d, pe + 52);
            return Enumerable.Range(0, n).Select(i => { int h = pe + 24 + opt + 40 * i + 8; return new[] { b + Bin.U32(d, h + 4), Bin.U32(d, h), Bin.U32(d, h + 12), Bin.U32(d, h + 8) }; }).ToList();
        }

        static uint ImportSlot(byte[] d, string name)
        {
            var secs = Sections(d);
            int pe = (int)Bin.U32(d, 0x3c);
            uint b = Bin.U32(d, pe + 52);
            Func<uint, int> off = rva => { foreach (var s in secs) if (s[0] <= b + rva && b + rva < s[0] + s[3]) return (int)(b + rva - s[0] + s[2]); throw new Exception("程序文件结构异常"); };
            var want = Encoding.ASCII.GetBytes(name + "\0");
            for (int at = off(Bin.U32(d, pe + 24 + 104)); Bin.U32(d, at + 12) != 0; at += 20)
            {
                uint slots = Bin.U32(d, at + 16), names = Bin.U32(d, at) != 0 ? Bin.U32(d, at) : slots, t;
                for (uint i = 0; (t = Bin.U32(d, off(names) + 4 * (int)i)) != 0; i++)
                    if (t >> 31 == 0 && d.Skip(off(t) + 2).Take(want.Length).SequenceEqual(want)) return b + slots + 4 * i;
            }
            throw new Exception("程序文件结构异常");
        }

        static byte[] Cave(uint at, uint gs, uint frame, uint keys, uint box, uint say)
        {
            var c = B(0x53, 0x52, 0x31, 0xdb);
            foreach (var k in new[] { new[] { 0x6b, 0x4b }, new[] { 0xbb, 0x4b }, new[] { 0x6d, 0x43 }, new[] { 0xbd, 0x43 } })
                c = Cat(c, B(0x68), P(k[0]), B(0xff, 0x15), P(keys), B(0x66, 0x3d, 0x01, 0x80, 0x75, 0x01, (byte)k[1]));
            var show = Cat(B(0xa3), P(gs), B(0x6a, 0, 0x6a, 120, 0x68, 0x46, 0x40, 0, 0, 0x6a, 3, 0xc1, 0xe0, 5, 5), L1.GetBytes("TABL"), B(0x50, 0x6a, 0, 0x6a, 0, 0xb9), P(box), B(0xe8), L1.GetBytes("CALL"));
            var step = Cat(B(0xa1), P(gs), B(0x01, 0xd8, 0x83, 0xf8, 6, 0x77, (byte)show.Length), show);
            c = Cat(c, B(0x85, 0xdb, 0x74, (byte)step.Length), step);
            c = Cat(c, B(0x8b, 0x35), P(gs), B(0x83, 0xfe, 2, 0x75, 0x0a, 0xf6, 0x05), P(frame), B(1, 0x74, 1, 0x4e, 0x5a, 0x5b, 0xc3));
            c = Cat(c, Enumerable.Repeat((byte)0x90, (16 - c.Length % 16) % 16).ToArray());
            Array.Copy(P(at + (uint)c.Length), 0, c, L1.GetString(c).IndexOf("TABL", StringComparison.Ordinal), 4);
            int i = L1.GetString(c).IndexOf("CALL", StringComparison.Ordinal);
            Array.Copy(P(say - (at + (uint)i + 4)), 0, c, i, 4);
            foreach (var n in Names) { var t = new byte[32]; Encoding.Unicode.GetBytes("游戏速度：" + n).CopyTo(t, 0); c = Cat(c, t); }
            return c;
        }

        static void Put(byte[] o, long at, byte[] b) { Array.Copy(b, 0, o, at, b.Length); }

        public static byte[] Patch(byte[] d, bool on)
        {
            var s0 = Sections(d)[0];
            uint va = s0[0], vs = s0[1], ro = s0[2], rs = s0[3];
            string text = L1.GetString(d, (int)ro, (int)rs);
            int site = One(Site.Matches(text).Cast<Match>()).Index;
            uint frame = U(One(Frame.Matches(text).Cast<Match>().Select(m => m.Groups[1].Value).Distinct()));
            var lk = One(Lock.Matches(text).Cast<Match>().Where(m => m.Index + m.Length == site));
            string flag = lk.Groups[1].Value, body = lk.Groups[2].Value;
            string gs = One(new[] { Hold.Match(body), Open.Match(body) }.Where(m => m.Success)).Groups[1].Value;
            var say = One(Say.Matches(text).Cast<Match>().Where(m => text.IndexOf(gs, m.Index - 0xa0, 0xa0, StringComparison.Ordinal) >= 0)
                .Select(m => Tuple.Create(U(m.Groups[1].Value), va + (uint)(m.Index + m.Length) + U(m.Groups[2].Value))).Distinct());
            uint at = vs + 15 & ~15u;
            var code = Cave(va + at + (uint)Mark.Length + Saved + 1, U(gs), frame, ImportSlot(d, "GetAsyncKeyState"), say.Item1, say.Item2);
            int size = Mark.Length + Saved + 1 + code.Length;
            if (at + size > rs || (vs + 0xfff & ~0xfffu) < at + size) throw new Exception("程序里没有放补丁的空间");
            var old = d.Skip((int)(ro + at)).Take(size).ToArray();
            bool has = old.Take(Mark.Length).SequenceEqual(Mark);
            if (!has && old.Any(x => x != 0)) throw new Exception("程序里没有放补丁的空间");
            var original = has ? old.Skip(Mark.Length).Take(Saved).ToArray() : L1.GetBytes(body.Substring(0, Saved));
            var o = (byte[])d.Clone();
            long b = ro + lk.Groups[2].Index;
            if (on)
            {
                Put(o, ro + at, Cat(Mark, original, B(0x90), code));
                Put(o, b, Cat(B(0xc6, 5), L1.GetBytes(flag), B(1, 0xc7, 5), L1.GetBytes(gs), B(2, 0, 0, 0, 0xeb, (byte)(body.Length - Saved))));
                Put(o, ro + site, Cat(B(0xe8), P(at + (uint)Mark.Length + Saved + 1 - (uint)(site + 5)), B(0x90)));
            }
            else
            {
                Put(o, ro + at, new byte[size]);
                Put(o, b, original);
                Put(o, ro + site, Cat(B(0x8b, 0x35), L1.GetBytes(gs)));
            }
            return o;
        }
    }

    // ---------------------------------------------------------------- 过场动画 movie.pak：新音轨 + 官方版的画面位置表
    class MovieDelta { public string File; public uint Id; public int SrcSize, Ops; public byte[] Tag; public long OpsAt, DataAt; public bool Yr { get { return Tag[0] == (byte)'y'; } } }

    class MoviePak
    {
        public readonly List<MovieDelta> Items = new List<MovieDelta>();
        public MoviePak(string pak, string patch)                 // 同一段动画，补丁里的优先
        {
            Load(pak);
            if (patch == null) return;
            var old = Items.ToList(); Items.Clear(); Load(patch);
            var now = new HashSet<string>(Items.Select(Key));
            Items.AddRange(old.Where(m => !now.Contains(Key(m))));
        }
        static string Key(MovieDelta m) { return m.Id + BitConverter.ToString(m.Tag); }
        void Load(string p)
        {
            using (var r = new BinaryReader(File.OpenRead(p), Encoding.ASCII))
            {
                if (new string(r.ReadChars(4)) != "CNM1") throw new Exception("movie.pak 损坏");
                int n = r.ReadInt32();
                for (int i = 0; i < n; i++)
                    Items.Add(new MovieDelta { File = p, Id = r.ReadUInt32(), SrcSize = r.ReadInt32() + 0 * r.ReadInt32(), Tag = r.ReadBytes(20), Ops = r.ReadInt32(), OpsAt = r.ReadInt64(), DataAt = r.ReadInt64() });
            }
        }
        // 玩家的动画和我们的声音对得上吗：帧率相同，长短差不到一秒。画面数据本身可以不同（别的语言版、重新压制过）
        public bool Fits(MovieDelta m, byte[] head)
        {
            using (var f = File.OpenRead(m.File))
            {
                var h = Bin.Read(f, m.DataAt, 44);
                return head.Length >= 44 && Encoding.ASCII.GetString(head, 0, 3) == "BIK" && Bin.U32(head, 40) <= 8
                    && Bin.U32(head, 28) * (ulong)Bin.U32(h, 32) == Bin.U32(h, 28) * (ulong)Bin.U32(head, 32) && Math.Abs((long)Bin.U32(head, 8) - Bin.U32(h, 8)) <= 14;
            }
        }
        // Bink 文件：文件头、每帧的位置表，然后每帧是“各声道的声音包 + 画面”。画面照抄玩家的，声音换成我们的
        public byte[] Mux(MovieDelta m, byte[] src)
        {
            byte[] lit;
            using (var f = File.OpenRead(m.File))
            {
                var ops = Bin.Read(f, m.OpsAt, 8 * m.Ops); int n = 0;
                for (int i = 0; i < m.Ops; i++) if (Bin.U32(ops, 8 * i) == uint.MaxValue) n += (int)Bin.U32(ops, 8 * i + 4);
                lit = Bin.Read(f, m.DataAt, n);                   // 我们的文件头 + 一帧帧的声音包
            }
            int frames = (int)Bin.U32(src, 8), tracks = (int)Bin.U32(src, 40), table = 44 + 12 * tracks, mine = (int)Bin.U32(lit, 8);
            int at = (int)(Bin.U32(lit, 56) & ~1u);
            var o = new MemoryStream(src.Length + lit.Length);
            o.Write(src, 0, 40); o.Write(lit, 40, 16);            // 一条声道，格式用我们的
            int pos = 56 + 4 * (frames + 1); uint largest = 0;
            var tab = new byte[4 * (frames + 1)];
            o.Position = pos;
            for (int k = 0; k < frames; k++)
            {
                uint a = Bin.U32(src, table + 4 * k), end = Bin.U32(src, table + 4 * k + 4) & ~1u;
                int p = (int)(a & ~1u);
                for (int t = 0; t < tracks; t++) p = checked(p + 4 + (int)Bin.U32(src, p));
                if (p > end || end > src.Length) throw new Exception("动画文件损坏");
                BitConverter.GetBytes((uint)o.Position | a & 1).CopyTo(tab, 4 * k);
                long start = o.Position;
                if (k < mine) { int n = 4 + (int)Bin.U32(lit, at); o.Write(lit, at, n); at += n; } else o.Write(new byte[4], 0, 4);
                o.Write(src, p, (int)end - p);
                largest = Math.Max(largest, (uint)(o.Position - start));
            }
            BitConverter.GetBytes((uint)o.Position | Bin.U32(src, table + 4 * frames) & 1).CopyTo(tab, 4 * frames);
            var r = o.ToArray();
            tab.CopyTo(r, 56); BitConverter.GetBytes(r.Length - 8).CopyTo(r, 4); BitConverter.GetBytes(largest).CopyTo(r, 12);
            return r;
        }
    }

    // ---------------------------------------------------------------- 游戏与安装
    class Game
    {
        public string Dir, Kind;                                  // ra2 | yr
        public bool Yr { get { return Kind == "yr"; } }
        public string Label { get { return Yr ? "尤里的复仇" : "红色警戒2（原版）"; } }
        public System.Windows.Controls.CheckBox Box;
        public System.Windows.Controls.TextBlock State;
    }

    class Comp
    {
        public string Id, Name, Note;
        public System.Windows.Controls.CheckBox Box;
    }

    class Mod
    {
        public const string StateFile = "CNVoice.json", Backup = "CNVoice_backup";
        public readonly string Files;
        public readonly Updates Up;
        public string Version { get { return Up.NowVersion; } }
        public Action<string> Log = s => { };
        public Action<double> Progress = d => { };
        public readonly List<string> Notes = new List<string>();
        public readonly List<Comp> Comps;

        public Mod(string files)
        {
            Files = files;
            Up = new Updates(files, new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(Path.Combine(files, "package.json"), Encoding.UTF8)));
            Comps = new List<Comp> {
                new Comp { Id = "unit",  Name = "单位语音",       Note = "选中、移动、攻击时的语音" },
                new Comp { Id = "eva",   Name = "播报与战役语音", Note = "三套 EVA、任务对话、教学关" },
                new Comp { Id = "movie", Name = "过场动画配音",   Note = "剧情动画，要多占约 1 GB 硬盘" },
                new Comp { Id = "taunt", Name = "嘲讽语音",       Note = "联机和遭遇战里的八国嘲讽" },
                new Comp { Id = "text",  Name = "简体中文文字",   Note = "界面、说明、任务和动画字幕" },
                new Comp { Id = "speed", Name = "4.5 速与调速键", Note = "4 档变 4.5 速，游戏里按 + - 调速" },
            }.Where(c => Available(c.Id)).ToList();
        }
        bool Available(string id)
        {
            return id == "speed" || (id == "text" ? File.Exists(Path.Combine(Files, "text", "ra2.csf")) : File.Exists(Path.Combine(Files, id == "movie" ? "movie.pak" : "voice.pak")));
        }

        public static List<Game> GamesIn(string dir)
        {
            var o = new List<Game>();
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) return o;
            if (File.Exists(Path.Combine(dir, "ra2.mix")) && (File.Exists(Path.Combine(dir, "language.mix")) || File.Exists(Path.Combine(dir, "game.exe")))) o.Add(new Game { Dir = dir, Kind = "ra2" });
            if (File.Exists(Path.Combine(dir, "ra2md.mix")) && (File.Exists(Path.Combine(dir, "langmd.mix")) || File.Exists(Path.Combine(dir, "gamemd.exe")))) o.Add(new Game { Dir = dir, Kind = "yr" });
            return o;
        }

        public static List<Game> Find(string exeDir)
        {
            var c = new List<string>();
            foreach (var root in new[] { @"SOFTWARE\WOW6432Node\Westwood", @"SOFTWARE\Westwood" })
                foreach (var g in new[] { "Red Alert 2", "Yuri's Revenge" })
                    foreach (var hive in new[] { Registry.LocalMachine, Registry.CurrentUser })
                        try { using (var k = hive.OpenSubKey(root + "\\" + g)) { var s = k == null ? null : k.GetValue("InstallPath") as string; if (s != null) c.Add(Path.GetDirectoryName(s)); } } catch { }
            foreach (var root in new[] { @"SOFTWARE\WOW6432Node\EA Games", @"SOFTWARE\EA Games", @"SOFTWARE\WOW6432Node\Electronic Arts\EA Games", @"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall", @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall" })
                try
                {
                    using (var k = Registry.LocalMachine.OpenSubKey(root))
                        if (k != null) foreach (var n in k.GetSubKeyNames())
                            using (var s = k.OpenSubKey(n))
                                if (s != null && Regex.IsMatch(n + " " + s.GetValue("DisplayName"), @"Red Alert (2|II)\b|Yuri|红色警戒 ?2|尤里", RegexOptions.IgnoreCase))
                                    foreach (var v in new[] { "Install Dir", "InstallLocation", "Install Location" }) { var p = s.GetValue(v) as string; if (!string.IsNullOrEmpty(p)) c.Add(p); }
                }
                catch { }
            try
            {
                string steam;
                using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam")) steam = k == null ? null : k.GetValue("SteamPath") as string;
                if (!string.IsNullOrEmpty(steam))
                {
                    var libs = new List<string> { steam };
                    var vdf = Path.Combine(steam, @"steamapps\libraryfolders.vdf");
                    if (File.Exists(vdf)) foreach (Match m in Regex.Matches(File.ReadAllText(vdf), "\"path\"\\s+\"([^\"]+)\"")) libs.Add(m.Groups[1].Value.Replace(@"\\", @"\"));
                    foreach (var l in libs) c.Add(Path.Combine(l, "steamapps", "common", "Command & Conquer Red Alert II"));
                }
            }
            catch { }
            c.AddRange(Folders.Saved(Path.Combine(exeDir, "files")));
            c.Add(Path.GetDirectoryName(exeDir));                 // 安装包解压在游戏目录里
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var o = new List<Game>();
            foreach (var d in c)
                try
                {
                    var full = Path.GetFullPath(d.Trim('"').Replace('/', '\\')).TrimEnd('\\');
                    if (!seen.Add(full)) continue;
                    var sub = Path.Combine(full, "RA2");
                    o.AddRange(GamesIn(full));
                    if (seen.Add(sub)) o.AddRange(GamesIn(sub));  // EA App 版的游戏在 RA2 子文件夹里
                }
                catch { }
            return o;
        }

        // ---- 状态：每个游戏装了哪些、用了哪个文件名
        Dictionary<string, object> State(string dir)
        {
            var p = Path.Combine(dir, StateFile);
            try { if (File.Exists(p)) return new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(p, Encoding.UTF8)); } catch { }
            return new Dictionary<string, object>();
        }
        void Save(string dir, Dictionary<string, object> s)
        {
            var p = Path.Combine(dir, StateFile);
            if (new[] { "ra2", "yr" }.All(k => List(s, k).Count == 0)) { File.Delete(p); return; }
            File.WriteAllText(p, new JavaScriptSerializer().Serialize(s), new UTF8Encoding(false));
        }
        static List<string> List(Dictionary<string, object> s, string k)
        {
            object v;
            return s.TryGetValue(k, out v) && v is System.Collections.IEnumerable && !(v is string) ? ((System.Collections.IEnumerable)v).Cast<object>().Select(Convert.ToString).ToList() : new List<string>();
        }
        static string Str(Dictionary<string, object> s, string k) { object v; return s.TryGetValue(k, out v) ? v as string : null; }
        public List<string> Installed(Game g) { return List(State(g.Dir), g.Kind); }
        public string InstalledVersion(Game g) { return Str(State(g.Dir), g.Kind + "_version"); }
        public string InstalledBuild(Game g) { return Str(State(g.Dir), g.Kind + "_build") ?? ""; }

        public bool Behind(Game g) { return Installed(g).Count > 0 && string.CompareOrdinal(InstalledBuild(g), Up.NowBuild) < 0; }

        public static List<string> Running(string dir)
        {
            var o = new List<string>();
            foreach (var n in new[] { "game", "gamemd", "Ra2", "RA2MD" })
                foreach (var p in Process.GetProcessesByName(n))
                    try { if (p.MainModule.FileName.StartsWith(dir + "\\", StringComparison.OrdinalIgnoreCase)) o.Add(n); } catch { if (n != "game") o.Add(n); }
            return o;
        }

        // ---- 有原件的文件：先备份再换，卸载时放回；原来没有的，卸载时删掉
        static string Real(string dir, string rel)                // 保留原文件名的大小写
        {
            var p = Path.Combine(dir, rel);
            return File.Exists(p) ? Path.Combine(Path.GetDirectoryName(rel), Path.GetFileName(Directory.GetFiles(Path.GetDirectoryName(p), Path.GetFileName(p))[0])) : rel;
        }
        void Swap(string dir, string rel, byte[] data)
        {
            rel = Real(dir, rel);
            string dst = Path.Combine(dir, rel), bak = Path.Combine(dir, Backup, rel), none = bak + ".none";
            if (!File.Exists(bak) && !File.Exists(none))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(bak));
                if (File.Exists(dst)) { File.Copy(dst, bak + ".tmp", true); File.Move(bak + ".tmp", bak); }
                else File.WriteAllText(none, "");
            }
            WriteSafe(dst, data);
        }
        static void WriteSafe(string dst, byte[] data)
        {
            if (File.Exists(dst)) File.SetAttributes(dst, FileAttributes.Normal);
            File.WriteAllBytes(dst + ".cnvtmp", data);
            if (File.Exists(dst)) File.Delete(dst);
            File.Move(dst + ".cnvtmp", dst);
        }
        void Restore(string dir, string rel)
        {
            if (Directory.Exists(Path.Combine(dir, Backup))) rel = Real(Path.Combine(dir, Backup), rel);
            string dst = Path.Combine(dir, rel), bak = Path.Combine(dir, Backup, rel);
            if (File.Exists(bak + ".none")) { if (File.Exists(dst)) File.Delete(dst); File.Delete(bak + ".none"); }
            else if (File.Exists(bak)) { if (File.Exists(dst)) { File.SetAttributes(dst, FileAttributes.Normal); File.Delete(dst); } File.Move(bak, dst); }
        }

        static List<string> Ours(Dictionary<string, object> s) { return new[] { "ra2_voice", "ra2_movie", "yr_voice", "yr_movie" }.Select(k => Str(s, k)).Where(x => x != null).ToList(); }

        string FreeMix(Game g, Dictionary<string, object> s, string key, int above = 0)
        {
            var mine = Str(s, key);
            if (mine != null && int.Parse(Regex.Match(mine, @"(\d\d)\.mix$").Groups[1].Value) > above) return mine;
            var used = new HashSet<string>(s.Values.OfType<string>(), StringComparer.OrdinalIgnoreCase);
            for (int i = Math.Max(9, above + 1); i < 100; i++)                          // 02～08 留给别的补丁
            {
                var n = (g.Yr ? "expandmd" : "expand") + i.ToString("00") + ".mix";
                if (!File.Exists(Path.Combine(g.Dir, n)) && !used.Contains(n)) return n;
            }
            throw new Exception("没有可用的 expand 编号（被其他 mod 占用了）");
        }

        void Voice(Game g, Dictionary<string, object> s, List<string> want)
        {
            string key = g.Kind + "_voice";
            var comps = want.Where(c => c == "unit" || c == "eva").ToList();
            if (comps.Count == 0) { Drop(g, s, key); return; }
            Log(g.Label + "：合成语音包……");
            var pak = new VoicePak(Path.Combine(Files, "voice.pak"), Up.Overlay("voice"));
            var files = new Dictionary<uint, Func<byte[]>>();
            var main = Path.Combine(g.Dir, g.Yr ? "langmd.mix" : "language.mix");
            if (!File.Exists(main)) throw new Exception("缺少 " + Path.GetFileName(main));
            using (var alien = new Foreign(g, Ours(s)))
            using (var f = File.OpenRead(main))
            {
                var all = new Mix(f); var inner = g.Yr ? "audiomd.mix" : "audio.mix";
                if (!all.Has(inner)) throw new Exception(Path.GetFileName(main) + " 里没有语音包");
                var m = all.Sub(inner);
                byte[] idx = m.Get("audio.idx"), bag = m.Get("audio.bag");
                // 别的 mod 自带语音包：以它的为底，只换它没动过的句子
                var official = new Dictionary<string, uint>();
                var other = alien.Packs.FirstOrDefault(p => alien.Voices(p) != null);
                if (other != null)
                {
                    for (int i = 0, n = BitConverter.ToInt32(idx, 8); i < n; i++) official[Encoding.ASCII.GetString(idx, 12 + 36 * i, 16).Split('\0')[0].ToLowerInvariant()] = Bin.U32(idx, 12 + 36 * i + 20);
                    var v = alien.Voices(other); idx = v.Get("audio.idx"); bag = v.Get("audio.bag");
                    Notes.Add(g.Label + "：" + other.Name + " 自带语音，它改过的句子保持原样，其余换成中文");
                }
                if (Encoding.ASCII.GetString(idx, 0, 4) != "GABA") throw new Exception("语音索引的格式不认识");
                var name = FreeMix(g, s, key, other == null ? 0 : other.No);
                int count = BitConverter.ToInt32(idx, 8);
                var at = new Dictionary<string, int>();
                for (int i = 0; i < count; i++) at[Encoding.ASCII.GetString(idx, 12 + 36 * i, 16).Split('\0')[0].ToLowerInvariant()] = i;
                var swap = new Dictionary<int, Clip>();
                foreach (var c in pak.Clips.Where(c => comps.Contains(c.Comp)))
                {
                    int i;
                    if (at.TryGetValue(c.Name, out i)) { uint was; if (other == null || official.TryGetValue(c.Name, out was) && was == Bin.U32(idx, 12 + 36 * i + 20)) swap[i] = c; }
                    else if (m.Has(c.Name + ".wav"))
                    {
                        uint id = Mix.Id(c.Name + ".wav");
                        if (alien.HasFile(id)) continue;
                        var w = VoicePak.Wav(VoicePak.Read(c), c.Samples);
                        files[id] = () => w;
                    }
                }
                var o = new MemoryStream(bag.Length);
                for (int i = 0; i < count; i++)
                {
                    int h = 12 + 36 * i;
                    byte[] d; Clip c;
                    int off = (int)o.Length;
                    if (swap.TryGetValue(i, out c))
                    {
                        d = VoicePak.Read(c); o.Write(d, 0, d.Length);
                        BitConverter.GetBytes(22050).CopyTo(idx, h + 24); BitConverter.GetBytes(12).CopyTo(idx, h + 28); BitConverter.GetBytes(512).CopyTo(idx, h + 32);
                        BitConverter.GetBytes(d.Length).CopyTo(idx, h + 20);
                    }
                    else o.Write(bag, (int)Bin.U32(idx, h + 16), (int)Bin.U32(idx, h + 20));
                    BitConverter.GetBytes(off).CopyTo(idx, h + 16);
                }
                var nb = o.ToArray();
                files[Mix.Id("audio.idx")] = () => idx;
                files[Mix.Id("audio.bag")] = () => nb;
                if (swap.Count + files.Count < 3) throw new Exception("语音名称和官方版对不上");
                WriteMix(g, name, files, nb.Length + (60L << 20));
                if (Str(s, key) != null && Str(s, key) != name) Drop(g, s, key);
                s[key] = name;
            }
        }

        void WriteMix(Game g, string name, Dictionary<uint, Func<byte[]>> files, long need)
        {
            var dst = Path.Combine(g.Dir, name);
            var free = new DriveInfo(Path.GetPathRoot(dst)).AvailableFreeSpace + (File.Exists(dst) ? new FileInfo(dst).Length : 0);
            if (free < need) throw new Exception("硬盘空间不够，还需要 " + need / (1 << 20) + " MB");
            try { Mix.Write(dst + ".cnvtmp", files); } catch { File.Delete(dst + ".cnvtmp"); throw; }
            if (File.Exists(dst)) File.Delete(dst);
            File.Move(dst + ".cnvtmp", dst);
        }
        void Drop(Game g, Dictionary<string, object> s, string key)
        {
            var n = Str(s, key);
            if (n == null) return;
            File.Delete(Path.Combine(g.Dir, n));
            s.Remove(key);
        }

        void Movies(Game g, Dictionary<string, object> s, bool want)
        {
            string key = g.Kind + "_movie";
            if (!want) { Drop(g, s, key); return; }
            var pak = new MoviePak(Path.Combine(Files, "movie.pak"), Up.Overlay("movie"));
            var have = pak.Items.ToLookup(m => m.Id);
            var files = new Dictionary<uint, Func<byte[]>>();
            long need = 50 << 20;
            var open = new List<FileStream>();
            int bad = 0, done = 0;
            try
            {
                var packs = Directory.GetFiles(g.Dir, g.Yr ? "movmd*.mix" : "movies*.mix").OrderBy(x => x, StringComparer.OrdinalIgnoreCase).ToList();
                foreach (var p in packs)
                {
                    var f = File.OpenRead(p); open.Add(f);
                    Mix m;
                    try { m = new Mix(f); } catch { bad++; continue; }
                    foreach (var e in m.Entries.Keys.ToList())
                    {
                        if (files.ContainsKey(e) || !have.Contains(e)) continue;
                        var head = Bin.Read(f, m.Entries[e].Key, Math.Min(64, m.Entries[e].Value));
                        var d = have[e].Where(x => x.Yr == g.Yr).OrderBy(x => x.SrcSize == m.Entries[e].Value ? 0 : 1).FirstOrDefault(x => pak.Fits(x, head));
                        if (d == null) { bad++; continue; }
                        uint id = e;
                        need += m.Entries[e].Value / 8 * 9L;
                        files[id] = () =>
                        {
                            Log(g.Label + "：合成过场动画 " + ++done + " / " + files.Count);
                            Progress((double)done / files.Count);
                            var src = m.Get(id);
                            try { return pak.Mux(d, src); } catch (Exception) { bad++; return src; }
                        };
                    }
                }
                if (files.Count == 0) { Drop(g, s, key); throw new Exception("没有找到官方的过场动画文件（精简版常常删掉它们）"); }
                var name = FreeMix(g, s, key);
                WriteMix(g, name, files, need);
                s[key] = name;
                if (bad > 0) Notes.Add(g.Label + "：有 " + bad + " 段过场动画的长度和官方版不一样，中文对不上画面，保持原声");
            }
            finally { foreach (var f in open) f.Dispose(); }
        }

        void Text(Game g, Dictionary<string, object> s, bool want)
        {
            string csf = g.Yr ? "ra2md.csf" : "ra2.csf", sub = g.Yr ? "subtitlemd.txt" : "subtitle.txt";
            if (!want) { Restore(g.Dir, csf); Restore(g.Dir, sub); return; }
            var ours = File.ReadAllBytes(Up.Overlay(csf) ?? Path.Combine(Files, "text", csf));
            using (var alien = new Foreign(g, Ours(s)))
            {
                if (alien.Mod != null) throw new Exception("检测到其他 mod（" + alien.Mod + "），换掉文字会让它的单位名称错乱");
                Letters(g.Dir, Csf.Chars(ours));
                var theirs = new List<byte[]>();
                foreach (var p in new[] { Path.Combine(g.Dir, Backup, csf), Path.Combine(g.Dir, csf) }) if (File.Exists(p)) { theirs.Add(File.ReadAllBytes(p)); break; }
                foreach (var p in alien.Packs) try { if (p.Mix.Has(csf)) theirs.Add(p.Mix.Get(csf)); } catch { }
                Swap(g.Dir, csf, Csf.AddMissing(ours, theirs));
            }
            Swap(g.Dir, sub, File.ReadAllBytes(Up.Overlay(sub) ?? Path.Combine(Files, "text", sub)));
        }
        void Letters(string dir, HashSet<char> need)              // 两个游戏共用一个字库；缺简体字就补，不缺就不动
        {
            string loose = Path.Combine(dir, "game.fnt"), kept = Path.Combine(dir, Backup, "game.fnt"), main = Path.Combine(dir, "ra2.mix");
            byte[] d;
            if (File.Exists(kept)) d = File.ReadAllBytes(kept);
            else if (File.Exists(loose) && !File.Exists(kept + ".none")) d = File.ReadAllBytes(loose);
            else if (File.Exists(main)) using (var f = File.OpenRead(main)) d = new Mix(f).Sub("local.mix").Get("game.fnt");
            else throw new Exception("缺少 ra2.mix，找不到游戏字库");
            var font = new Fnt(d);
            if (!need.Any(c => font.Lacks(c))) return;
            Log("补充简体字库……");
            d = font.Filled(); font = new Fnt(d);
            int lost = need.Count(c => font.Lacks(c));
            if (lost > 0) throw new Exception("游戏字库缺 " + lost + " 个简体字，系统里也没有宋体可以补，装上会显示成方框");
            Swap(dir, "game.fnt", d);
        }

        void Taunts(string dir, bool want)
        {
            var folder = Path.Combine(dir, "Taunts");
            if (!Directory.Exists(folder)) { if (want) throw new Exception("游戏里没有 Taunts 文件夹"); return; }
            var pak = new VoicePak(Path.Combine(Files, "voice.pak"), Up.Overlay("voice"));
            foreach (var c in pak.Clips.Where(c => c.Comp == "taunt"))
                    if (want) Swap(dir, "Taunts\\" + c.Name + ".wav", VoicePak.Wav(VoicePak.Read(c), c.Samples));
                    else Restore(dir, "Taunts\\" + c.Name + ".wav");
        }

        void SetSpeed(Game g, bool want)
        {
            var exe = Path.Combine(g.Dir, g.Yr ? "gamemd.exe" : "game.exe");
            if (want && g.Yr && File.Exists(Path.Combine(g.Dir, "Syringe.exe")) && !File.Exists(Path.Combine(g.Dir, "gamemd-spawn.exe"))) throw new Exception("这里装了 Ares 类 mod，它会核对游戏程序，改了可能启动不了");
            if (!File.Exists(exe)) { if (want) throw new Exception("没有找到 " + Path.GetFileName(exe)); return; }
            var old = File.ReadAllBytes(exe);
            var now = Speed.Patch(old, want);
            if (!old.SequenceEqual(now)) WriteSafe(exe, now);
        }

        public void Apply(Game g, List<string> want)
        {
            var run = Running(g.Dir);
            if (run.Count > 0) throw new Exception("游戏正在运行（" + string.Join("、", run) + "），请先退出游戏");
            var s = State(g.Dir);
            var had = List(s, g.Kind);
            var other = List(s, g.Yr ? "ra2" : "yr");
            var done = had.ToList();
            // 某一项装不上：说明原因，继续装别的。卸载时出错照样报错
            Func<string, Action, bool> soft = (what, act) =>
            {
                try { act(); return true; }
                catch (UnauthorizedAccessException) { throw; }
                catch (Exception e) { Notes.Add(g.Label + "：" + what + "没有装。" + e.Message + "。其他内容不受影响"); return false; }
            };
            Action<string, Action> step = (id, act) =>
            {
                if (!want.Contains(id) && !had.Contains(id)) return;
                if (!want.Contains(id)) act();
                else if (!soft(Comps.Where(c => c.Id == id).Select(c => c.Name).FirstOrDefault() ?? id, act)) { if (id == "movie" && Str(s, g.Kind + "_movie") == null) { done.Remove(id); s[g.Kind] = done; Save(g.Dir, s); } return; }
                done.Remove(id); if (want.Contains(id)) done.Add(id);
                s[g.Kind] = done; s[g.Kind + "_version"] = Version; s[g.Kind + "_build"] = Up.NowBuild; Save(g.Dir, s);
            };
            Progress(0);
            if (new[] { "unit", "eva" }.Any(x => want.Contains(x) || had.Contains(x)))
            {
                Action voice = () =>
                {
                    Voice(g, s, want);
                    foreach (var id in new[] { "unit", "eva" }) { done.Remove(id); if (want.Contains(id)) done.Add(id); }
                    s[g.Kind] = done; s[g.Kind + "_version"] = Version; s[g.Kind + "_build"] = Up.NowBuild; Save(g.Dir, s);
                };
                if (want.Contains("unit") || want.Contains("eva")) soft("语音", voice); else voice();
            }
            step("text", () => { Log(g.Label + "：更换文字……"); Text(g, s, want.Contains("text")); if (!want.Contains("text") && !other.Contains("text")) Restore(g.Dir, "game.fnt"); });
            step("taunt", () => { Log(g.Label + "：更换嘲讽语音……"); Taunts(g.Dir, want.Contains("taunt") || other.Contains("taunt")); });
            step("speed", () => SetSpeed(g, want.Contains("speed")));
            step("movie", () => Movies(g, s, want.Contains("movie")));
            var bak = Path.Combine(g.Dir, Backup);
            if (Directory.Exists(bak) && !Directory.EnumerateFiles(bak, "*", SearchOption.AllDirectories).Any()) Directory.Delete(bak, true);
            Save(g.Dir, s);
            Progress(1);
        }
    }
}
