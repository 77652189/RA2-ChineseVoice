// 在线更新（做法和清单格式沿用红警3 配音安装器）
// 托管处：<update_url> = manifest.json，同目录下是扁平命名的补丁文件（GitHub Release 附件）。
// manifest.json = { "patches": [ { build, version, base, notes, files: [ { kind, path, size, sha256 } ] } ], "mirrors": [ URL 前缀 ] }
// 补丁对它的 base（完整安装包）是累积的；下载到 files\updates\<build>\，叠在包里的内容上，再按已装的内容重装一遍。
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;

namespace CNVoice
{
    class PatchFile { public string Kind, Path, Sha256; public long Size; }
    class Patch
    {
        public string Build, Version, Base, Notes;
        public List<PatchFile> Files = new List<PatchFile>();
        public long Size { get { return Files.Sum(f => f.Size); } }

        public static Patch From(Dictionary<string, object> p)
        {
            var o = new Patch { Build = (string)p["build"], Version = (string)p["version"], Base = (string)p["base"], Notes = Convert.ToString(p["notes"]) };
            foreach (Dictionary<string, object> f in (System.Collections.IEnumerable)p["files"])
                o.Files.Add(new PatchFile { Kind = (string)f["kind"], Path = (string)f["path"], Size = Convert.ToInt64(f["size"]), Sha256 = (string)f["sha256"] });
            foreach (var n in o.Files.Select(f => f.Path).Concat(new[] { o.Build }))          // 清单来自网络：只认普通文件名
                if (n.Length == 0 || n.StartsWith(".") || n.IndexOfAny(Path_.Bad) >= 0) throw new Exception("更新清单里的文件名不对：" + n);
            return o;
        }
        static class Path_ { public static readonly char[] Bad = System.IO.Path.GetInvalidFileNameChars(); }
    }

    class Updates
    {
        const string Current = "current.json";
        readonly string cache, version;
        public readonly string Build, Base, Url;                  // 安装包自己的
        List<string> mirrors;
        public Patch Applied;                                     // 已经叠在安装包上的补丁，没有就是 null

        public Updates(string files, Dictionary<string, object> pkg)
        {
            cache = Path.Combine(files, "updates");
            version = Convert.ToString(pkg["version"]);
            Build = Get(pkg, "build"); Base = Get(pkg, "base"); Url = Get(pkg, "update_url");
            if (Base == "") Base = Build;
            mirrors = List(pkg, "update_mirrors");
            var cur = Path.Combine(cache, Current);
            if (!File.Exists(cur)) return;
            try
            {
                var p = Patch.From((Dictionary<string, object>)new JavaScriptSerializer().DeserializeObject(File.ReadAllText(cur, Encoding.UTF8)));
                if (p.Base == Base && p.Files.All(f => File.Exists(Local(p, f)) && new FileInfo(Local(p, f)).Length == f.Size)) Applied = p;
            }
            catch { }
        }
        static string Get(Dictionary<string, object> d, string k) { object v; return d.TryGetValue(k, out v) ? Convert.ToString(v) : ""; }
        static List<string> List(Dictionary<string, object> d, string k)
        {
            object v; return d.TryGetValue(k, out v) && v is System.Collections.IEnumerable && !(v is string) ? ((System.Collections.IEnumerable)v).Cast<object>().Select(Convert.ToString).ToList() : new List<string>();
        }

        string Local(Patch p, PatchFile f) { return Path.Combine(cache, p.Build, f.Path); }
        /// 补丁里某一种内容的本地文件（voice / movie / ra2.csf ……），没有就 null
        public string Overlay(string kind) { var f = Applied == null ? null : Applied.Files.FirstOrDefault(x => x.Kind == kind); return f == null ? null : Local(Applied, f); }
        public string NowVersion { get { return Applied != null ? Applied.Version : version; } }
        public string NowBuild { get { return Applied != null ? Applied.Build : Build; } }

        /// 连不上就早点放弃（默认要等 100 秒），下载中途卡住 30 秒也算失败
        HttpWebRequest Request(string url)
        {
            var req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "RA2-CNVoice-Installer/" + version;
            req.Timeout = 15000; req.ReadWriteTimeout = 30000;
            return req;
        }
        IEnumerable<string> Candidates(string url) { yield return url; foreach (var m in mirrors) yield return m + url; }

        /// 读清单，返回这个安装包能用的最新补丁；没有更新的就 null
        public Patch Check()
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            Exception last = null;
            foreach (var u in Candidates(Url).ToList())
                try
                {
                    string json;
                    using (var resp = Request(u).GetResponse()) using (var rd = new StreamReader(resp.GetResponseStream(), Encoding.UTF8)) json = rd.ReadToEnd();
                    var m = (Dictionary<string, object>)new JavaScriptSerializer().DeserializeObject(json);
                    var list = ((System.Collections.IEnumerable)m["patches"]).Cast<Dictionary<string, object>>().Select(Patch.From).ToList();
                    if (m.ContainsKey("mirrors")) mirrors = List(m, "mirrors");
                    return list.Where(p => p.Base == Base && string.CompareOrdinal(p.Build, NowBuild) > 0).OrderBy(p => p.Build, StringComparer.Ordinal).LastOrDefault();
                }
                catch (Exception e) { last = e; }
            throw last ?? new Exception("没有可用的更新地址");
        }

        static string Sha256(string path)
        {
            using (var s = File.OpenRead(path)) using (var h = System.Security.Cryptography.SHA256.Create())
                return BitConverter.ToString(h.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
        }

        /// 下载整份补丁并设为当前内容。全部校验通过之后才写 current.json，中途断开不影响已有的
        public void Download(Patch p, Action<double> progress)
        {
            long done = 0;
            foreach (var f in p.Files) Fetch(p, f, n => { done += n; progress(Math.Max(0, Math.Min(1, (double)done / Math.Max(1, p.Size)))); });
            var cur = Path.Combine(cache, Current);
            var json = new JavaScriptSerializer().Serialize(new { build = p.Build, version = p.Version, @base = p.Base, notes = p.Notes, files = p.Files.Select(f => new { kind = f.Kind, path = f.Path, size = f.Size, sha256 = f.Sha256 }).ToArray() });
            Directory.CreateDirectory(cache);
            File.WriteAllText(cur + ".tmp", json, new UTF8Encoding(false));
            if (File.Exists(cur)) File.Delete(cur);
            File.Move(cur + ".tmp", cur);
            var before = Applied; Applied = p;
            if (before != null && before.Build != p.Build) try { Directory.Delete(Path.Combine(cache, before.Build), true); } catch { }
        }

        void Fetch(Patch p, PatchFile f, Action<long> progress)
        {
            var local = Local(p, f);
            if (File.Exists(local) && Sha256(local) == f.Sha256) { progress(f.Size); return; }
            Directory.CreateDirectory(Path.GetDirectoryName(local));
            // 补丁是累积的：没变的文件在上一份补丁里已经下载过，文件名带 build 所以按大小和校验值认
            foreach (var old in Directory.GetFiles(cache, "*", SearchOption.AllDirectories))
                if (!string.Equals(old, local, StringComparison.OrdinalIgnoreCase) && new FileInfo(old).Length == f.Size && Sha256(old) == f.Sha256) { File.Copy(old, local, true); progress(f.Size); return; }
            var tmp = local + ".part";
            if (File.Exists(tmp) && new FileInfo(tmp).Length > f.Size) File.Delete(tmp);
            bool ok = File.Exists(tmp) && new FileInfo(tmp).Length == f.Size;
            if (ok) progress(f.Size);
            Exception last = null;
            var root = Url.Substring(0, Url.LastIndexOf('/') + 1);
            // 断点续传：.part 用 Range 接着下；服务器回 200 而不是 206 就从头下
            foreach (var url in ok ? new List<string>() : Candidates(root + f.Path).ToList())
            {
                long counted = 0;                                 // 这一次报给进度条的字节数，失败时退回
                try
                {
                    long have = File.Exists(tmp) ? new FileInfo(tmp).Length : 0;
                    var req = Request(url);
                    if (have > 0) req.AddRange(have);
                    using (var resp = (HttpWebResponse)req.GetResponse())
                    {
                        bool part = resp.StatusCode == HttpStatusCode.PartialContent;
                        var range = resp.Headers["Content-Range"];
                        bool append = have > 0 && part && range != null && range.StartsWith("bytes " + have + "-");
                        if (have > 0 && part && !append) throw new Exception("服务器返回的续传位置不对：" + range);
                        if (append) { progress(have); counted += have; }
                        using (var src = resp.GetResponseStream()) using (var dst = new FileStream(tmp, append ? FileMode.Append : FileMode.Create))
                        {
                            var buf = new byte[1 << 16]; int n;
                            while ((n = src.Read(buf, 0, buf.Length)) > 0) { dst.Write(buf, 0, n); counted += n; progress(n); }
                        }
                    }
                    if (new FileInfo(tmp).Length != f.Size) throw new Exception("下载不完整");
                    ok = true;
                    break;
                }
                catch (Exception e) { last = e; progress(-counted); }     // .part 留着，下次接着下
            }
            if (!ok) throw new Exception("下载失败：" + f.Path + "（" + (last == null ? "" : last.Message) + "）");
            if (Sha256(tmp) != f.Sha256) { File.Delete(tmp); throw new Exception("下载的文件校验失败：" + f.Path + "，请稍后重试。"); }
            if (File.Exists(local)) File.Delete(local);
            File.Move(tmp, local);
        }
    }
}
