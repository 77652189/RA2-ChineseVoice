// 各种版本的兼容：别的 mod、整合版、不同语言版，尽量装上能装的，对不上的保持原样并告诉玩家。
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace CNVoice
{
    // 游戏目录里不是我们装的 expand##.mix：编号大的优先（游戏从 99 往下加载，先找到的算数）
    class Foreign : IDisposable
    {
        public class Pack { public int No; public string Name; public Mix Mix; }
        public readonly List<Pack> Packs = new List<Pack>();
        public readonly string Mod;                               // 改了规则的大型 mod 的名字；没有就是 null
        readonly string voiceName;

        public Foreign(Game g, ICollection<string> ours)
        {
            voiceName = g.Yr ? "audiomd.mix" : "audio.mix";
            var re = new Regex(g.Yr ? @"^expandmd(\d\d)\.mix$" : @"^expand(\d\d)\.mix$", RegexOptions.IgnoreCase);
            foreach (var p in Directory.GetFiles(g.Dir, "expand*.mix"))
            {
                var n = Path.GetFileName(p); var m = re.Match(n);
                if (!m.Success || ours.Contains(n, StringComparer.OrdinalIgnoreCase)) continue;
                FileStream f = null;
                try { f = File.OpenRead(p); Packs.Add(new Pack { No = int.Parse(m.Groups[1].Value), Name = n, Mix = new Mix(f) }); }
                catch (UnauthorizedAccessException) { if (f != null) f.Dispose(); throw; }
                catch { if (f != null) f.Dispose(); }             // 加密或损坏的 mod 文件，读不了就当没有
            }
            Packs = Packs.OrderByDescending(p => p.No).ToList();
            var rules = g.Yr ? new[] { "rulesmd.ini", "artmd.ini" } : new[] { "rules.ini", "art.ini" };
            var loose = rules.FirstOrDefault(r => File.Exists(Path.Combine(g.Dir, r)));
            var pack = Packs.FirstOrDefault(p => p.No > 1 && rules.Any(p.Mix.Has));       // 01 是官方补丁
            if (g.Yr && Directory.GetFiles(g.Dir, "expandmo*.mix").Length > 0) Mod = "心灵终结";
            else if (loose != null) Mod = loose;
            else if (pack != null) Mod = pack.Name;
        }

        public Mix Voices(Pack p)                                 // 这个包自带的语音（直接放在里面，或套在 audiomd.mix 里）
        {
            try
            {
                if (p.Mix.Has("audio.idx") && p.Mix.Has("audio.bag")) return p.Mix;
                if (p.Mix.Has(voiceName)) { var s = p.Mix.Sub(voiceName); if (s.Has("audio.idx") && s.Has("audio.bag")) return s; }
            }
            catch { }
            return null;
        }
        public bool HasFile(uint id)
        {
            return Packs.Any(p => { if (p.Mix.Entries.ContainsKey(id)) return true; try { return p.Mix.Has(voiceName) && p.Mix.Sub(voiceName).Entries.ContainsKey(id); } catch { return false; } });
        }
        public void Dispose() { foreach (var p in Packs) p.Mix.F.Dispose(); }
    }

    // 文字表 csf：用我们的译文，玩家的版本多出来的条目原样保留（不然游戏里会显示 MISSING）
    static class Csf
    {
        static readonly Encoding L1 = Encoding.GetEncoding(28591);
        static Dictionary<string, byte[]> Items(byte[] d)
        {
            var o = new Dictionary<string, byte[]>(StringComparer.OrdinalIgnoreCase);
            if (d.Length < 24 || L1.GetString(d, 0, 4) != " FSC") return o;
            int p = 24;
            for (int n = BitConverter.ToInt32(d, 8); n > 0; n--)
            {
                int at = p, strings = BitConverter.ToInt32(d, p + 4), len = BitConverter.ToInt32(d, p + 8);
                if (L1.GetString(d, p, 4) != " LBL") throw new Exception("文字表损坏");
                var name = L1.GetString(d, p + 12, len);
                p += 12 + len;
                for (int i = 0; i < strings; i++)
                {
                    bool extra = L1.GetString(d, p, 4) == "WRTS";
                    p += 8 + 2 * BitConverter.ToInt32(d, p + 4);
                    if (extra) p += 4 + BitConverter.ToInt32(d, p);
                }
                var b = new byte[p - at]; Buffer.BlockCopy(d, at, b, 0, b.Length); o[name] = b;
            }
            return o;
        }
        public static byte[] AddMissing(byte[] ours, IEnumerable<byte[]> theirs)
        {
            var have = Items(ours); var add = new List<byte[]>(); int strings = 0;
            foreach (var t in theirs)
                try
                {
                    foreach (var e in Items(t)) if (!have.ContainsKey(e.Key)) { have[e.Key] = e.Value; add.Add(e.Value); strings += BitConverter.ToInt32(e.Value, 4); }
                }
                catch { }                                         // 读不懂的文字表不影响我们自己的
            if (add.Count == 0) return ours;
            var o = (byte[])ours.Clone();
            BitConverter.GetBytes(BitConverter.ToInt32(ours, 8) + add.Count).CopyTo(o, 8);
            BitConverter.GetBytes(BitConverter.ToInt32(ours, 12) + strings).CopyTo(o, 12);
            return o.Concat(add.SelectMany(x => x)).ToArray();
        }
        public static HashSet<char> Chars(byte[] d)               // 用到的汉字
        {
            var o = new HashSet<char>();
            foreach (var b in Items(d).Values)
            {
                int p = 12 + BitConverter.ToInt32(b, 8);
                if (BitConverter.ToInt32(b, 4) == 0) continue;
                for (int i = 0, n = BitConverter.ToInt32(b, p + 4); i < n; i++) { var c = (char)(ushort)~BitConverter.ToUInt16(b, p + 8 + 2 * i); if (c >= 0x4e00 && c < 0xa000) o.Add(c); }
            }
            return o;
        }
    }

    static class Folders
    {
        // 手动选的文件夹：本身、上一层、往下三层都看看，玩家选偏一点也能找到
        public static List<Game> Near(string dir)
        {
            dir = Path.GetFullPath(dir).TrimEnd('\\');
            var o = Mod.GamesIn(dir);
            if (o.Count > 0) return o;
            var level = new List<string> { dir };
            for (int depth = 0, seen = 0; depth < 3 && o.Count == 0; depth++)
            {
                var next = new List<string>();
                foreach (var d in level) { if ((seen += 1) > 3000) break; try { next.AddRange(Directory.GetDirectories(d)); } catch { } }
                foreach (var d in next) try { o.AddRange(Mod.GamesIn(d)); } catch { }
                level = next;
            }
            if (o.Count == 0) { var up = Path.GetDirectoryName(dir); if (up != null) o = Mod.GamesIn(up); }
            return o;
        }
        static string Memo(string files) { return Path.Combine(files, "folders.txt"); }
        public static List<string> Saved(string files) { try { return File.ReadAllLines(Memo(files), Encoding.UTF8).Where(Directory.Exists).ToList(); } catch { return new List<string>(); } }
        public static void Save(string files, IEnumerable<string> dirs) { try { File.WriteAllLines(Memo(files), Saved(files).Concat(dirs).Distinct(StringComparer.OrdinalIgnoreCase), Encoding.UTF8); } catch { } }
    }
}
