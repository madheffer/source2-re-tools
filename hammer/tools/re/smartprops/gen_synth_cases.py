"""gen_synth_cases.py -- synthetic cases for sp_e2e.py / sp-e2e.test.ts: vsmarts written as KV3 text (tier0's LoadKV3
reads them in the harness; the vectors carry the KeyValues3 it made, which the test loads), to reach the classes and
branches the zoo vsmarts do not.

    python gen_synth_cases.py <out cases.json>
    python sp_e2e.py <cases.json> <vectors.json>
"""
import json
import math
import struct
import sys

HEADER = ("<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} "
          "format:smartprop2:version{4dddb66e-c6ed-4bd0-a4ef-afb45a02acc2} -->\n")


def f32bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def kv(v, ind=""):
    """Python value -> KV3 text: dict table, list array, str string, bool, int, float (always with a '.'),
    ('res', name) resource_name, ('raw', text) as written."""
    if isinstance(v, tuple):
        return 'resource_name:"%s"' % v[1] if v[0] == "res" else v[1]
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        r = repr(v)
        return r if ("." in r or "e" in r) else r + ".0"
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "[ " + ", ".join(kv(x, ind) for x in v) + " ]"
    if isinstance(v, dict):
        i2 = ind + "\t"
        return "{\n" + "".join("%s%s = %s\n" % (i2, k, kv(x, i2)) for k, x in v.items()) + ind + "}"
    raise TypeError(v)


def model(name="models/synth/a.vmdl", **extra):
    return dict({"_class": "CSmartPropElement_Model", "m_sModelName": ("res", name)}, **extra)


def op(cls, **f):
    return dict({"_class": "CSmartPropOperation_" + cls}, **f)


def path_pos(mode, **f):
    return dict({"_class": "CSmartPropSelectionCriteria_PathPosition", "m_PlaceAtPositions": mode}, **f)


def root(children, variables=()):
    return {"m_nContentVersion": 1, "m_Variables": list(variables), "m_Children": children}


CURVE = [[0.0, 0.0, 0.0], [40.0, 10.0, 0.0], [80.0, -15.0, 12.0], [130.0, 0.0, 30.0], [150.0, 40.0, 30.0]]


def path_el(**f):
    kids = [
        model("models/synth/all.vmdl"),
        model("models/synth/nth.vmdl", m_SelectionCriteria=[path_pos("NTH", m_nPlaceEveryNthPosition=2, m_nNthPositionIndexOffset=1)]),
        model("models/synth/ends.vmdl", m_SelectionCriteria=[path_pos("START_AND_END")]),
        model("models/synth/ctrl.vmdl", m_SelectionCriteria=[path_pos("CONTROL_POINTS", m_bAllowAtStart=False)]),
        model("models/synth/noend.vmdl", m_SelectionCriteria=[path_pos("ALL", m_bAllowAtEnd=False)]),
    ]
    return dict({"_class": "CSmartPropElement_PlaceOnPath", "m_Children": kids}, **f)


def cases():
    out = []
    add = lambda name, r, **extra: out.append((name, r, extra))  # noqa: E731
    add("path_default", root([path_el(m_flSpacing=30.0)]))
    add("path_curve", root([path_el(m_DefaultPath=CURVE, m_flSpacing=17.0)]))
    add("path_offset_projected", root([path_el(m_DefaultPath=CURVE, m_flSpacing=13.0, m_vPathOffset=[5.0, 3.0],
                                               m_bUseProjectedDistance=True, m_flOffsetAlongPath=12.0)]))
    add("path_fixed_up_noroll", root([path_el(m_DefaultPath=CURVE, m_flSpacing=21.0, m_bUseFixedUpDirection=True,
                                              m_bNoRoll=True, m_vUpDirection=[0.2, 0.1, 1.0], m_UpDirectionSpace="OBJECT",
                                              m_PathSpace="ELEMENT", m_DefaultPathInWorldSpace=True,
                                              m_vPathOffset=[-4.0, 0.0])]))
    add("path_noroll_world", root([path_el(m_DefaultPath=CURVE, m_flSpacing=9.5, m_bNoRoll=True, m_PathSpace="WORLD",
                                           m_UpDirectionSpace="ELEMENT", m_vUpDirection=[0.0, 1.0, 0.3],
                                           m_flOffsetAlongPath=500.0)]))
    add("path_vertical", root([path_el(m_DefaultPath=[[0.0, 0.0, 0.0], [0.0, 0.0, 50.0], [0.0, 0.0, 90.0]],
                                       m_flSpacing=11.0, m_vPathOffset=[2.0, 2.0])]))
    add("path_one_point", root([path_el(m_DefaultPath=[[0.0, 0.0, 0.0], [0.5, 0.0, 0.0]], m_flSpacing=40.0)]))
    for mode in ("SPHERE", "CIRCLE"):
        add("sphere_regular_" + mode.lower(), root([{
            "_class": "CSmartPropElement_PlaceInSphere", "m_PlacementMode": mode, "m_DistributionMode": "REGULAR",
            "m_nCountMin": 7, "m_nCountMax": 7, "m_flPositionRadiusInner": 10.0, "m_flPositionRadiusOuter": 30.0,
            "m_bAlignOrientation": True, "m_vPlaneUpDirection": [0.0, 0.3, 1.0], "m_Children": [model()]}]))
    add("sphere_regular_ties", root([{
        "_class": "CSmartPropElement_PlaceInSphere", "m_DistributionMode": "REGULAR", "m_nCountMin": 12,
        "m_nCountMax": 12, "m_flPositionRadiusOuter": 20.0, "m_Children": [model()]}]))
    xf_ops = [op("Rotate", m_vRotation=[10.0, 35.0, -20.0]), op("Scale", m_flScale=1.7)]
    add("reset_rotation", root([model(m_Modifiers=xf_ops + [op("ResetRotation", m_bResetYaw=False)]),
                                model(m_Modifiers=xf_ops + [op("ResetRotation", m_bIgnoreObjectRotation=True)])]))
    add("reset_scale", root([model(m_Modifiers=xf_ops + [op("ResetScale")]),
                             model(m_Modifiers=xf_ops + [op("ResetScale", m_bIgnoreObjectScale=True)])]))
    add("set_orientation", root([
        model(m_Modifiers=[op("SetOrientation", m_vForwardVector=[1.0, 1.0, 0.2], m_vUpVector=[0.0, 0.2, 1.0])]),
        model(m_Modifiers=[op("SetOrientation", m_vForwardVector=[0.0, 1.0, 0.0], m_ForwardDirectionSpace="OBJECT",
                              m_vUpVector=[1.0, 0.0, 1.0], m_UpDirectionSpace="ELEMENT", m_bPrioritizeUp=True)])]))
    vec = lambda n: {"_class": "CSmartPropVariable_Vector3D", "m_VariableName": n, "m_DefaultValue": [0.0, 0.0, 0.0]}  # noqa
    flt = lambda n: {"_class": "CSmartPropVariable_Float", "m_VariableName": n, "m_DefaultValue": 0.0}  # noqa
    src = lambda n: {"m_SourceName": n}  # noqa
    add("compute_ops", root([model(m_Modifiers=[
        op("ComputeDistance3D", m_OutputVariableName="d", m_InputPositionA=[1.0, 2.0, 3.0], m_InputPositionB=[7.0, -2.0, 5.0],
           m_CoordinateSpaceB="OBJECT"),
        op("ComputeVectorBetweenPoints3D", m_OutputVariableName="v", m_bNormalized=True, m_InputPositionA=[3.0, 1.0, 0.0],
           m_InputPositionB=[0.0, 5.0, 2.0], m_CoordinateSpaceA="ELEMENT", m_OutputCoordinateSpace="OBJECT"),
        op("ComputeCrossProduct3D", m_OutputVariableName="c", m_InputVectorA=src("v"), m_InputVectorB=[0.0, 0.0, 1.0]),
        op("ComputeDotProduct3D", m_OutputVariableName="p", m_InputVectorA=src("v"), m_InputVectorB=[0.3, 0.4, 0.5]),
        op("ComputeNormalizedVector3D", m_OutputVariableName="n", m_InputVector=[3.0, -4.0, 12.0]),
        op("ComputeProjectVector3D", m_OutputVariableName="j", m_InputVectorA=[2.0, 3.0, 4.0], m_InputVectorB=src("n"),
           m_bPlane=True, m_CoordinateSpaceA="OBJECT"),
        op("Translate", m_vPosition=src("c")), op("Translate", m_vPosition=src("j")), op("Scale", m_flScale=src("d")),
        op("Translate", m_vPosition=[src("p"), 0.0, 0.0]),
    ])], [flt("d"), vec("v"), vec("c"), flt("p"), vec("n"), vec("j")]))
    add("material_tint", root([model(m_Modifiers=[
        op("MaterialTint", m_Material=("res", "materials/synth/a.vmat"), m_Color=[200, 100, 50, 255]),
        op("MaterialTint", m_Material=("res", "materials/synth/b.vmat"), m_Color=[10, 20, 30, 255])])]))
    add("trace_hit", root([
        model(m_Modifiers=[op("TraceInDirection", m_flSurfaceUpInfluence=0.5, m_flOriginOffset=4.0)]),
        model(m_Modifiers=[op("TraceToPoint", m_TargetPoint=[10.0, 5.0, -100.0], m_TargetPointSpace="ELEMENT")]),
        model(m_Modifiers=[op("TraceToLine", m_EndPointA=[0.0, 0.0, -50.0], m_EndPointB=[30.0, 0.0, -50.0],
                              m_EndPointSpaceA="ELEMENT", m_EndPointSpaceB="ELEMENT")]),
        model(m_Modifiers=[op("TraceInDirection", m_vTraceDirection=[0.0, 0.0, 1.0], m_nNoHitResult="MOVE_TO_END",
                              m_flTraceLength=25.0)])]))
    grid = lambda **f: dict({"_class": "CSmartPropElement_Layout2DGrid", "m_Children": [model()]}, **f)  # noqa: E731
    add("grid_fill", root([grid(m_GridArrangement="FILL", m_flWidth=95.0, m_flLength=-61.0, m_flSpacingWidth=-17.0,
                                m_flSpacingLength=13.0)]))
    add("grid_fill_corner_vertical", root([grid(m_GridArrangement="FILL", m_GridOriginMode="CORNER", m_bVerticalLength=True,
                                                m_flWidth=-40.0, m_flLength=33.0, m_flSpacingWidth=9.0, m_flSpacingLength=7.5)]))
    add("grid_segment", root([grid(m_nCountW=4, m_nCountL=1, m_flWidth=70.0, m_flLength=30.0)]))
    add("grid_segment_shift", root([grid(m_nCountW=5, m_nCountL=4, m_flWidth=80.0, m_flLength=-45.0, m_bAlternateShift=True,
                                         m_flAlternateShiftWidth=0.5, m_flAlternateShiftLength=0.25)]))
    add("grid_segment_shift_corner", root([grid(m_nCountW=1, m_nCountL=3, m_GridOriginMode="CORNER", m_bAlternateShift=True,
                                                m_bVerticalLength=True, m_flAlternateShiftLength=0.3)]))
    add("grid_too_many", root([grid(m_nCountW=100, m_nCountL=41)]))
    ent = lambda cls, **f: dict({"_class": "CSmartPropElement_" + cls, "m_sModelName": ("res", "models/synth/e.vmdl")}, **f)  # noqa
    add("entities", root([
        ent("PropPhysics", m_bStartAsleep=True, m_MaterialGroupName="Skin2", m_nDeformableAttachmentMode="SNAP",
            m_nDeformableOrientationMode="UP_NORMAL", m_Modifiers=[op("Translate", m_vPosition=[3.0, 4.0, 5.0])]),
        ent("PropPhysics", m_bCastShadows=False, m_MaterialGroupName="DEFAULT"),
        ent("PropDynamic", m_bForceStatic=True, m_bCastShadows=False),
        ent("PropDynamic", m_Modifiers=[op("SetTintColor", m_ColorChoices=[{"m_Color": [10, 200, 30]}])]),
        ent("PropDynamic", m_Modifiers=[op("Scale", m_flScale=0.0), op("Translate", m_vPosition=[("raw", "1.0e39"), 0.0, 0.0])]),
    ]))
    rt = lambda **f: op("RotateTowards", **f)  # noqa
    pre = [op("Translate", m_vPosition=[10.0, -4.0, 2.0]), op("Rotate", m_vRotation=[15.0, 40.0, -20.0]), op("Scale", m_flScale=1.5)]
    add("rotate_towards", root([
        model(m_Modifiers=pre + [rt()]),
        model(m_Modifiers=pre + [rt(m_vTargetPos=[3.0, 5.0, -2.0], m_vUpPos=[0.2, 1.0, 0.3], m_flWeight=0.35)]),
        model(m_Modifiers=pre + [rt(m_vOriginPos=[1.0, 2.0, 3.0], m_vTargetPos=[-50.0, 20.0, 7.0], m_OriginSpace="OBJECT",
                                      m_TargetSpace="WORLD", m_UpSpace="ELEMENT", m_flWeight=0.8)]),
        model(m_Modifiers=pre + [rt(m_vTargetPos=[0.0, -1.0, 0.0], m_TargetSpace="ELEMENT", m_UpSpace="OBJECT", m_flWeight=1.3)]),
        model(m_Modifiers=pre + [rt(m_vTargetPos=[-1.0, 0.0, 0.0], m_TargetSpace="ELEMENT", m_OriginSpace="ELEMENT", m_UpSpace="ELEMENT")]),
        model(m_Modifiers=pre + [rt(m_vTargetPos=[0.0, 0.0, 5.0], m_flWeight=0.5)]),
    ]))
    grp = lambda cls, kids, **f: dict({"_class": "CSmartPropElement_" + cls, "m_Children": kids}, **f)  # noqa
    tilt = [op("Translate", m_vPosition=[5.0, -3.0, 8.0]), op("Rotate", m_vRotation=[10.0, 30.0, 5.0]), op("Scale", m_flScale=1.25)]
    add("bend_deformers", root([
        grp("BendDeformer", [model()], m_vSize=[100.0, 20.0, 30.0], m_flBendAngle=90.0, m_flBendPoint=0.5, m_Modifiers=tilt),
        grp("BendDeformer", [model(), grp("BendDeformer", [model("models/synth/b.vmdl")], m_vSize=[10.0, 0.01, 4.0],
                                          m_flBendAngle=400.0, m_flBendPoint=-1.0)],
            m_vSize=[64.0, 16.0, 8.0], m_flBendAngle=-200.0, m_flBendPoint=1.5, m_flBendRadius=40.0,
            m_vOrigin=[3.0, 4.0, -2.0], m_vAngles=[0.0, 45.0, 10.0]),
        grp("BendDeformer", [model()], m_vSize=[50.0, 50.0, 50.0], m_flBendAngle=0.05),
        grp("BendDeformer", [model()], m_bDeformationEnabled=False, m_vSize=[50.0, 50.0, 50.0], m_flBendAngle=60.0),
        model("models/synth/after.vmdl"),
    ]))
    mp = lambda kids, **f: grp("MidpointDeformer", kids, **f)  # noqa
    add("midpoint_deformers", root([
        mp([model()], m_vStart=[0.0, 0.0, 0.0], m_vEnd=[100.0, 10.0, 5.0], m_Modifiers=tilt),
        mp([model(m_Modifiers=[op("Translate", m_vPosition=src("mid"))])], m_vStart=[-20.0, 4.0, 1.0],
           m_vEnd=[30.0, 60.0, -10.0], m_fRadius=24.0, m_bContinuousSpline=True, m_vOffset=[1.0, 2.0, 3.0],
           m_vAngles=[20.0, -35.0, 15.0], m_vScale=[1.5, 0.75], m_fFalloff=0.6, m_OutputVariable="mid", m_Modifiers=tilt),
        mp([model(m_Modifiers=[op("Translate", m_vPosition=src("mid"))])], m_vStart=[0.0, 0.0, 0.0], m_vEnd=[0.0, 0.0, -80.0],
           m_fRadius=10.0, m_vOffset=[0.0, 5.0, 0.0], m_vAngles=[0.0, 0.0, 30.0], m_vScale=[2.0, 0.5], m_fFalloff=1.4,
           m_OutputVariable="mid"),
        mp([model("models/synth/short.vmdl")], m_vStart=[1.0, 1.0, 1.0], m_vEnd=[1.0, 1.0, 1.05]),
        mp([model("models/synth/off.vmdl")], m_bDeformationEnabled=False, m_vEnd=[10.0, 0.0, 0.0]),
        mp([model()], m_vStart=[0.0, 0.0, 0.0], m_vEnd=[-30.0, 0.0, 0.0], m_fRadius=-5.0, m_bContinuousSpline=True),
    ], [vec("mid")]))
    rig = lambda *pre: model("models/synth/rigid.vmdl", m_Modifiers=list(pre) + [op("RigidDeformation")])  # noqa
    loc = lambda name, **f: op("CreateLocator", m_LocatorName=name, **f)  # noqa
    add("rigid_deformation", root([
        grp("BendDeformer", [rig(), rig(op("Translate", m_vPosition=[30.0, 5.0, 10.0]), op("Rotate", m_vRotation=[0.0, 20.0, 0.0])),
                             rig(op("Translate", m_vPosition=[90.0, 18.0, 25.0]), op("Scale", m_flScale=0.5)),
                             model(m_Modifiers=[loc("a", m_bConfigurable=True, m_bAllowTranslation=True, m_bAllowRotation=True),
                                                op("Translate", m_vPosition=[40.0, 0.0, 0.0]), loc("b", m_vOffset=[2.0, 3.0, 4.0])])],
            m_vSize=[100.0, 20.0, 30.0], m_flBendAngle=120.0, m_flBendPoint=0.3, m_Modifiers=tilt),
        grp("BendDeformer", [rig(op("Translate", m_vPosition=[10.0, 10.0, 10.0]))], m_vSize=[64.0, 16.0, 8.0],
            m_flBendAngle=-250.0, m_flBendRadius=12.0),
        mp([rig(), rig(op("Translate", m_vPosition=[40.0, 3.0, -2.0]), op("Rotate", m_vRotation=[15.0, -10.0, 30.0])),
            rig(op("Translate", m_vPosition=[200.0, 0.0, 0.0]))],
           m_vStart=[-20.0, 4.0, 1.0], m_vEnd=[80.0, 30.0, -10.0], m_fRadius=24.0, m_bContinuousSpline=True,
           m_vOffset=[0.0, 8.0, 3.0], m_vAngles=[10.0, 25.0, -5.0], m_vScale=[1.5, 0.75], m_fFalloff=0.6),
        mp([rig(op("Translate", m_vPosition=[25.0, 2.0, 1.0]))], m_vStart=[0.0, 0.0, 0.0], m_vEnd=[60.0, 0.0, 0.0],
           m_fRadius=20.0, m_vOffset=[0.0, 0.0, 10.0], m_vScale=[0.5, 2.0], m_fFalloff=1.0),
        rig(), model(m_Modifiers=[loc("c", m_bConfigurable=True, m_bAllowTranslation=True)]),
    ]))
    pom = lambda kids, **f: dict({"_class": "CSmartPropElement_PlaceOnMesh", "m_Children": kids}, **f)  # noqa: E731
    crit = lambda cls, **f: dict({"_class": "CSmartPropSelectionCriteria_" + cls}, **f)  # noqa: E731
    mk = lambda n, *c, **f: model("models/synth/%s.vmdl" % n, m_SelectionCriteria=list(c), **f)  # noqa: E731
    add("place_on_mesh", root([
        pom([mk("all", m_Modifiers=[op("Translate", m_vPosition=[1.0, 2.0, 3.0])]),
             mk("quads", crit("VertexCountCriteria", m_nTargetVertexCount=4)),
             mk("open", crit("TopoEdgeCountCriteria", m_nTargetOpenEdgeCount=2, m_bInvert=True)),
             mk("open_shared", crit("TopoEdgeCountCriteria", m_nTargetOpenEdgeCount=1, m_bSharedVert=True),
                crit("VertexCountCriteria", m_nTargetVertexCount=3)),
             mk("mat", crit("MaterialCriteria", m_material=("res", "materials/synth/a.vmat"))),
             mk("mat_inv", crit("MaterialCriteria", m_material=("res", "materials/synth/a.vmat"), m_bInvert=True)),
             mk("mat_empty", crit("MaterialCriteria")),
             mk("edges", crit("EdgeAngleCriteria", m_flMinAngle=30.0, m_flMaxAngle=95.0)),
             mk("edges2", crit("EdgeAngleCriteria", m_flMinAngle=30.0, m_flMaxAngle=95.0, m_bInvert=True),
                crit("EdgeAngleCriteria", m_flMinAngle=100.0, m_flMaxAngle=180.0)),
             mk("both", crit("VertexCountCriteria", m_nTargetVertexCount=4), crit("EdgeAngleCriteria", m_flMinAngle=0.0, m_flMaxAngle=60.0)),
             mk("off", crit("VertexCountCriteria", m_bEnabled=False, m_nTargetVertexCount=99))],
            m_MeshName="Surface", m_nPickMode="FIRST_OPEN_EDGE", m_Modifiers=[op("Translate", m_vPosition=[5.0, 0.0, 0.0])]),
        pom([mk("closed")], m_MeshName="surface", m_nPickMode="FIRST_CLOSED_EDGE"),
        pom([mk("uv1")], m_MeshName="SURFACE", m_nPickMode="UVMAP1"),
        pom([mk("uv2", crit("VertexCountCriteria", m_nTargetVertexCount=3))], m_MeshName="surface", m_nPickMode="UVMAP2"),
        pom([mk("missing", m_Modifiers=[op("Translate", m_vPosition=[7.0, 8.0, 9.0])])], m_MeshName="nothere"),
        pom([mk("unnamed")]),
        pom([mk("invalid")], m_MeshName="broken"),
        pom([mk("noshape")], m_MeshName="bare"),
    ]), named=[("Surface", True), ("broken", False), ("bare", None), ("surface", True)])
    flt_ = lambda cls, **f: dict({"_class": "CSmartPropFilter_" + cls}, **f)  # noqa: E731
    down = op("TraceInDirection", m_flSurfaceUpInfluence=0.0)
    sp = lambda n, *fs: model("models/synth/%s.vmdl" % n, m_Modifiers=[down] + list(fs))  # noqa: E731
    sp_cases = [
        ("none", []), ("allowed", [flt_("SurfaceProperties", m_AllowedSurfaceProperties=["Metal", "dirt"])]),
        ("allowed_miss", [flt_("SurfaceProperties", m_AllowedSurfaceProperties=["wood"])]),
        ("disallowed", [flt_("SurfaceProperties", m_DisallowedSurfaceProperties=["METAL"])]),
        ("disallowed_miss", [flt_("SurfaceProperties", m_DisallowedSurfaceProperties=["glass"], m_AllowedSurfaceProperties=["metal"])]),
        ("empty_name", [flt_("SurfaceProperties", m_AllowedSurfaceProperties=[""])]),
        ("attr", [flt_("MaterialAttributes", m_AllowedMaterialAttributes=["SpawnGrass"])]),
        ("attr_zero", [flt_("MaterialAttributes", m_AllowedMaterialAttributes=["zeroattr"])]),
        ("attr_miss", [flt_("MaterialAttributes", m_AllowedMaterialAttributes=["unknown", "Zeroattr"])]),
        ("attr_dis", [flt_("MaterialAttributes", m_DisallowedMaterialAttributes=["spawngrass"])]),
        ("attr_dis_miss", [flt_("MaterialAttributes", m_DisallowedMaterialAttributes=["nope"], m_AllowedMaterialAttributes=["", "spawngrass"])]),
        ("attr_empty", [flt_("MaterialAttributes", m_AllowedMaterialAttributes=[""])]),
        ("notrace", None),
    ]
    kids = [sp(n, *fs) if fs is not None else model("models/synth/notrace.vmdl", m_Modifiers=[
        flt_("SurfaceProperties", m_AllowedSurfaceProperties=["metal"])]) for n, fs in sp_cases]
    mats = lambda surf, ints, loaded=True: {"loaded": loaded, "strings": {} if surf is None else {str(PHYS): surf},  # noqa: E731
                                            "ints": {str(mm2(k)): v for k, v in ints.items()}}
    ints = {"spawngrass": 3, "zeroattr": 0, "": 7}
    add("material_filters", root(kids), trace_material="materials/synth/metal.vmat",
        materials={"materials/synth/metal.vmat": mats("metal", ints)})
    add("material_filters_nosurface", root(kids), trace_material="materials/synth/plain.vmat",
        materials={"materials/synth/plain.vmat": mats(None, ints)})
    add("material_filters_unloaded", root(kids), trace_material="materials/synth/metal.vmat",
        materials={"materials/synth/metal.vmat": mats("metal", ints, False)})
    add("material_filters_unknown", root(kids), trace_material="materials/synth/other.vmat", materials={})
    # last, so every earlier case keeps the transform its place gives it: without the experimental flag (vf1 false, what
    # Hammer's environment answers) RotateTowards is left out, so a space of no frame is never read
    add("rotate_towards_no_frame", root([
        model(m_Modifiers=pre + [rt(m_vTargetPos=[3.0, 5.0, -2.0], m_TargetSpace={"m_Expression": "7"})]),
        model(m_Modifiers=pre),
    ]), editor=False)
    return out


PHYS = 0xe9d2548e  # MurmurHash2("physicssurfaceproperties", len ^ 0x31415926)


def mm2(s):
    """The key hash 0x180017250 computes: MurmurHash2 of the ASCII-lowercased bytes, seed len ^ 0x31415926; "" -> 0."""
    b = bytes(c + 32 if 65 <= c <= 90 else c for c in s.encode())
    if not b:
        return 0
    m, n, i = 0x5bd1e995, len(b), 0
    h = (0x31415926 ^ n) & 0xffffffff
    while n >= 4:
        k = (int.from_bytes(b[i:i + 4], "little") * m) & 0xffffffff
        k ^= k >> 24
        h = ((h * m) & 0xffffffff) ^ ((k * m) & 0xffffffff)
        i, n = i + 4, n - 4
    if n == 3:
        h ^= b[i + 2] << 16
    if n >= 2:
        h ^= b[i + 1] << 8
    if n >= 1:
        h = ((h ^ b[i]) * m) & 0xffffffff
    h ^= h >> 13
    h = (h * m) & 0xffffffff
    return h ^ (h >> 15)


def mesh_case(rng, valid):
    """The tables sp_e2e.py and sp-mesh-mock.ts answer the mesh shape's slots from (floats as bits)."""
    faces = [3, 0, 7, 5, 2]
    rnd = lambda a, b: f32bits(rng.uniform(a, b))  # noqa: E731

    def frame():
        yaw, pitch = rng.uniform(-3, 3), rng.uniform(-1, 1)
        s = rng.uniform(0.5, 2.0)
        cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        rows = [[cy * cp * s, -sy * s, cy * sp * s], [sy * cp * s, cy * s, sy * sp * s], [-sp * s, 0.0, cp * s]]
        m = []
        for r in rows:
            m += [f32bits(r[0]), f32bits(r[1]), f32bits(r[2]), rnd(-200, 200)]
        return m + [rnd(0, 4), rnd(0, 4)]
    return {"valid": valid, "faces": faces,
            "vertexCount": {str(f): (4 if f % 2 else 3) for f in faces},
            "openEdges": {str(f): [f % 3, (f + 1) % 3, (f + 2) % 3, f % 2 + 1] for f in faces},
            "materials": {"materials/synth/a.vmat": [[5, 9, 3, 3], [0, 7, 2]]},
            "frames": {str(f): {k: frame() for k in ("5", "6", "t", "f")} for f in faces},
            "edgeAngles": {str(e): f32bits(a) for e, a in [(1, 45.0), (4, 90.0), (6, 120.0), (8, 20.0), (11, 170.0)]},
            "edgeFrames": {str(e): frame() for e in (1, 4, 6, 8, 11)}}


def main(out_path):
    res = []
    import random
    for k, (name, r, extra) in enumerate(cases()):
        yaw = (k * 37 % 360 + 11) * math.pi / 180
        pos = [k * 9.5 - 50.0, (k * 7) % 31 - 10.25, 32.0 + k % 3]
        res.append({"vsmart": "synth/%s.vsmart" % name, "kv3_text": HEADER + kv(r) + "\n",
                    "transform": [f32bits(v) for v in pos + [1.25, 0, 0, math.sin(yaw / 2), math.cos(yaw / 2)]],
                    "tint": 0xff80c0ff, "editor": extra.get("editor", True), "trace": {"z": pos[2] - 16}})
        if "trace_material" in extra:
            res[-1]["trace"]["material"] = extra["trace_material"]
            res[-1]["materials"] = extra["materials"]
        if "named" in extra:
            rng = random.Random(k)
            yaw2 = 0.4 + k
            res[-1]["named"] = [{"name": n, "transform": [f32bits(v) for v in [10.0 + i, -4.0, 2.5 * i, 1.0 + 0.5 * i, 0, 0,
                                                                              math.sin(yaw2 / 2), math.cos(yaw2 / 2)]],
                                 "mesh": None if v is None else mesh_case(rng, v)} for i, (n, v) in enumerate(extra["named"])]
    json.dump({"cases": res}, open(out_path, "w"), indent=0)


if __name__ == "__main__":
    main(sys.argv[1])
