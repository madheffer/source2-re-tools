// shader_interface <game dir> [shader ...]
// The Depth mode of every CS2 shader (its own combo, or a shader the MODES blocks name: csgo_depth_only, depth_only,
// depth_only_foliage): every vertex and pixel program that can be paired (the same value for each combo both have), and
// whether each pixel input has a vertex output of the same location and type. A pair without a match is printed; it is an
// error only for a shader with no geometry program between the two.
// 2026-12-23: 583 pairs, 18 without a match, all in shaders with a geometry program (SHADERS.md).
using SteamDatabase.ValvePak; using ValveResourceFormat.CompiledShader;
static Dictionary<int,string> Io(byte[] b, uint cls) {
  var w = new uint[b.Length / 4]; Buffer.BlockCopy(b, 0, w, 0, w.Length * 4);
  var loc = new Dictionary<uint, int>(); var ty = new Dictionary<uint, uint[]>(); var vars = new List<(uint id, uint t)>();
  for (int i = 5; i < w.Length;) { int n = (int)(w[i] >> 16); uint op = w[i] & 0xffff; if (n == 0) break;
    if (op == 71 && w[i + 2] == 30) loc[w[i + 1]] = (int)w[i + 3];
    if (op is 21 or 22 or 23 or 24 or 28 or 32) { var a = new uint[n]; Array.Copy(w, i, a, 0, n); a[0] = op; ty[w[i + 1]] = a; }
    if (op == 59 && w[i + 3] == cls) vars.Add((w[i + 2], w[i + 1]));
    i += n; }
  string T(uint t) => !ty.TryGetValue(t, out var a) ? "?" : a[0] switch { 21 => (a[3] == 1 ? "i" : "u"), 22 => "f", 23 => T(a[2]) + a[3], 24 => T(a[2]) + "x" + a[3], 28 => T(a[2]) + "[]", 32 => T(a[3]), _ => "?" };
  var r = new Dictionary<int,string>(); foreach (var (id, t) in vars) if (loc.TryGetValue(id, out var l)) r[l] = T(t); return r; }
long total = 0, badTotal = 0;
foreach (var mod in new[] { "csgo", "core" }) { using var pk = new Package(); pk.Read(Path.Combine(args[0], mod, "shaders_vulkan_dir.vpk"));
foreach (var (_, dirs) in pk.Entries) foreach (var e in dirs) { var full = e.GetFullPath().Replace("\\", "/"); if (!full.EndsWith("_features.vcs")) continue; var n = Path.GetFileName(full); n = n[..n.IndexOf("_vulkan")];
  if (args.Length > 1 && !args.Skip(1).Contains(n)) continue;
  using var c = ShaderCollection.GetShaderCollection(full, pk); var modes = c.Features.FeaturesHeader.Modes.Where(m => m.Name == "Depth" && string.IsNullOrEmpty(m.Shader)).Select(m => m.StaticConfig).Distinct().ToList();
  bool target = n is "csgo_depth_only" or "depth_only" or "depth_only_foliage"; if (modes.Count == 0 && !target) continue; if (c.Vertex == null || c.Pixel == null) { Console.WriteLine($"{mod} {n}: no {(c.Vertex == null ? "vertex" : "pixel")} program"); continue; }
  foreach (var mode in target && modes.Count == 0 ? new List<string> { "" } : modes) {
    List<(Dictionary<string,int> k, Dictionary<int,string> io)> Read(VfxProgramData p, uint cls) { var outl = new List<(Dictionary<string,int>, Dictionary<int,string>)>(); var seen = new Dictionary<string, int>();
      foreach (var id in p.StaticComboEntries.Keys) { var k = new Dictionary<string,int>(); long rest = id; foreach (var cb in p.StaticComboArray) { int m = cb.RangeMax - cb.RangeMin + 1; k[cb.Name] = (int)(rest % m) + cb.RangeMin; rest /= m; }
        if (mode != "" && k.TryGetValue(mode, out var on) && on != 1) continue;
        var sc = p.GetStaticCombo(id); var cache = new Dictionary<int, Dictionary<int,string>>();
        foreach (var d in sc.DynamicCombos) { if (d.ShaderFileId < 0 || d.ShaderFileId >= sc.ShaderFiles.Length) continue; if (sc.ShaderFiles[d.ShaderFileId] is not VfxShaderFileVulkan vk || vk.IsEmpty()) continue;
          if (!cache.TryGetValue(d.ShaderFileId, out var io)) cache[d.ShaderFileId] = io = Io(vk.Bytecode, cls);
          var kk = new Dictionary<string,int>(k); rest = d.DynamicComboId; foreach (var cb in p.DynamicComboArray) { int m = cb.RangeMax - cb.RangeMin + 1; kk[cb.Name] = (int)(rest % m) + cb.RangeMin; rest /= m; }
          outl.Add((kk, io)); } } return outl; }
    var vs = Read(c.Vertex, 3); var ps = Read(c.Pixel, 1);
    var shared = vs.Count > 0 && ps.Count > 0 ? vs[0].k.Keys.Intersect(ps[0].k.Keys).OrderBy(x => x).ToArray() : [];
    string Key(Dictionary<string,int> k) => string.Join(",", shared.Select(s => k[s])); string Sig(Dictionary<int,string> io) => string.Join(" ", io.OrderBy(x => x.Key).Select(x => x.Key + ":" + x.Value));
    var vg = vs.GroupBy(x => Key(x.k)).ToDictionary(g => g.Key, g => g.GroupBy(x => Sig(x.io)).Select(q => q.First()).ToList()); long pairs = 0, bad = 0, noVs = 0; var ex = new Dictionary<string,int>();
    foreach (var g in ps.GroupBy(x => Key(x.k))) { if (!vg.TryGetValue(g.Key, out var vl)) { noVs++; continue; } foreach (var p in g.GroupBy(x => Sig(x.io)).Select(q => q.First())) foreach (var v in vl) { pairs++; var miss = p.io.Where(i => !v.io.TryGetValue(i.Key, out var t) || t != i.Value).ToList(); if (miss.Count > 0) { bad++; var s = $"in {Sig(p.io)} | out {Sig(v.io)} | " + string.Join(" ", p.k.Where(x => x.Value != 0).Select(x => x.Key + "=" + x.Value)) + " || " + string.Join(" ", v.k.Where(x => x.Value != 0).Select(x => x.Key + "=" + x.Value)); ex[s] = 1; } } }
    total += pairs; badTotal += bad; Console.WriteLine($"{mod} {n} [{mode}] geometry={(c.Geometry==null?"none":"yes")}: vs {vs.Count} ps {ps.Count} programs, shared {shared.Length} combos, {pairs} interface pairs, {bad} without a match, {noVs} pixel keys without a vertex program"); foreach (var s in ex.Keys.Take(4)) Console.WriteLine("    " + s); } } }
Console.WriteLine($"total {total} pairs, {badTotal} without a match");
