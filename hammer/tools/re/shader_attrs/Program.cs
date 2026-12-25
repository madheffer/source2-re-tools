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
            foreach (var prog0 in new[] { c0.Pixel, c0.Vertex, c0.PixelShaderRenderState })
            {
                if (prog0 == null) continue;
                foreach (var id in prog0.StaticComboEntries.Keys)
                    foreach (var a in prog0.GetStaticCombo(id).Attributes)
                        if (a.VfxType.ToString() is "Bool" or "Int") wantSet.Add(a.Name0);
            }
        }
}
// and the texture attribute IMaterial2::GetTextureAttribute (vf 0x80, materialsystem2 0x18000c0b0) is asked for by the
// preview's size (vf 0xa8 0x18000b660): "@" and the texture variable it names
wantSet.Add("RepresentativeTexture");
string[] want = [.. wantSet];
Console.WriteLine("A\t" + string.Join("\t", want));
var seen = new HashSet<string>();
List<string> links0 = null;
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
            // MODES: the ToolsWireframe, ToolsShadingComplexity and Depth modes' program ("" = the shader's own S_MODE_ combo or itself;
            // no line = no such mode, CMaterial2::GetMode gives null)
            if (c.Features?.FeaturesHeader is { } fh)
                foreach (var m in fh.Modes)
                    if (m.Name is "ToolsWireframe" or "ToolsShadingComplexity" or "Depth") Console.WriteLine($"M\t{name}\t{m.Shader}\t{m.StaticConfig}\t{m.Name}");
            // the features' ranges in the shader's order and their own rules (materialsystem2 0x180014330, then 0x180014800 ->
            // 0x1800a5bd0): method; the rule's set; each condition's set / combo index / value (-1: any nonzero); threshold
            if (c.Features is { } fp)
                Console.WriteLine($"X\t{name}\t{string.Join(",", fp.StaticComboArray.Select(x => $"{x.Name}:{x.RangeMin}:{x.RangeMax}"))}\t{string.Join("|", fp.StaticComboRules.Select(Rule))}");
            links0 = Links(name, c);
            DrawState(name, c, links0);
            // the pixel program, then the vertex program (its lines start with "V"): materialsystem2 0x18000fa90 gives the
            // material the attributes of every stage, and the vertex programs hold the VertexPaintUI ones (PAINT.md §2.2)
            // and the render state program ("S"), which alone declares csgo_complex's overlay. The stages it walks, in the
            // order of its name table 0x180148f48: vs, ps, gs, cs, psrs, rtx, ms, each writing over the one before; gs / cs /
            // rtx declare nothing of use (LPV debug, BindlessResources, RayTypeCount) and no shipped shader has an ms
            foreach (var (prog, stage) in new[] { (c.Pixel, ""), (c.Vertex, "V"), (c.PixelShaderRenderState, "S") })
            {
            if (prog == null) continue;
            var rows = new List<string>();
            foreach (var id in prog.StaticComboEntries.Keys)
            {
                var sc = prog.GetStaticCombo(id);
                var vals = want.Select(w => sc.Attributes.FirstOrDefault(a => string.Equals(a.Name0, w, StringComparison.OrdinalIgnoreCase)))
                    .Select(a => a == null ? "-" : a.VfxType.ToString() == "Sampler2D" ? "@" + prog.VariableDescriptions[int.Parse(Last(a))].Name : a.DynExpLen > 0 ? "=" + Expr(a.DynExpression, prog, c) : Last(a)).ToArray();
                if (vals.All(v => v == "-")) { rows.Add(null); continue; }
                var combo = new List<long>();
                long rest = id;
                foreach (var cb in prog.StaticComboArray) { var n = cb.RangeMax - cb.RangeMin + 1; combo.Add(rest % n + cb.RangeMin); rest /= n; }
                rows.Add($"{stage}R\t{name}\t{string.Join(",", combo)}\t{string.Join("\t", vals)}");
            }
            if (rows.All(r => r == null)) continue;
            Console.WriteLine($"{stage}C\t{name}\t{string.Join(",", prog.StaticComboArray.Select(x => x.Name))}");
            // StaticCombo( S_X, F_X ): the combo is the material's feature (the reconstructed .vfx's lines)
            var links = links0;
            // the defaults of the parameters the expressions read (a vmat_c leaves out what it does not set)
            var exprs = string.Join(" ", rows.Where(r => r != null).SelectMany(r => r.Split('\t')).Where(v => v.StartsWith('=')).Distinct());
            foreach (var v in prog.VariableDescriptions.Where(v => v.Name.StartsWith("g_") && System.Text.RegularExpressions.Regex.IsMatch(exprs, $@"\b{v.Name}\b")).DistinctBy(v => v.Name))
                Console.WriteLine($"D\t{name}\t{v.Name}\t{string.Join(",", v.VfxType.ToString().StartsWith("Float") ? v.FloatDefs.Select(x => x.ToString(System.Globalization.CultureInfo.InvariantCulture)) : v.IntDefs.Select(x => x.ToString()))}\t{v.VfxType}");
            Console.WriteLine($"{stage}F\t{name}\t{string.Join(",", links)}");
            // a combo declaring none of the wanted attributes still counts (all "-")
            var k = 0;
            foreach (var id in prog.StaticComboEntries.Keys)
            {
                var r = rows[k++];
                if (r != null) { Console.WriteLine(r); continue; }
                var combo = new List<long>();
                long rest = id;
                foreach (var cb in prog.StaticComboArray) { var n = cb.RangeMax - cb.RangeMin + 1; combo.Add(rest % n + cb.RangeMin); rest /= n; }
                Console.WriteLine($"{stage}R\t{name}\t{string.Join(",", combo)}\t{string.Join("\t", want.Select(_ => "-"))}");
            }
            }
        }
}

// The draw state of the forward programs ("BC", "BF", "BR" lines as the attributes'; columns: compress.mjs STATE): per static
// combo without an S_MODE_ (but Tools Visualization, whose views draw the material itself), of the program that holds it (the render state program, else the pixel program). materialsystem2
// fills it as here: the default 0x18000a250 (blending off, SrcAlpha / InvSrcAlpha, depth test and write, LessEqual), the raw blocks
// the combo stores, then its render state variables (0x18002eb70 -> 0x1800c3a60, 0x1800c3590). Of dynamic combo 0: the others
// belong to the engine's own layers.
static void DrawState(string name, ShaderCollection c, List<string> links)
{
    var prog = c.PixelShaderRenderState ?? c.Pixel;
    if (prog == null || prog.StaticComboEntries.Count == 0) return;
    Console.WriteLine($"BC\t{name}\t{string.Join(",", prog.StaticComboArray.Select(x => x.Name))}");
    Console.WriteLine($"BF\t{name}\t{string.Join(",", links)}");
    foreach (var id in prog.StaticComboEntries.Keys)
    {
        var combo = new List<long>();
        long rest = id;
        foreach (var cb in prog.StaticComboArray) { var n = cb.RangeMax - cb.RangeMin + 1; combo.Add(rest % n + cb.RangeMin); rest /= n; }
        if (prog.StaticComboArray.Where((cb, i) => cb.Name.StartsWith("S_MODE_") && cb.Name != "S_MODE_TOOLS_VIS" && combo[i] != 0).Any()) continue;
        var sc = prog.GetStaticCombo(id);
        string[] s = ["0", "4", "5", "0", "4", "5", "1", "1", "3", "0", "15"];
        dynamic d = sc.DynamicCombos.FirstOrDefault(x => x.DynamicComboId == 0) ?? sc.DynamicCombos.First();
        if (d.GetType().GetProperty("BlendStateDesc")?.GetValue(d) is { } b)
        {
            (string, int)[] raw = [("SrcBlend", 4), ("DestBlend", 4), ("BlendOp", 3), ("SrcBlendAlpha", 4), ("DestBlendAlpha", 4)];
            s[0] = (Word(b, "BlendEnable") & 1).ToString();
            for (var i = 0; i < raw.Length; i++) s[i + 1] = (Word(b, raw[i].Item1) & (1u << raw[i].Item2) - 1).ToString();
            s[9] = (bool)Member(b, "AlphaToCoverageEnable") ? "1" : "0";
            s[10] = (Word(b, "RenderTargetWriteMask") & 15).ToString();
        }
        if (d.GetType().GetProperty("DepthStencilStateDesc")?.GetValue(d) is { } z)
        {
            s[6] = (bool)Member(z, "DepthTestEnable") ? "1" : "0";
            s[7] = (bool)Member(z, "DepthWriteEnable") ? "1" : "0";
            s[8] = Convert.ToInt64(Member(z, "DepthFunc")).ToString();
        }
        string[] vars = ["BlendEnable", "SrcBlend", "DstBlend", "BlendOp", "SrcBlendAlpha", "DstBlendAlpha", "DepthEnable", "DepthWriteEnable", "DepthFunc", "AlphaToCoverageEnable", "ColorWriteEnable"];
        foreach (var f in sc.DynamicComboVariables[0].Fields)
        {
            var v = prog.VariableDescriptions[f.VariableIndex];
            var i = Array.IndexOf(vars, v.Name);
            if (v.Name is "BlendEnable0" or "SrcBlend0" or "DstBlend0" or "BlendOp0") throw new Exception($"{name}: {v.Name} in the forward state");
            if (v.Name == "ColorWriteEnable0") i = 10; // target 0 is the only one the forward layer has
            if (i >= 0) s[i] = v.HasDynamicExpression ? "=" + Expr(v.DynExp, prog, c) : v.IntDefs[0].ToString();
        }
        Console.WriteLine($"BR\t{name}\t{string.Join(",", combo)}\t{string.Join("\t", s)}");
    }
}

static object Member(object o, string name) => o.GetType().GetProperty(name)?.GetValue(o) ?? o.GetType().GetField(name)?.GetValue(o) ?? throw new Exception($"no {name}");
// a value per render target, packed in one word: target 0 is the lowest bits
static uint Word(object o, string name)
{
    var v = Member(o, name);
    return Convert.ToUInt32(v.GetType().GetFields(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).First().GetValue(v));
}

static string Rule(VfxRule r)
{
    var n = r.ExtraRuleData.Length > 1 ? r.ExtraRuleData[1] : 0;
    return $"{(int)r.Rule};{(int)r.RuleType};{string.Join(",", r.ConditionalTypes.Take(n).Select(t => (int)t))};{string.Join(",", r.Indices.Take(n))};{string.Join(",", r.Values.Take(n))};{(r.ExtraRuleData.Length > 0 ? r.ExtraRuleData[0] : 0)}";
}

static List<string> Links(string name, ShaderCollection c)
{
    var links = new List<string>();
    try
    {
        foreach (System.Text.RegularExpressions.Match m in System.Text.RegularExpressions.Regex.Matches(new ValveResourceFormat.IO.ShaderExtract(c).ToVFX(), @"StaticCombo\(\s*(S_\w+)\s*,\s*(F_\w+)\s*[,)]"))
            if (!links.Contains($"{m.Groups[1].Value}={m.Groups[2].Value}")) links.Add($"{m.Groups[1].Value}={m.Groups[2].Value}");
    }
    catch (DllNotFoundException) { throw; } // without spirv-cross every link would come out empty
    catch (Exception ex) { Console.Error.WriteLine($"{name}: {ex.Message}"); }
    return links;
}

static string Last(object a) => a.ToString().Trim().Split(' ', StringSplitOptions.RemoveEmptyEntries)[^1];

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
