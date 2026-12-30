// 游戏点阵字库 game.fnt。原版字库只有繁体，许多简体字占着编号却是空方框；用玩家系统里的宋体点阵补上。
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;

namespace CNVoice
{
    class Fnt
    {
        const int Table = 28, Glyphs = 28 + 131072;
        readonly byte[] d; readonly int stride, lines, count, size, box;

        public Fnt(byte[] data)
        {
            d = data;
            if (d.Length < Glyphs || Encoding.ASCII.GetString(d, 0, 4) != "fonT") throw new Exception("字库格式不认识");
            stride = BitConverter.ToInt32(d, 8); lines = BitConverter.ToInt32(d, 12); count = BitConverter.ToInt32(d, 20); size = BitConverter.ToInt32(d, 24);
            if (size != 1 + stride * lines || Glyphs + (long)count * size > d.Length) throw new Exception("字库格式不认识");
            // 空方框：很多汉字共用的那个字形
            var g = Enumerable.Range(0x4e00, 0x51a6).Select(Of).Where(i => i != 0).GroupBy(i => i).OrderByDescending(x => x.Count()).FirstOrDefault();
            box = g != null && g.Count() > 20 ? g.Key : -1;
        }
        int Of(int c) { return BitConverter.ToUInt16(d, Table + 2 * c); }
        public bool Lacks(int c) { int i = Of(c); return i == 0 || i == box; }

        public byte[] Filled()                                    // 补齐常用汉字区里缺的字
        {
            var need = Enumerable.Range(0x4e00, 0x51a6).Where(Lacks).ToList();
            var add = new MemoryStream();
            var o = (byte[])d.Clone();
            int n = count;
            // 字宽跟着原字库里的汉字走，不然新旧字混排时疏密不匀
            var wide = Enumerable.Range(0x4e00, 0x51a6).Where(c => !Lacks(c)).Select(c => d[Glyphs + (Of(c) - 1) * size]).GroupBy(w => w).OrderByDescending(x => x.Count()).FirstOrDefault();
            byte width = wide == null ? (byte)16 : wide.Key;
            using (var p = new Pen(lines))
                foreach (var c in need)
                {
                    var rows = p.Draw((char)c);
                    if (rows == null || n >= 65535) continue;
                    var g = new byte[size]; g[0] = width;
                    for (int y = 0; y < lines; y++) for (int b = 0; b < Math.Min(2, stride); b++) g[1 + y * stride + b] = rows[2 * y + b];
                    add.Write(g, 0, size);
                    BitConverter.GetBytes((ushort)++n).CopyTo(o, Table + 2 * c);
                }
            BitConverter.GetBytes(n).CopyTo(o, 20);
            int end = Glyphs + count * size;
            return o.Take(end).Concat(add.ToArray()).Concat(o.Skip(end)).ToArray();
        }

        class Pen : IDisposable                                   // 16 点宋体，不抗锯齿：系统会用字体自带的点阵
        {
            [DllImport("gdi32")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
            [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern IntPtr CreateFontW(int h, int w, int e, int o, int weight, uint i, uint u, uint s, uint charset, uint op, uint cp, uint quality, uint pitch, string face);
            [DllImport("gdi32")] static extern IntPtr CreateDIBSection(IntPtr dc, byte[] info, uint usage, out IntPtr bits, IntPtr section, uint offset);
            [DllImport("gdi32")] static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
            [DllImport("gdi32")] static extern bool DeleteObject(IntPtr o);
            [DllImport("gdi32")] static extern bool DeleteDC(IntPtr dc);
            [DllImport("gdi32")] static extern uint SetTextColor(IntPtr dc, uint c);
            [DllImport("gdi32")] static extern uint SetBkColor(IntPtr dc, uint c);
            [DllImport("gdi32")] static extern bool GdiFlush();
            [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern bool TextOutW(IntPtr dc, int x, int y, string s, int n);
            [DllImport("gdi32", CharSet = CharSet.Unicode)] static extern uint GetGlyphIndicesW(IntPtr dc, string s, int n, ushort[] o, uint flags);
            readonly IntPtr dc, font, bmp, bits, oldFont, oldBmp; readonly int lines;
            public Pen(int lines)
            {
                this.lines = lines;
                dc = CreateCompatibleDC(IntPtr.Zero);
                font = CreateFontW(-16, 0, 0, 0, 400, 0, 0, 0, 134, 0, 0, 3, 0, "SimSun");
                var h = new byte[48];                             // BITMAPINFO：32 点宽、从上往下、1 位色，黑底白字
                BitConverter.GetBytes(40).CopyTo(h, 0); BitConverter.GetBytes(32).CopyTo(h, 4); BitConverter.GetBytes(-lines).CopyTo(h, 8); h[12] = 1; h[14] = 1; h[44] = h[45] = h[46] = 255;
                bmp = CreateDIBSection(dc, h, 0, out bits, IntPtr.Zero, 0);
                oldFont = SelectObject(dc, font); oldBmp = SelectObject(dc, bmp);
                SetTextColor(dc, 0xffffff); SetBkColor(dc, 0);
            }
            public byte[] Draw(char c)
            {
                var gi = new ushort[1];
                GetGlyphIndicesW(dc, c.ToString(), 1, gi, 1);
                if (gi[0] == 0xffff) return null;                 // 这个字体里也没有
                Marshal.Copy(new byte[4 * lines], 0, bits, 4 * lines);
                TextOutW(dc, 0, 0, c.ToString(), 1); GdiFlush();
                var r = new byte[4 * lines]; Marshal.Copy(bits, r, 0, r.Length);
                var o = new byte[2 * lines];
                for (int y = 0; y < lines; y++) { o[2 * y] = r[4 * y]; o[2 * y + 1] = r[4 * y + 1]; }
                return o.Any(b => b != 0) ? o : null;
            }
            public void Dispose() { SelectObject(dc, oldFont); SelectObject(dc, oldBmp); DeleteObject(font); DeleteObject(bmp); DeleteDC(dc); }
        }
    }
}
