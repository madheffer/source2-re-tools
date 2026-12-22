// world_dump <map.vpk> [keys]: the drawn geometry of a map resourcecompiler built, as JSON lines, one per drawn mesh
// placement: {kind, model, material, tint, pos: [x, y, z, ...] in world space, nrm}. `keys`: prints the world node's KV3.
using System.Numerics;
using System.Text.Json;
using SteamDatabase.ValvePak;
using ValveResourceFormat;
using ValveResourceFormat.Blocks;
using ValveResourceFormat.ResourceTypes;
using ValveKeyValue;
using ValveResourceFormat.Serialization.KeyValues;

using var pak = new Package();
pak.Read(args[0]);
Resource? Read(string path)
{
    var e = pak.FindEntry(path);
    if (e == null) return null;
    pak.ReadEntry(e, out var b);
    var r = new Resource { FileName = path };
    r.Read(new MemoryStream(b));
    return r;
}
foreach (var e in pak.Entries["vwnod_c"])
{
    using var res = Read(e.GetFullPath())!;
    var data = ((WorldNode)res.DataBlock!).Data;
    if (args.Length > 1) { Console.WriteLine(res.DataBlock!.ToString()); continue; }
    foreach (var o in data.GetArray("m_sceneObjects"))
        Dump("object", o.GetStringProperty("m_renderableModel") is { Length: > 0 } m ? m : o.GetStringProperty("m_renderable"), Mat(o.GetArray("m_vTransform")), o.GetSubCollection("m_vTintColor")?.ToVector4() ?? Vector4.One, null);
    foreach (var o in data.GetArray("m_aggregateSceneObjects"))
    {
        var frags = o.GetArray("m_fragmentTransforms");
        var at = 0;
        foreach (var am in o.GetArray("m_aggregateMeshes"))
        {
            var has = am.GetBooleanProperty("m_bHasTransform");
            Dump("aggregate", o.GetStringProperty("m_renderableModel"), has ? Mat3x4(frags[at++]) : Matrix4x4.Identity, am.GetSubCollection("m_vTintColor")?.ToVector3() is { } t ? new Vector4(t, 255) : Vector4.One, am.GetInt32Property("m_nDrawCallIndex"));
        }
    }
}
static Matrix4x4 Mat(IReadOnlyList<KVObject> rows) => rows.Count >= 3 ? From([.. rows.SelectMany(r => { var v = r.ToVector4(); return new[] { v.X, v.Y, v.Z, v.W }; })]) : Matrix4x4.Identity;
static Matrix4x4 Mat3x4(KVObject o) => o.ToMatrix4x4();
// 3x4 row major, column vectors -> System.Numerics (row vectors)
static Matrix4x4 From(float[] m) => new(m[0], m[4], m[8], 0, m[1], m[5], m[9], 0, m[2], m[6], m[10], 0, m[3], m[7], m[11], 1);

void Dump(string kind, string model, Matrix4x4 xf, Vector4 tint, int? only)
{
    using var res = Read(model + "_c");
    if (res?.DataBlock is not Model md) { Console.WriteLine(JsonSerializer.Serialize(new { kind, model, missing = true, xf = xf.ToString() })); return; }
    var n = -1;
    foreach (var (mesh, _, _) in md.GetEmbeddedMeshesForLod(0).Select(x => (x.Item1, x.Item2, x.Item3)))
        foreach (var so in mesh.Data.GetArray("m_sceneObjects"))
            foreach (var dc in so.GetArray("m_drawCalls"))
            {
                n++;
                if (only != null && n != only) continue;
                // a draw's streams can sit in several vertex buffers (deformed meshes keep the positions apart)
                (VBIB.OnDiskBufferData, VBIB.RenderInputLayoutField) Stream(string sem) => dc.GetArray("m_vertexBuffers")
                    .Select(x => mesh.VBIB.VertexBuffers[x.GetInt32Property("m_hBuffer")])
                    .SelectMany(x => x.InputLayoutFields.Where(a => a.SemanticName.Equals(sem, StringComparison.OrdinalIgnoreCase)).Select(a => (x, a))).First();
                var (vb, f) = Stream("POSITION");
                var p = VBIB.GetVector3AttributeArray(vb, f);
                var (nb, nf) = Stream("NORMAL");
                var nr = nf.Format.ToString() == "R32G32B32_FLOAT" ? VBIB.GetVector3AttributeArray(nb, nf) : VBIB.GetNormalTangentArray(nb, nf).Normals;
                var ib = mesh.VBIB.IndexBuffers[dc.GetSubCollection("m_indexBuffer").GetInt32Property("m_hBuffer")];
                int first = dc.GetInt32Property("m_nStartIndex"), count = dc.GetInt32Property("m_nIndexCount"), bse = dc.GetInt32Property("m_nBaseVertex");
                var idx = GltfIdx(ib, first, count, bse).Distinct().ToArray();
                Matrix4x4.Invert(xf, out var inv);
                var nx = Matrix4x4.Transpose(inv);
                Console.WriteLine(JsonSerializer.Serialize(new
                {
                    kind, model, material = dc.GetStringProperty("m_material"), tint = new[] { tint.X, tint.Y, tint.Z }, tris = count / 3,
                    pos = idx.SelectMany(i => { var v = Vector3.Transform(p[i], xf); return new[] { v.X, v.Y, v.Z }; }),
                    nrm = idx.SelectMany(i => { var v = Vector3.Normalize(Vector3.TransformNormal(nr[i], nx)); return new[] { v.X, v.Y, v.Z }; }),
                }));
            }
}
static int[] GltfIdx(VBIB.OnDiskBufferData ib, int first, int count, int bse) => ib.ElementSizeInBytes == 2
    ? [.. Enumerable.Range(first, count).Select(i => BitConverter.ToUInt16(ib.Data, i * 2) + bse)]
    : [.. Enumerable.Range(first, count).Select(i => (int)BitConverter.ToUInt32(ib.Data, i * 4) + bse)];
