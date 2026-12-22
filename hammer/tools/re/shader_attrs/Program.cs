// shader_attrs <game dir> > attrs.tsv
// The attributes IMaterial2::GetBool/IntAttribute answers from a material's shader (scenesystem 0x1800d40f0,
// meshsystem 0x180027160; docs/re/WIRE_OVERLAY.md §2): per pixel-program static combo of every CS2 shader
// (game/csgo, then game/core for the names csgo does not have, the engine's search order), the value of each
// wanted attribute, "-" where the combo declares none. Lines: "C\t<shader>\t<combo names>" once per shader, then
// "R\t<shader>\t<combo values>\t<value per wanted attribute>". compress.mjs turns it into the browser's table.
using SteamDatabase.ValvePak;
using ValveResourceFormat.CompiledShader;

// every Bool / Int attribute any shader declares: IMaterial2 GetBoolAttribute / GetIntAttribute (vf 0x48 / 0x50, the
// int table +0x180 then its parent chain) can be asked for any name (the smart prop MaterialAttributes filter takes
// names from the .vsmart, docs/re/SMART_PROPS_HAMMER.md §4.7)
var wantSet = new SortedSet<string>(StringComparer.OrdinalIgnoreCase);
foreach (var mod in new[] { "csgo", "core" })
{
    using var p0 = new Package();
    p0.Read(Path.Combine(args[0], mod, "shaders_vulkan_dir.vpk"));
    foreach (var (_, dirs) in p0.Entries)
        foreach (var e in dirs)
        {
            var full = e.GetFullPath().Replace("\\", "/");
            if (!full.EndsWith("_features.vcs")) continue;
            using var c0 = ShaderCollection.GetShaderCollection(full, p0);
            if (c0.Pixel == null) continue;
            foreach (var id in c0.Pixel.StaticComboEntries.Keys)
                foreach (var a in c0.Pixel.GetStaticCombo(id).Attributes)
                    if (a.VfxType.ToString() is "Bool" or "Int") wantSet.Add(a.Name0);
        }
}
string[] want = [.. wantSet];
Console.WriteLine("A\t" + string.Join("\t", want));
var seen = new HashSet<string>();
foreach (var mod in new[] { "csgo", "core" })
{
    using var p = new Package();
    p.Read(Path.Combine(args[0], mod, "shaders_vulkan_dir.vpk"));
    foreach (var (_, dirs) in p.Entries)
        foreach (var e in dirs)
        {
            var full = e.GetFullPath().Replace("\\", "/");
            if (!full.EndsWith("_features.vcs")) continue;
            var name = Path.GetFileName(full);
            name = name[..name.IndexOf("_vulkan")];
            if (!seen.Add(name)) continue;
            using var c = ShaderCollection.GetShaderCollection(full, p);
            // MODES: the ToolsWireframe mode's program ("" = the shader's own S_MODE_TOOLS_WIREFRAME combo or itself;
            // no line = no such mode, CMaterial2::GetMode gives null)
            if (c.Features?.FeaturesHeader is { } fh)
                foreach (var m in fh.Modes)
                    if (m.Name == "ToolsWireframe") Console.WriteLine($"M\t{name}\t{m.Shader}\t{m.StaticConfig}");
            var prog = c.Pixel;
            if (prog == null) continue;
            var rows = new List<string>();
            foreach (var id in prog.StaticComboEntries.Keys)
            {
                var sc = prog.GetStaticCombo(id);
                var vals = want.Select(w => sc.Attributes.FirstOrDefault(a => string.Equals(a.Name0, w, StringComparison.OrdinalIgnoreCase)))
                    .Select(a => a == null ? "-" : a.DynExpLen > 0 ? "=" + Expr(a.DynExpression, prog, c) : a.ToString().Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries)[^1]).ToArray();
                if (vals.All(v => v == "-")) { rows.Add(null); continue; }
                var combo = new List<long>();
                long rest = id;
                foreach (var cb in prog.StaticComboArray) { var n = cb.RangeMax - cb.RangeMin + 1; combo.Add(rest % n + cb.RangeMin); rest /= n; }
                rows.Add($"R\t{name}\t{string.Join(",", combo)}\t{string.Join("\t", vals)}");
            }
            if (rows.All(r => r == null)) continue;
            Console.WriteLine($"C\t{name}\t{string.Join(",", prog.StaticComboArray.Select(x => x.Name))}");
            // StaticCombo( S_X, F_X ): the combo is the material's feature (the reconstructed .vfx's lines)
            var links = new List<string>();
            try
            {
                foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(new ValveResourceFormat.IO.ShaderExtract(c).ToVFX(), @"StaticCombo\(\s*(S_\w+)\s*,\s*(F_\w+)\s*[,)]"))
                    if (!links.Contains($"{m.Groups[1].Value}={m.Groups[2].Value}")) links.Add($"{m.Groups[1].Value}={m.Groups[2].Value}");
            }
            catch (Exception ex) { Console.Error.WriteLine($"{name}: {ex.Message}"); }
            Console.WriteLine($"F\t{name}\t{string.Join(",", links)}");
            // a combo declaring none of the wanted attributes still counts (all "-")
            var k = 0;
            foreach (var id in prog.StaticComboEntries.Keys)
            {
                var r = rows[k++];
                if (r != null) { Console.WriteLine(r); continue; }
                var combo = new List<long>();
                long rest = id;
                foreach (var cb in prog.StaticComboArray) { var n = cb.RangeMax - cb.RangeMin + 1; combo.Add(rest % n + cb.RangeMin); rest /= n; }
                Console.WriteLine($"R\t{name}\t{string.Join(",", combo)}\t{string.Join("\t", want.Select(_ => "-"))}");
            }
        }
}

// a dynamic attribute's expression as VfxEval text over the material's features (F_ names)
static string Expr(byte[] code, VfxProgramData prog, ShaderCollection c)
{
    try
    {
        return new ValveResourceFormat.Serialization.VfxEval.VfxEval(code, prog.VariableDescriptions.Select(x => x.Name).ToList(), true,
            c.Features?.StaticComboArray.Select(x => x.Name).ToList() ?? [], null!).DynamicExpressionResult.Replace("\t", " ").Replace("\r", " ").Replace("\n", " ");
    }
    catch (Exception ex) { return "error " + ex.Message; }
}
