// dotnet fsi texture_attrs.fsx <game dir> <out.tsv> [seconds]
// The texture attributes a material gets from its shader (materialsystem2.dll 20261124 0x18000e82b: every attribute of
// the mode's static combo that names a variable puts that variable's texture into the table CMaterial2 +0x1f0, the one
// IMaterial2 vf 0x90 0x18000c1e0 lists): per pixel-program static combo of every CS2 shader, "@<variable>" per attribute,
// "-" where the combo has none. Same lines as Program.cs; compress.mjs makes web/src/data/shader_texture_attributes.json:
//   node compress.mjs out.tsv ../../../web/src/data/shader_texture_attributes.json
// It reads VRF from out/ (a build of shader_attrs.csproj). A run stops after `seconds` and the next one goes on behind the last shader; "V" lines name shaders whose vertex
// program has texture attributes too (csgo_projected_decals: the same ones as its pixel program).
#r "out/ValveResourceFormat.dll"
#r "out/ValvePak.dll"
#r "out/ValveKeyValue.dll"
#r "out/K4os.Compression.LZ4.dll"
#r "out/ZstdSharp.dll"
#r "out/System.IO.Hashing.dll"
open System
open System.IO
open System.Collections.Generic
open System.Text.RegularExpressions
open SteamDatabase.ValvePak
open ValveResourceFormat.CompiledShader

let args = fsi.CommandLineArgs |> Array.skip 1
let game, file = args.[0], args.[1]
let limit = if args.Length > 2 then float args.[2] else 1e9
let clock = Diagnostics.Stopwatch.StartNew()
let doneBefore = HashSet<string>(if File.Exists file then File.ReadLines file |> Seq.filter (fun l -> l.StartsWith "D\t") |> Seq.map (fun l -> l.Substring 2) else Seq.empty)
let seen = HashSet<string>()
let mutable left = 0

let varName (pr: VfxProgramData) (a: VfxShaderAttribute) =
    let i = int a.LinkedParameterIndex
    if i >= 0 && i < pr.VariableDescriptions.Length then "@" + pr.VariableDescriptions.[i].Name else "-"
let isTexture (a: VfxShaderAttribute) = a.VfxType.ToString().StartsWith "Sampler" && a.LinkedParameterIndex >= 0s

let shader (name: string) (c: ShaderCollection) =
    let lines = List<string>()
    if not (isNull c.Vertex) then
        for id in c.Vertex.StaticComboEntries.Keys do
            for a in c.Vertex.GetStaticCombo(id).Attributes do
                if isTexture a then lines.Add(sprintf "V\t%s\t%s\t%s" name a.Name0 (varName c.Vertex a))
    let pr = c.Pixel
    if not (isNull pr) then
        let combos = pr.StaticComboArray
        let rows = List<string * Dictionary<string, string>>()
        for id in pr.StaticComboEntries.Keys do
            let v = Dictionary<string, string>()
            for a in pr.GetStaticCombo(id).Attributes do
                if isTexture a then v.[a.Name0] <- varName pr a
            let mutable rest = id
            let at = [ for cb in combos do
                         let n = int64 (cb.RangeMax - cb.RangeMin + 1)
                         yield string (rest % n + int64 cb.RangeMin)
                         rest <- rest / n ]
            rows.Add(String.Join(",", at), v)
        let names = rows |> Seq.collect (fun (_, v) -> Seq.cast<string> v.Keys) |> Seq.distinct |> Seq.sort |> Seq.toList
        if not names.IsEmpty then
            lines.Add(sprintf "C\t%s\t%s" name (String.Join(",", combos |> Seq.map (fun x -> x.Name))))
            let vfx = (new ValveResourceFormat.IO.ShaderExtract(c)).ToVFX()
            let links = [ for m in Regex.Matches(vfx, @"StaticCombo\(\s*(S_\w+)\s*,\s*(F_\w+)\s*[,)]") -> m.Groups.[1].Value + "=" + m.Groups.[2].Value ] |> List.distinct
            lines.Add(sprintf "F\t%s\t%s" name (String.Join(",", links)))
            for (combo, v) in rows do
                lines.Add(sprintf "T\t%s\t%s\t%s" name combo (String.Join("\t", names |> List.map (fun n -> n + "=" + (match v.TryGetValue n with | true, x -> x | _ -> "-")))))
    lines.Add("D\t" + name)
    File.AppendAllLines(file, lines)

for md in [ "csgo"; "core" ] do
    use p = new Package()
    p.Read(Path.Combine(game, md, "shaders_vulkan_dir.vpk"))
    for kv in p.Entries do
        for e in kv.Value do
            let full = e.GetFullPath().Replace("\\", "/")
            if full.EndsWith "_features.vcs" then
                let n = Path.GetFileName full
                let name = n.Substring(0, n.IndexOf "_vulkan")
                if seen.Add name && not (doneBefore.Contains name) then
                    if clock.Elapsed.TotalSeconds > limit then left <- left + 1
                    else
                        use c = ShaderCollection.GetShaderCollection(full, p)
                        shader name c
printfn "%d shaders left" left
