// tools_vis <game dir> ids <shader> ... > ids.tsv      "<shader>\t<stage>\t<static combo ids>" of the vertex, pixel and render state programs
// tools_vis <game dir> programs <requests.tsv> <out dir>
// Requests are "<shader>\t<v|p>\t<static id>\t<dynamic id>"; each answer is a line of <out dir>/index.tsv, the request with the
// number of its program (-1: the shader has none), and the program once as <n>.spv, with the names SPIRV-Cross's text has for its
// _Globals_ members and vertex inputs in <n>.txt. Input of compare.mjs (docs/re/TOOLS_VIS.md "Lit views").
using SteamDatabase.ValvePak;
using ValveResourceFormat.CompiledShader;
using System.Text.RegularExpressions;

var game = args[0];
var paks = new[] { "csgo", "core" }.Select(m => { var p = new Package(); p.Read(Path.Combine(game, m, "shaders_vulkan_dir.vpk")); return p; }).ToArray();
ShaderCollection Open(string name)
{
    foreach (var p in paks)
        foreach (var (_, dirs) in p.Entries)
            foreach (var e in dirs)
            {
                var full = e.GetFullPath().Replace('\\', '/');
                if (Path.GetFileName(full).StartsWith(name + "_vulkan") && full.EndsWith("_features.vcs")) return ShaderCollection.GetShaderCollection(full, p);
            }
    throw new Exception("no shader " + name);
}
if (args[1] == "ids")
{
    foreach (var name in args.Skip(2))
    {
        using var c = Open(name);
        foreach (var (stage, prog) in new[] { ("v", c.Vertex), ("p", c.Pixel), ("s", c.PixelShaderRenderState) })
            if (prog != null) Console.WriteLine($"{name}\t{stage}\t{string.Join(",", prog.StaticComboEntries.Keys)}");
    }
    return;
}
var outDir = args[3];
Directory.CreateDirectory(outDir);
using var index = new StreamWriter(Path.Combine(outDir, "index.tsv"));
var made = new Dictionary<string, int>();
foreach (var g in File.ReadLines(args[2]).Select(l => l.Split('\t')).GroupBy(l => l[0]))
{
    using var c = Open(g.Key);
    foreach (var s in g.GroupBy(l => (l[1], long.Parse(l[2]))))
    {
        var prog = s.Key.Item1 == "v" ? c.Vertex : c.Pixel;
        var combo = prog.StaticComboEntries.ContainsKey(s.Key.Item2) ? prog.GetStaticCombo(s.Key.Item2) : null;
        foreach (var l in s)
        {
            var n = -1;
            var d = combo == null ? -1 : combo.GetDynamicComboIndex(long.Parse(l[3]));
            var i = d < 0 ? -1 : combo.DynamicCombos[d].ShaderFileId;
            if (i >= 0 && i < combo.ShaderFiles.Length && !combo.ShaderFiles[i].IsEmpty() && combo.ShaderFiles[i] is VfxShaderFileVulkan vk)
            {
                ShaderSpirvReflection.ReflectSpirv(vk, Vortice.SpirvCross.Backend.GLSL, out var glsl);
                var names = string.Join("\n", Regex.Matches(glsl, @"struct (\w+)\s*\{([^}]*)\};\s*(?:layout\([^)]*\)\s*uniform \1 _Globals_;)").SelectMany(m => Regex.Matches(m.Groups[2].Value, @"(\w+)(?:\[\d+\])*;").Select(x => "g\t" + x.Groups[1].Value))
                    .Concat(Regex.Matches(glsl, @"layout\(location = (\d+)\)[\w ]* in \w+ (\w+)").Select(m => $"i\t{m.Groups[1].Value}\t{m.Groups[2].Value}")));
                var key = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData([.. vk.Bytecode, .. System.Text.Encoding.UTF8.GetBytes(names)]));
                if (!made.TryGetValue(key, out n))
                {
                    made[key] = n = made.Count;
                    File.WriteAllBytes(Path.Combine(outDir, n + ".spv"), vk.Bytecode);
                    File.WriteAllText(Path.Combine(outDir, n + ".txt"), names);
                }
            }
            index.WriteLine($"{string.Join("\t", l)}\t{n}");
        }
    }
}
