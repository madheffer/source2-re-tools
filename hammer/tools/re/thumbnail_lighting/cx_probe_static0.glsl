// Source 2 Viewer 20.1.0.0 - https://valveresourceformat.github.io
// SPIR-V source (64948 bytes), GLSL reflection with SPIRV-Cross by KhronosGroup
// Static combos: S_SHADER_QUALITY
// Dynamic combos: D_BAKED_LIGHTING_FROM_PROBE

#version 460
#if defined(GL_EXT_control_flow_attributes)
#extension GL_EXT_control_flow_attributes : require
#define SPIRV_CROSS_FLATTEN [[flatten]]
#define SPIRV_CROSS_BRANCH [[dont_flatten]]
#define SPIRV_CROSS_UNROLL [[unroll]]
#define SPIRV_CROSS_LOOP [[dont_unroll]]
#else
#define SPIRV_CROSS_FLATTEN
#define SPIRV_CROSS_BRANCH
#define SPIRV_CROSS_UNROLL
#define SPIRV_CROSS_LOOP
#endif
#extension GL_KHR_shader_subgroup_arithmetic : require

struct _113
{
    vec4 _m0[3];
};

struct _323
{
    vec4 _m0[4];
};

struct _1753
{
    mat4x3 _m0;
    vec3 _m1;
    uint _m2;
    vec3 _m3;
    uint _m4;
    vec4 _m5;
    vec3 _m6;
    vec4 _m7;
};

struct _637
{
    _1753 _m0[128];
};

struct _1341
{
    mat4x3 _m0;
    vec3 _m1;
    vec3 _m2;
    vec3 _m3;
    uint _m4;
};

struct _82
{
    _1341 _m0[128];
};

struct _244
{
    mat4 _m0[4];
};

struct _1664
{
    mat4x3 _m0;
    vec3 _m1;
    vec3 _m2;
    uint _m3;
    vec4 _m4;
    vec3 _m5;
    uint _m6;
    vec3 _m7;
};

struct _2988
{
    _1664 _m0[400];
};

struct _200
{
    mat4 _m0;
    mat4 _m1;
    vec4 _m2;
    vec4 _m3;
    vec4 _m4;
    vec4 _m5;
    vec3 _m6;
    uint _m7;
    vec4 _m8;
    vec4 _m9;
    vec4 _m10;
    float _m11;
    float _m12;
    uint _m13;
    int _m14;
    mat4x3 _m15;
    vec4 _m16;
    vec4 _m17;
    vec4 _m18;
    vec4 _m19;
    vec4 _m20;
    vec3 _m21;
    float _m22;
    mat4 _m23;
};

vec3 _4;
vec4 _5;

struct _1529
{
    uint g_tColor;
    uint g_sBilinearClamp;
    uint g_sTrilinearWrap;
    uint g_sTrilinearClamp;
    uint g_sPointClamp;
    uint g_sUserConfig;
    uint g_sUserConfigAllowGlobalMipBias;
    uint g_sCookieSampler;
    uint g_tShadowDepthBufferCmpSampler;
    int g_bFogEnabled;
    int g_bDontFlipBackfaceNormals;
    int g_bRenderBackfaceNormals;
    float g_flReflectance;
    uint g_tNormal;
    uint g_tAmbientOcclusion;
    float g_flMetalness;
};

layout(set = 1) uniform _1529 _Globals_;

struct _140
{
    ivec4 _m0;
    ivec4 _m1;
    ivec4 _m2;
    ivec4 _m3;
    uint _m4;
    uint _m5;
    uint _m6;
    uint _m7;
    uint _m8;
    uint _m9;
    uint _m10;
    uint _m11;
    mat4 _m12;
    vec2 _m13;
    float _m14;
    vec4 _m15;
    vec4 _m16;
    vec4 _m17;
    vec4 _m18;
    vec4 _m19;
    vec4 _m20;
    mat4 _m21;
    vec4 _m22;
    vec4 _m23;
    vec4 _m24;
};

layout(set = 1) uniform _140 PerViewConstantBufferCsgo_t;

struct _990
{
    uint _m0;
    uint _m1;
};

layout(set = 1) uniform _990 FireConstantBufferCsgo_t;

struct _1194
{
    vec2 _m0;
    vec2 _m1;
    vec4 _m2;
    vec3 _m3;
};

layout(set = 1) uniform _1194 PerViewConstantBuffer_t;

struct _20
{
    vec4 _m0;
    vec4 _m1;
    vec4 _m2;
    vec4 _m3;
    vec4 _m4;
    _113 _m5;
    _323 _m6;
    vec4 _m7;
    vec4 _m8;
    vec4 _m9;
    uvec4 _m10;
    uvec4 _m11;
    uvec4 _m12;
    uvec4 _m13;
    vec4 _m14;
    vec4 _m15;
    _637 _m16;
    _82 _m17;
    vec4 _m18;
    vec4 _m19;
    vec4 _m20;
    int _m21;
    float _m22;
    vec4 _m23;
    float _m24;
    float _m25;
    float _m26;
    float _m27;
    _244 _m28;
    _323 _m29;
    uint _m30;
    uint _m31;
};

layout(set = 3) uniform _20 PerViewLightingConstantBufferGpu_t;

layout(set = 3, binding = 30, std430) readonly buffer g_CullBits
{
    uint _m0[];
} g_CullBits_1;

struct _913
{
    _2988 _m0;
};

layout(set = 1) uniform _913 PerViewLightProbeVolumeConstantBuffer_t;

layout(set = 3, binding = 31, std430) readonly buffer g_BarnLights
{
    layout(row_major) _200 _m0[];
} g_BarnLights_1;

layout(set = 4, binding = 46) uniform texture2D g_bindless_Texture2D_float4[65536];
layout(set = 4, binding = 29) uniform sampler g_bindless_Sampler[2048];
layout(set = 4, binding = 46) uniform texture3D g_bindless_Texture3D_float4[65536];
layout(set = 4, binding = 29) uniform samplerShadow g_bindless_Sampler_1[2048];
layout(set = 4, binding = 46) uniform textureCubeArray g_bindless_TextureCubeArray[65536];
layout(set = 4, binding = 46) uniform texture2DArray g_bindless_Texture2DArray_float4[65536];
layout(set = 4, binding = 46) uniform textureCube g_bindless_TextureCube_float4[65536];

layout(location = 0) in vec3 input_0;
layout(location = 1) in vec3 input_1;
layout(location = 2) in vec4 input_2;
layout(location = 3) centroid in vec4 input_3;
layout(location = 4) centroid in vec3 input_4;
layout(location = 5) in vec4 input_5;
layout(location = 0) out vec4 output_0;

void main()
{
    vec4 _11408 = gl_FragCoord;
    float _6484 = 1.0 / _11408.w;
    vec4 _21678 = _11408;
    _21678.w = _6484;
    vec3 _21709;
    if (dot(input_1.xyz, input_1.xyz) >= 1.0099999904632568359375)
    {
        _21709 = input_4.xyz;
    }
    else
    {
        _21709 = input_1.xyz;
    }
    bool _14874 = _Globals_.g_bRenderBackfaceNormals != 0;
    bool _12885;
    if (_14874)
    {
        _12885 = _Globals_.g_bDontFlipBackfaceNormals == 0;
    }
    else
    {
        _12885 = false;
    }
    vec3 _10251;
    SPIRV_CROSS_BRANCH
    if (_12885)
    {
        _10251 = _21709 * (gl_FrontFacing ? 1.0 : (-1.0));
    }
    else
    {
        _10251 = _21709;
    }
    vec3 _24347 = normalize(_10251);
    vec3 _10061 = input_0 + PerViewConstantBufferCsgo_t._m24.xyz;
    vec4 _19680 = texture(sampler2D(g_bindless_Texture2D_float4[_Globals_.g_tColor], g_bindless_Sampler[_Globals_.g_sUserConfigAllowGlobalMipBias]), input_2.xy);
    vec3 _21103 = _19680.xyz * input_3.xyz;
    vec4 _19068 = texture(sampler2D(g_bindless_Texture2D_float4[_Globals_.g_tAmbientOcclusion], g_bindless_Sampler[_Globals_.g_sUserConfig]), vec2(input_2.xy).xy);
    vec4 _19372 = texture(sampler2D(g_bindless_Texture2D_float4[_Globals_.g_tNormal], g_bindless_Sampler[_Globals_.g_sUserConfig]), input_2.xy);
    float _16000 = _19372.x;
    float _19720 = _19372.y;
    float _16783 = (_16000 + _19720) - 1.00392162799835205078125;
    float _11176 = _16000 - _19720;
    vec3 _18354 = normalize(vec3(vec2(_16783, _11176), (1.0 - abs(_16783)) - abs(_11176)));
    vec2 _12835 = _19372.zz;
    bool _12886;
    if (_14874)
    {
        _12886 = _Globals_.g_bDontFlipBackfaceNormals == 0;
    }
    else
    {
        _12886 = false;
    }
    bool _24327;
    if (_12886)
    {
        _24327 = !gl_FrontFacing;
    }
    else
    {
        _24327 = false;
    }
    vec3 _12631 = input_1.xyz * (_24327 ? (-1.0) : 1.0);
    vec3 _14435 = cross(_12631.xyz, input_5.xyz) * ((input_5.w > 0.0) ? 1.0 : (-1.0));
    vec3 _7424;
    if (notEqual(PerViewConstantBufferCsgo_t._m3, ivec4(0)).w)
    {
        _7424 = -_14435;
    }
    else
    {
        _7424 = _14435;
    }
    vec3 _20480;
    if (!_24327)
    {
        vec3 _7482 = _18354;
        _7482.y = -_18354.y;
        _20480 = _7482;
    }
    else
    {
        _20480 = _18354;
    }
    vec3 _16230 = normalize((((input_5.xyz * _20480.x).xyz + (_7424.xyz * _20480.y)).xyz + (_12631.xyz * _20480.z)).xyz);
    vec3 _21379 = _10061.xyz;
    vec3 _19870 = dFdx(_21379);
    vec3 _9944 = dFdy(_21379);
    bool _12428 = (FireConstantBufferCsgo_t._m1 & 2u) != 0u;
    vec3 _13138;
    vec2 _13153;
    float _24595;
    SPIRV_CROSS_BRANCH
    if (_12428)
    {
        bool _12887;
        if (FireConstantBufferCsgo_t._m0 > 0u)
        {
            _12887 = true;
        }
        else
        {
            _12887 = (FireConstantBufferCsgo_t._m1 & 1u) != 0u;
        }
        float _6569;
        float _13136;
        float _13151;
        SPIRV_CROSS_BRANCH
        if (_12887)
        {
            vec4 _11179 = textureLod(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m11], g_bindless_Sampler[_Globals_.g_sPointClamp]), (_21678.xy * PerViewConstantBuffer_t._m2.xy).xy, 0.0);
            _13136 = _11179.x;
            _13151 = _11179.y;
            _6569 = _11179.w;
        }
        else
        {
            _13136 = 0.0;
            _13151 = 0.0;
            _6569 = 0.0;
        }
        bool _17653 = _13136 > 0.0;
        bool _12888;
        if (_17653)
        {
            _12888 = true;
        }
        else
        {
            _12888 = _13151 > 0.0;
        }
        bool _12889;
        if (_12888)
        {
            _12889 = true;
        }
        else
        {
            _12889 = _6569 > 0.0;
        }
        vec4 _20309;
        SPIRV_CROSS_BRANCH
        if (_12889)
        {
            vec3 _14004 = pow(abs(_24347.xyz), vec3(8.0));
            vec3 _11969 = _14004 / vec3(dot(_14004, vec3(1.0)));
            vec3 _18011 = _11969 * step(vec3(0.1500000059604644775390625), _11969);
            vec3 _7622 = _18011 / vec3(max(dot(_18011, vec3(1.0)), 9.9999997473787516355514526367188e-05));
            float _13822 = _7622.z;
            vec4 _21316;
            SPIRV_CROSS_BRANCH
            if (_13822 > 0.0)
            {
                float _10504 = radians(37.0);
                float _17093 = cos(_10504);
                float _6434 = sin(_10504);
                mat2 _15707 = mat2(vec2(_17093, -_6434) * vec2(0.0078125), vec2(_6434, _17093) * vec2(0.0078125));
                _21316 = textureGrad(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m10], g_bindless_Sampler[_Globals_.g_sTrilinearWrap]), _10061.xy * _15707, _19870.xy * _15707, _9944.xy * _15707) * _13822;
            }
            else
            {
                _21316 = vec4(0.0);
            }
            float _10004 = _7622.x;
            vec4 _21317;
            SPIRV_CROSS_BRANCH
            if (_10004 > 0.0)
            {
                float _10505 = radians(37.0);
                float _17094 = cos(_10505);
                float _6435 = sin(_10505);
                mat2 _15708 = mat2(vec2(_17094, -_6435) * vec2(0.0078125), vec2(_6435, _17094) * vec2(0.0078125));
                _21317 = _21316 + (textureGrad(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m10], g_bindless_Sampler[_Globals_.g_sTrilinearWrap]), _10061.yz * _15708, _19870.yz * _15708, _9944.yz * _15708) * _10004);
            }
            else
            {
                _21317 = _21316;
            }
            float _10005 = _7622.y;
            vec4 _12501;
            SPIRV_CROSS_BRANCH
            if (_10005 > 0.0)
            {
                float _10506 = radians(37.0);
                float _17095 = cos(_10506);
                float _6437 = sin(_10506);
                mat2 _15709 = mat2(vec2(_17095, -_6437) * vec2(0.0078125), vec2(_6437, _17095) * vec2(0.0078125));
                _12501 = _21317 + (textureGrad(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m10], g_bindless_Sampler[_Globals_.g_sTrilinearWrap]), _10061.xz * _15709, _19870.xz * _15709, _9944.xz * _15709) * _10005);
            }
            else
            {
                _12501 = _21317;
            }
            _20309 = _12501;
        }
        else
        {
            _20309 = vec4(0.5);
        }
        float _16380 = saturate(_6569 * mix(1.0, _20309.x * 2.0, 0.17499999701976776123046875));
        float _16385 = 1.0 - _Globals_.g_flMetalness;
        vec3 _21101 = (_21103.xyz * mix(1.0, 0.64999997615814208984375, _16380 * mix(0.300000011920928955078125, 1.0, saturate(_19372.z * 2.0) * _16385))).xyz * mix(vec3(1.0), vec3(0.75, 0.62000000476837158203125, 0.2800000011920928955078125), vec3(_16380 * 0.5));
        vec3 _13137;
        float _13152;
        vec2 _22371;
        SPIRV_CROSS_BRANCH
        if (_17653 ? _12428 : false)
        {
            float _16981 = _13136 * 2.0;
            float _13023 = saturate(_16981);
            float _10371 = (_20309.x - 0.5) * 0.699999988079071044921875;
            float _20671 = saturate(_13023 + (_10371 * saturate(_13023 * 4.0)));
            float _24490 = mix(0.60000002384185791015625, 1.0, smoothstep(0.4000000059604644775390625, 0.800000011920928955078125, _24347.z));
            float _20739 = (saturate((_20671 * 1.60000002384185791015625) - 0.4000000059604644775390625) * _24490) * mix(1.0, 0.800000011920928955078125, _Globals_.g_flMetalness);
            vec3 _14201 = _21101.xyz;
            vec3 _15381 = (_14201 * mix(vec3(1.0), vec3(0.800000011920928955078125, 0.699999988079071044921875, 0.5), vec3((((smoothstep(0.0, 0.25, _20671) * saturate(dot(_14201, vec3(0.2125999927520751953125, 0.715200006961822509765625, 0.072200000286102294921875)) * 2.0)) * _16385) * 0.4000000059604644775390625) * _24490))).xyz;
            float _7286 = saturate(saturate(_13023 + (_10371 * _13023)) * 1.2000000476837158203125) * 7.0;
            vec2 _24755 = _19372.zz;
            _13137 = (mix(_15381, _15381 * mix(mix(mix(mix(mix(mix(mix(vec3(1.0), vec3(1.0, 0.85000002384185791015625, 0.550000011920928955078125), vec3(saturate(_7286))), vec3(0.89999997615814208984375, 0.60000002384185791015625, 0.25), vec3(saturate(_7286 - 1.0))), vec3(0.64999997615814208984375, 0.3499999940395355224609375, 0.20000000298023223876953125), vec3(saturate(_7286 - 2.0))), vec3(0.5, 0.20000000298023223876953125, 0.5), vec3(saturate(_7286 - 3.0))), vec3(0.20000000298023223876953125, 0.300000011920928955078125, 0.75), vec3(saturate(_7286 - 4.0))), vec3(0.449999988079071044921875, 0.60000002384185791015625, 0.800000011920928955078125), vec3(saturate(_7286 - 5.0))), vec3(0.60000002384185791015625, 0.62000000476837158203125, 0.64999997615814208984375), vec3(saturate(_7286 - 6.0))), vec3(_Globals_.g_flMetalness * 0.4000000059604644775390625)).xyz * mix(1.0, 0.60000002384185791015625 * mix(1.0, _20309.z * 2.0, 0.5), _20739)).xyz * mix(1.0, 0.20000000298023223876953125, saturate(_16981 - 1.0) * _20739);
            _13152 = _Globals_.g_flMetalness * mix(1.0, 0.89999997615814208984375, _20739);
            _22371 = mix(_24755, max(_24755, vec2(0.85000002384185791015625)), vec2(_20739 * 0.25));
        }
        else
        {
            _13137 = _21101;
            _13152 = _Globals_.g_flMetalness;
            _22371 = _12835;
        }
        _13138 = _13137;
        _13153 = mix(_22371.xy, min(_22371.xy, vec2(0.0500000007450580596923828125)), vec2(saturate(_6569 * 0.89999997615814208984375)));
        _24595 = _13152;
    }
    else
    {
        _13138 = _21103;
        _13153 = _12835;
        _24595 = _Globals_.g_flMetalness;
    }
    vec3 _12351 = mix(vec3(_Globals_.g_flReflectance).xyz, _13138.xyz, vec3(_24595));
    vec3 _17892 = mix(vec3(1.0), _16230, bvec3(all(bvec3(true))));
    vec3 _10560 = _24347.xyz;
    vec3 _11099 = dFdx(_10560);
    vec3 _9175 = dFdy(_10560);
    vec3 _10347 = _11099.xyz;
    vec3 _12420 = _9175.xyz;
    vec2 _11004 = max(_13153.xy, vec2(pow(saturate(max(dot(_10347, _10347), dot(_12420, _12420))), 0.333000004291534423828125)));
    vec3 _7748 = -_24347;
    uvec2 _7663 = uvec2(PerViewLightingConstantBufferGpu_t._m13.x);
    uvec2 _12083 = uvec2(_21678.xy - PerViewConstantBuffer_t._m0.xy) >> _7663;
    uint _7519 = (_12083.y * PerViewLightingConstantBufferGpu_t._m13.y) + _12083.x;
    uint _13530 = PerViewLightingConstantBufferGpu_t._m12.y + (_7519 * PerViewLightingConstantBufferGpu_t._m12.z);
    uint _6271 = uint(clamp(_6484 * PerViewLightingConstantBufferGpu_t._m14.x, 0.0, PerViewLightingConstantBufferGpu_t._m14.y));
    uint _23393 = PerViewLightingConstantBufferGpu_t._m12.x + (_6271 * PerViewLightingConstantBufferGpu_t._m12.z);
    uint _8896;
    float _10913;
    bool _17551;
    float _13139 = 0.0;
    bool _16324 = false;
    uint _17017 = 0u;
    for (;;)
    {
        bool _12891;
        if (_17017 < PerViewLightingConstantBufferGpu_t._m12.z)
        {
            _12891 = !_16324;
        }
        else
        {
            _12891 = false;
        }
        if (!_12891)
        {
            break;
        }
        uint _14475 = subgroupOr(g_CullBits_1._m0[_13530 + _17017] & g_CullBits_1._m0[_23393 + _17017]);
        uint _10154;
        float _12502;
        float _13155 = _13139;
        uint _16208 = _14475;
        for (;;)
        {
            if (!(_16208 != 0u))
            {
                _10913 = _13155;
                _17551 = _16324;
                break;
            }
            uint _18153 = uint(findLSB(_16208));
            int _12608 = int(_18153 + (_17017 * 32u));
            _10154 = _16208 & (_16208 - 1u);
            vec3 _15472 = (PerViewLightingConstantBufferGpu_t._m17._m0[_12608]._m0 * vec4(_10061.xyz, 1.0)).xyz;
            vec3 _7190 = saturate((_15472 - PerViewLightingConstantBufferGpu_t._m17._m0[_12608]._m1.xyz) * PerViewLightingConstantBufferGpu_t._m17._m0[_12608]._m3);
            vec3 _19651 = saturate((PerViewLightingConstantBufferGpu_t._m17._m0[_12608]._m2.xyz - _15472) * PerViewLightingConstantBufferGpu_t._m17._m0[_12608]._m3);
            float _17265 = min(min(_7190.x, min(_7190.y, _7190.z)), min(_19651.x, min(_19651.y, _19651.z)));
            if (_17265 == 0.0)
            {
                _12502 = _13155;
                _13155 = _12502;
                _16208 = _10154;
                continue;
            }
            float _8343 = _13155 + (((_17265 * _17265) * (((-2.0) * _17265) + 3.0)) * (1.0 - _13155));
            if (_8343 > 0.9900000095367431640625)
            {
                _10913 = _8343;
                _17551 = true;
                break;
            }
            _12502 = _8343;
            _13155 = _12502;
            _16208 = _10154;
            continue;
        }
        _8896 = _17017 + 1u;
        _13139 = _10913;
        _16324 = _17551;
        _17017 = _8896;
        continue;
    }
    vec4 _13140;
    vec3 _16305;
    float _17114;
    _13140 = vec4(0.0);
    _16305 = vec3(0.0);
    _17114 = 0.0;
    uint _8897;
    vec4 _13143;
    float _14891;
    vec3 _16307;
    bool _18360;
    uint _17018 = 0u;
    bool _17133 = false;
    for (;;)
    {
        bool _12892;
        if (_17018 < PerViewLightingConstantBufferGpu_t._m12.z)
        {
            _12892 = !_17133;
        }
        else
        {
            _12892 = false;
        }
        if (!_12892)
        {
            break;
        }
        uint _14476 = subgroupOr(g_CullBits_1._m0[_13530 + _17018] & g_CullBits_1._m0[_23393 + _17018]);
        vec4 _13141;
        vec3 _16306;
        _13141 = _13140;
        _16306 = _16305;
        uint _10155;
        vec4 _13142;
        vec3 _16381;
        float _16479;
        uint _17019 = _14476;
        float _17134 = _17114;
        for (;;)
        {
            if (!(_17019 != 0u))
            {
                _13143 = _13141;
                _16307 = _16306;
                _14891 = _17134;
                _18360 = _17133;
                break;
            }
            uint _18154 = uint(findLSB(_17019));
            int _12609 = int(_18154 + (_17018 * 32u));
            _10155 = _17019 & (_17019 - 1u);
            vec4 _19088 = vec4(_10061.xyz, 1.0);
            vec3 _15473 = (PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m0 * _19088).xyz;
            vec3 _7191 = saturate((_15473 - PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m1.xyz) * PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m3);
            vec3 _19652 = saturate((PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m2.xyz - _15473) * PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m3);
            float _17266 = min(min(_7191.x, min(_7191.y, _7191.z)), min(_19652.x, min(_19652.y, _19652.z)));
            if (_17266 == 0.0)
            {
                _13142 = _13141;
                _16381 = _16306;
                _16479 = _17134;
                _13141 = _13142;
                _16306 = _16381;
                _17134 = _16479;
                _17019 = _10155;
                continue;
            }
            float _9613 = ((_17266 * _17266) * (((-2.0) * _17266) + 3.0)) * (1.0 - _17134);
            float _6671 = _17134 + _9613;
            vec3 _24893 = PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m0 * _19088;
            vec3 _6343 = _24893.xyz;
            vec3 _6393 = _6343;
            _6393.z = _24893.z * 0.16666667163372039794921875;
            vec3 _19423 = clamp(_6393.xyz, PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m1, PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m2);
            _19423.z = _19423.z * 6.0;
            vec3 _23126 = (_19423.xyz * PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m5).xyz + PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m7;
            _23126.z = _23126.z * 0.16666667163372039794921875;
            vec3 _17330 = _16230.xyz;
            vec3 _15791 = mix(vec3(0.0, 0.16666667163372039794921875, 0.3333333432674407958984375), vec3(0.5, 0.666666686534881591796875, 0.833333313465118408203125), step(_17330, vec3(0.0)).xyz);
            vec3 _18910 = _17330 * _17330;
            vec3 _19312 = _16306 + (((((textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m3], g_bindless_Sampler[_Globals_.g_sBilinearClamp]), _23126.xyz + vec3(0.0, 0.0, _15791.x), 0.0).xyz * _18910.x) + (textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m3], g_bindless_Sampler[_Globals_.g_sBilinearClamp]), _23126.xyz + vec3(0.0, 0.0, _15791.y), 0.0).xyz * _18910.y)) + (textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m3], g_bindless_Sampler[_Globals_.g_sBilinearClamp]), _23126.xyz + vec3(0.0, 0.0, _15791.z), 0.0).xyz * _18910.z)).xyz * PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m4.xyz) * _9613);
            vec4 _9063 = _13141 + (textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m6], g_bindless_Sampler[_Globals_.g_sBilinearClamp]), ((saturate(_6343).xyz * PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m5).xyz + PerViewLightProbeVolumeConstantBuffer_t._m0._m0[PerViewLightingConstantBufferGpu_t._m17._m0[_12609]._m4]._m7).xyz, 0.0).xyzw * _9613);
            if (_6671 > 0.9900000095367431640625)
            {
                _13143 = _9063;
                _16307 = _19312;
                _14891 = _6671;
                _18360 = true;
                break;
            }
            _13142 = _9063;
            _16381 = _19312;
            _16479 = _6671;
            _13141 = _13142;
            _16306 = _16381;
            _17134 = _16479;
            _17019 = _10155;
            continue;
        }
        _8897 = _17018 + 1u;
        _13140 = _13143;
        _16305 = _16307;
        _17114 = _14891;
        _17133 = _18360;
        _17018 = _8897;
        continue;
    }
    vec3 _20940;
    if (_17114 < 0.9900000095367431640625)
    {
        vec4 _23875 = vec4(_16230.xyz, 1.0);
        _20940 = _16305 + (vec3(dot(PerViewLightingConstantBufferGpu_t._m5._m0[0].xyzw, _23875), dot(PerViewLightingConstantBufferGpu_t._m5._m0[1].xyzw, _23875), dot(PerViewLightingConstantBufferGpu_t._m5._m0[2].xyzw, _23875)) * (1.0 - _17114));
    }
    else
    {
        _20940 = _16305;
    }
    bvec4 _24465 = notEqual(PerViewConstantBufferCsgo_t._m1, ivec4(0));
    float _21710;
    if (_24465.x)
    {
        vec3 _11394 = _24347.xyz;
        vec2 _11088 = ((floor(_21678.xy * PerViewConstantBufferCsgo_t._m14) * PerViewConstantBufferCsgo_t._m13.xy) + (PerViewConstantBufferCsgo_t._m13.xy * 0.5)).xy;
        vec4 _18418 = textureGather(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m7], g_bindless_Sampler[_Globals_.g_sCookieSampler]), _11088).xyzw - _21678.zzzz;
        float _18579 = _18418.w;
        float _12013 = _18418.z;
        bool _12285 = abs(_12013) < _18579;
        vec2 _23168;
        if (_12285)
        {
            _23168 = vec2(PerViewConstantBufferCsgo_t._m13.x, 0.0);
        }
        else
        {
            _23168 = vec2(0.0);
        }
        float _20965 = _12285 ? _12013 : _18579;
        float _15372 = _18418.x;
        bool _12286 = abs(_15372) < _20965;
        vec2 _23169;
        if (_12286)
        {
            _23169 = vec2(0.0, PerViewConstantBufferCsgo_t._m13.y);
        }
        else
        {
            _23169 = _23168;
        }
        vec4 _10010 = normalize(vec4(PerViewLightingConstantBufferGpu_t._m7.x * fma(dot(_7748, normalize(vec3(PerViewLightingConstantBufferGpu_t._m6._m0[0].xy, 0.25))), 0.5, 0.5), PerViewLightingConstantBufferGpu_t._m7.y * fma(dot(_7748, normalize(vec3(PerViewLightingConstantBufferGpu_t._m6._m0[1].xy, 0.25))), 0.5, 0.5), PerViewLightingConstantBufferGpu_t._m7.z * fma(dot(_7748, normalize(vec3(PerViewLightingConstantBufferGpu_t._m6._m0[2].xy, 0.25))), 0.5, 0.5), PerViewLightingConstantBufferGpu_t._m7.w * fma(dot(_7748, normalize(vec3(PerViewLightingConstantBufferGpu_t._m6._m0[3].xy, 0.25))), 0.5, 0.5)));
        vec4 _13232 = max(vec4(dot(PerViewLightingConstantBufferGpu_t._m6._m0[0].xyz, _11394), dot(PerViewLightingConstantBufferGpu_t._m6._m0[1].xyz, _11394), dot(PerViewLightingConstantBufferGpu_t._m6._m0[2].xyz, _11394), dot(PerViewLightingConstantBufferGpu_t._m6._m0[3].xyz, _11394)).xyzw, vec4(0.0)) * normalize(saturate(((_10010 - vec4(max(max(_10010.x, _10010.y), max(_10010.z, _10010.w)))) + vec4(0.20000000298023223876953125)) * vec4(5.0)));
        _21710 = (1.0 / (dot(_13232, vec4(1.0)) + PerViewLightingConstantBufferGpu_t._m8.x)) * (PerViewLightingConstantBufferGpu_t._m8.x + dot(_13232, textureLod(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m6], g_bindless_Sampler[_Globals_.g_sPointClamp]), (_11088 + mix(_23169, PerViewConstantBufferCsgo_t._m13.xy, bvec2(abs(_18418.y) < (_12286 ? _15372 : _20965))).xy).xy, 0.0)));
    }
    else
    {
        _21710 = 1.0;
    }
    float _21711;
    if (notEqual(PerViewConstantBufferCsgo_t._m0, ivec4(0)).w)
    {
        _21711 = _21710 * textureLod(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m8], g_bindless_Sampler[_Globals_.g_sUserConfig]), (_21678.xy * PerViewConstantBuffer_t._m2.xy).xy, 0.0).x;
    }
    else
    {
        _21711 = _21710;
    }
    vec3 _11395 = _16230.xyz;
    float _8566 = dot(PerViewLightingConstantBufferGpu_t._m18.xyz, _11395);
    float _14808 = 1.0 - dot(_13140, PerViewLightingConstantBufferGpu_t._m20);
    bool _12893;
    if (_8566 > 0.0)
    {
        _12893 = _14808 > 0.0;
    }
    else
    {
        _12893 = false;
    }
    float _11313;
    SPIRV_CROSS_BRANCH
    if (_12893)
    {
        float _12506;
        SPIRV_CROSS_BRANCH
        if (PerViewLightingConstantBufferGpu_t._m21 != 0)
        {
            int _23989;
            int _10191;
            float _13144;
            vec3 _14976;
            int _13039 = 0;
            for (;;)
            {
                if (!(_13039 < PerViewLightingConstantBufferGpu_t._m21))
                {
                    _13144 = 1.0;
                    _14976 = vec3(0.0);
                    _10191 = -1;
                    break;
                }
                vec4 _18322 = vec4(input_0.xyz, 1.0) * PerViewLightingConstantBufferGpu_t._m28._m0[_13039];
                float _12779 = _18322.x;
                if (max(abs(_12779), abs(_18322.y)) < PerViewLightingConstantBufferGpu_t._m23[_13039])
                {
                    vec3 _19470 = vec3(_12779, _18322.yz);
                    vec2 _24804 = _19470.xy;
                    vec2 _22193 = vec2(1.0) - saturate((abs(_24804) * vec2(PerViewLightingConstantBufferGpu_t._m25)) + vec2(PerViewLightingConstantBufferGpu_t._m24));
                    vec2 _20561 = (_24804 * PerViewLightingConstantBufferGpu_t._m29._m0[_13039].zw) + PerViewLightingConstantBufferGpu_t._m29._m0[_13039].xy;
                    vec3 _20488 = _19470;
                    _20488.x = _20561.x;
                    _20488.y = _20561.y;
                    _13144 = saturate(_22193.x * _22193.y);
                    _14976 = _20488;
                    _10191 = _13039;
                    break;
                }
                _23989 = _13039 + 1;
                _13039 = _23989;
                continue;
            }
            float _21712;
            if (_10191 >= 0)
            {
                vec2 _7045;
                vec2 _7046;
                vec2 _7735;
                float _8969;
                float _8970;
                float _15996;
                float _17299;
                vec2 _18870;
                vec4 _20581;
                vec4 _24370;
                uint _24711;
                float _23727;
                do
                {
                    float _21452 = saturate(_14976.z + PerViewLightingConstantBufferGpu_t._m22);
                    _20581 = PerViewLightingConstantBufferGpu_t._m0;
                    _24370 = PerViewLightingConstantBufferGpu_t._m1;
                    _24711 = _Globals_.g_tShadowDepthBufferCmpSampler;
                    _17299 = PerViewLightingConstantBufferGpu_t._m2.z;
                    _15996 = PerViewLightingConstantBufferGpu_t._m3.z;
                    _18870 = vec2(_17299, _15996);
                    _8969 = PerViewLightingConstantBufferGpu_t._m2.y;
                    _7045 = vec2(_8969, _15996);
                    _8970 = PerViewLightingConstantBufferGpu_t._m3.y;
                    _7046 = vec2(_17299, _8970);
                    _7735 = vec2(_8969, _8970);
                    float _15310 = dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + _18870).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + _7045).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + _7046).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + _7735).xy, _21452), 0.0)).xyzw, vec4(0.25));
                    bool _12894;
                    if (_15310 == 0.0)
                    {
                        _12894 = true;
                    }
                    else
                    {
                        _12894 = _15310 == 1.0;
                    }
                    if (_12894)
                    {
                        _23727 = _15310;
                        break;
                    }
                    _23727 = ((_15310 * (_20581.w * 4.0)) + dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + vec2(_17299, 0.0)).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + vec2(_8969, 0.0)).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + vec2(0.0, _8970)).xy, _21452), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_14976.xy + vec2(0.0, _15996)).xy, _21452), 0.0)).xyzw, _24370.xxxx)) + (textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3(_14976.xy, _21452), 0.0) * _24370.y);
                    break;
                } while(false);
                float _12504;
                SPIRV_CROSS_BRANCH
                if (_13144 < 1.0)
                {
                    float _7934;
                    if (_10191 < (PerViewLightingConstantBufferGpu_t._m21 - 1))
                    {
                        int _15335 = _10191 + 1;
                        vec4 _19671 = vec4(input_0.xyz, 1.0) * PerViewLightingConstantBufferGpu_t._m28._m0[_15335];
                        vec2 _20562 = (_19671.xy * PerViewLightingConstantBufferGpu_t._m29._m0[_15335].zw) + PerViewLightingConstantBufferGpu_t._m29._m0[_15335].xy;
                        vec3 _20489;
                        _20489.x = _20562.x;
                        _20489.y = _20562.y;
                        float _12503;
                        do
                        {
                            float _20322 = saturate(_19671.z + PerViewLightingConstantBufferGpu_t._m22);
                            float _15311 = dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + _18870).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + _7045).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + _7046).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + _7735).xy, _20322), 0.0)).xyzw, vec4(0.25));
                            bool _12895;
                            if (_15311 == 0.0)
                            {
                                _12895 = true;
                            }
                            else
                            {
                                _12895 = _15311 == 1.0;
                            }
                            if (_12895)
                            {
                                _12503 = _15311;
                                break;
                            }
                            _12503 = ((_15311 * (_20581.w * 4.0)) + dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + vec2(_17299, 0.0)).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + vec2(_8969, 0.0)).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + vec2(0.0, _8970)).xy, _20322), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3((_20489.xy + vec2(0.0, _15996)).xy, _20322), 0.0)).xyzw, _24370.xxxx)) + (textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_24711]), vec3(_20489.xy, _20322), 0.0) * _24370.y);
                            break;
                        } while(false);
                        _7934 = _12503;
                    }
                    else
                    {
                        _7934 = 1.0;
                    }
                    _12504 = mix(_7934, _23727, _13144);
                }
                else
                {
                    _12504 = _23727;
                }
                _21712 = _12504;
            }
            else
            {
                _21712 = 1.0;
            }
            float _13279 = mix(_21712, 1.0, saturate((distance(_21379, PerViewConstantBuffer_t._m3) * PerViewLightingConstantBufferGpu_t._m27) + PerViewLightingConstantBufferGpu_t._m26));
            float _12505;
            if (_24465.y)
            {
                _12505 = min(_13279, textureLod(sampler2D(g_bindless_Texture2D_float4[PerViewConstantBufferCsgo_t._m9], g_bindless_Sampler[_Globals_.g_sTrilinearClamp]), (_21678.xy * PerViewConstantBuffer_t._m2.xy).xy, 0.0).z);
            }
            else
            {
                _12505 = _13279;
            }
            _12506 = _12505;
        }
        else
        {
            _12506 = 1.0;
        }
        _11313 = _12506;
    }
    else
    {
        _11313 = 1.0;
    }
    float _24154 = _11313 * _14808;
    vec3 _9716;
    vec3 _24878;
    SPIRV_CROSS_BRANCH
    if ((_8566 * _24154) > 0.0)
    {
        float _11797 = max(0.0, dot(_16230.xyz, PerViewLightingConstantBufferGpu_t._m18.xyz));
        vec2 _9840 = max(_11004, vec2(PerViewLightingConstantBufferGpu_t._m18.w));
        vec3 _21889 = (-normalize(_10061.xyz - PerViewConstantBuffer_t._m3.xyz)).xyz;
        vec3 _12281 = normalize(PerViewLightingConstantBufferGpu_t._m18.xyz + _21889).xyz;
        vec3 _19012 = mix(_17892, _11395, bvec3(all(equal(_17892, vec3(1.0))))).xyz;
        float _12386 = dot(_12281, _19012);
        vec3 _22995 = _12351.xyz;
        float _9850 = _9840.x;
        float _25211 = _9850 * _9850;
        float _24198 = _25211 / (((_12386 * _12386) * ((_25211 * _25211) - 1.0)) + 1.0);
        float _16150 = _9850 + 1.0;
        float _6835 = (_16150 * _16150) * 0.125;
        float _19569 = 1.0 - _6835;
        vec3 _16808 = (PerViewLightingConstantBufferGpu_t._m19.xyz * _24154).xyz;
        _9716 = PerViewLightingConstantBufferGpu_t._m9.xyz + (vec3(_11797).xyz * _16808);
        _24878 = (((_22995 + ((vec3(1.0) - _22995) * pow(max(9.9999999747524270787835121154785e-07, 1.0 - max(0.0, dot(PerViewLightingConstantBufferGpu_t._m18.xyz, _12281))), 5.0))) * ((_24198 * _24198) / ((4.0 * ((_11797 * _19569) + _6835)) * ((max(0.0, dot(_19012, _21889)) * _19569) + _6835)))).xyz * _11797).xyz * _16808;
    }
    else
    {
        _9716 = PerViewLightingConstantBufferGpu_t._m9.xyz;
        _24878 = vec3(0.0);
    }
    bvec4 _24467 = notEqual(PerViewConstantBufferCsgo_t._m2, ivec4(0));
    bool _20061 = _24467.x;
    vec4 _20617;
    if (_20061)
    {
        vec4 _18621 = vec4(_21379, 1.0).xyzw * PerViewConstantBufferCsgo_t._m12;
        float _20176 = _18621.w;
        vec2 _11415 = _18621.xy / vec2(_20176);
        vec4 _6651;
        _6651.x = clamp(((_11415.x + 1.0) * PerViewConstantBuffer_t._m1.x) * 0.5, 0.0, PerViewConstantBuffer_t._m1.x - 1.0);
        _6651.y = clamp(((1.0 - _11415.y) * PerViewConstantBuffer_t._m1.y) * 0.5, 0.0, PerViewConstantBuffer_t._m1.y - 1.0);
        _6651.w = _20176;
        _20617 = _6651;
    }
    else
    {
        _20617 = _21678;
    }
    uvec2 _6815 = uvec2(_20617.xy - PerViewConstantBuffer_t._m0.xy) >> _7663;
    uint _12131 = PerViewLightingConstantBufferGpu_t._m10.y + (((_6815.y * PerViewLightingConstantBufferGpu_t._m13.y) + _6815.x) * PerViewLightingConstantBufferGpu_t._m10.z);
    uint _23394 = PerViewLightingConstantBufferGpu_t._m10.x + (uint(clamp(_20617.w * PerViewLightingConstantBufferGpu_t._m14.x, 0.0, PerViewLightingConstantBufferGpu_t._m14.y)) * PerViewLightingConstantBufferGpu_t._m10.z);
    vec3 _13145;
    vec3 _16325;
    _13145 = _9716;
    _16325 = _24878;
    uint _21567;
    vec3 _13146;
    vec3 _16326;
    uint _17020 = 0u;
    for (;;)
    {
        if (!(_17020 < PerViewLightingConstantBufferGpu_t._m10.z))
        {
            break;
        }
        uint _14477 = subgroupOr(g_CullBits_1._m0[_12131 + _17020] & g_CullBits_1._m0[_23394 + _17020]);
        _13146 = _16325;
        _16326 = _13145;
        uint _20344;
        vec3 _13212;
        vec3 _15670;
        uint _17021 = _14477;
        for (;;)
        {
            if (!(_17021 != 0u))
            {
                break;
            }
            int _12610 = int(uint(findLSB(_17021)) + (_17020 * 32u));
            _20344 = _17021 & (_17021 - 1u);
            do
            {
                vec4 _24894 = g_BarnLights_1._m0[_12610]._m0 * vec4(input_0.xyz, 1.0);
                vec3 _10521 = _24894.xyz / vec3(_24894.w);
                vec4 _22905;
                _22905.x = _10521.x;
                _22905.y = _10521.y;
                float _21775 = _10521.z;
                _22905.z = _21775;
                vec3 _21642 = _22905.xyz;
                bool _7425;
                if (all(greaterThan(_22905.xyz, vec3(-1.0, -1.0, 0.0))))
                {
                    _7425 = all(lessThan(_22905.xyz, vec3(1.0)));
                }
                else
                {
                    _7425 = false;
                }
                bool _12896;
                if (!_7425)
                {
                    _12896 = true;
                }
                else
                {
                    _12896 = !all(lessThanEqual(abs((g_BarnLights_1._m0[_12610]._m15 * vec4(input_0.xyz, 1.0)).xyz), vec3(1.0)));
                }
                if (_12896)
                {
                    _13212 = _13146;
                    _15670 = _16326;
                    break;
                }
                float _23572 = 2.0 * g_BarnLights_1._m0[_12610]._m5.y;
                float _18492 = (2.0 * g_BarnLights_1._m0[_12610]._m5.z) * g_BarnLights_1._m0[_12610]._m5.z;
                float _14805 = 2.0 * g_BarnLights_1._m0[_12610]._m5.x;
                float _9058 = _14805 * g_BarnLights_1._m0[_12610]._m5.y;
                float _17331 = 2.0 * g_BarnLights_1._m0[_12610]._m5.w;
                float _19825 = _17331 * g_BarnLights_1._m0[_12610]._m5.z;
                vec3 _16268 = vec3(_9058 - _19825, (1.0 - (_14805 * g_BarnLights_1._m0[_12610]._m5.x)) - _18492, (_23572 * g_BarnLights_1._m0[_12610]._m5.z) + (_17331 * g_BarnLights_1._m0[_12610]._m5.x)) * g_BarnLights_1._m0[_12610]._m6.z;
                float _21318;
                if (g_BarnLights_1._m0[_12610]._m3.z > 0.0)
                {
                    _21318 = smoothstep(0.0, 1.0, _21775 * g_BarnLights_1._m0[_12610]._m3.z);
                }
                else
                {
                    _21318 = 1.0;
                }
                float _19667;
                if (g_BarnLights_1._m0[_12610]._m3.w > 0.0)
                {
                    _19667 = _21318 * smoothstep(0.0, 1.0, (1.0 - _21775) * g_BarnLights_1._m0[_12610]._m3.w);
                }
                else
                {
                    _19667 = _21318;
                }
                vec3 _11181;
                float _11633;
                if (g_BarnLights_1._m0[_12610]._m2.w != 0.0)
                {
                    vec3 _10017 = g_BarnLights_1._m0[_12610]._m2.xyz - input_0.xyz;
                    float _18345 = dot(_10017, _10017);
                    float _17647 = sqrt(_18345);
                    vec3 _20958 = _10017 - _16268;
                    vec3 _10210;
                    do
                    {
                        vec3 _20229 = (_10017 + _16268) - _20958;
                        float _25105 = dot(-_20958, _20229);
                        if (_25105 <= 0.0)
                        {
                            _10210 = _20958;
                            break;
                        }
                        else
                        {
                            _10210 = _20958 + (_20229 * min(1.0, _25105 / dot(_20229, _20229)));
                            break;
                        }
                        break; // unreachable workaround
                    } while(false);
                    _11181 = _10017 / vec3(_17647);
                    _11633 = ((_19667 * (g_BarnLights_1._m0[_12610]._m2.w / max(_18345, g_BarnLights_1._m0[_12610]._m2.w))) * smoothstep(0.0, 1.0, g_BarnLights_1._m0[_12610]._m3.x + (g_BarnLights_1._m0[_12610]._m3.y * _17647))) * saturate(g_BarnLights_1._m0[_12610]._m6.x + (g_BarnLights_1._m0[_12610]._m6.y * dot(vec3((1.0 - (_23572 * g_BarnLights_1._m0[_12610]._m5.y)) - _18492, _9058 + _19825, (_14805 * g_BarnLights_1._m0[_12610]._m5.z) - (_17331 * g_BarnLights_1._m0[_12610]._m5.y)), normalize(_10210))));
                }
                else
                {
                    _11181 = g_BarnLights_1._m0[_12610]._m2.xyz;
                    _11633 = _19667;
                }
                vec3 _17828 = (g_BarnLights_1._m0[_12610]._m4.xyz * (1.0 - dot(_13140, g_BarnLights_1._m0[_12610]._m10))).xyz * _11633;
                bool _24419;
                if (g_BarnLights_1._m0[_12610]._m8.z > 0.0)
                {
                    _24419 = !_20061;
                }
                else
                {
                    _24419 = false;
                }
                vec3 _21548;
                SPIRV_CROSS_BRANCH
                if (g_BarnLights_1._m0[_12610]._m4.w == 0.0)
                {
                    float _10342;
                    do
                    {
                        vec2 _22154 = abs(_22905.xy);
                        if (g_BarnLights_1._m0[_12610]._m9.z == 0.0)
                        {
                            _10342 = smoothstep(1.0, g_BarnLights_1._m0[_12610]._m9.x, _22154.x) * smoothstep(1.0, g_BarnLights_1._m0[_12610]._m9.y, _22154.y);
                            break;
                        }
                        else
                        {
                            float _11473 = _22154.x;
                            float _15266 = 2.0 / g_BarnLights_1._m0[_12610]._m9.z;
                            float _15020 = _22154.y;
                            float _23041 = (-0.5) * g_BarnLights_1._m0[_12610]._m9.z;
                            float _11981 = (g_BarnLights_1._m0[_12610]._m9.x * g_BarnLights_1._m0[_12610]._m9.y) * pow(max(pow(g_BarnLights_1._m0[_12610]._m9.y * _11473, _15266) + pow(g_BarnLights_1._m0[_12610]._m9.x * _15020, _15266), 1.1754943508222875079687365372222e-38), _23041);
                            float _16524 = pow(max(pow(_11473, _15266) + pow(_15020, _15266), 1.1754943508222875079687365372222e-38), _23041);
                            if (_11981 < _16524)
                            {
                                _10342 = smoothstep(_16524, _11981, 1.0);
                                break;
                            }
                            else
                            {
                                _10342 = float(_16524 > 1.0);
                                break;
                            }
                            break; // unreachable workaround
                        }
                        break; // unreachable workaround
                    } while(false);
                    _21548 = _17828.xyz * _10342;
                }
                else
                {
                    vec3 _12507;
                    if (g_BarnLights_1._m0[_12610]._m4.w < 0.0)
                    {
                        vec4 _17795 = vec4(-g_BarnLights_1._m0[_12610]._m5.xyz, g_BarnLights_1._m0[_12610]._m5.w);
                        vec4 _19008 = _17795.xyzw * vec4(-1.0, -1.0, -1.0, 1.0);
                        vec3 _24989 = _19008.xyz;
                        vec3 _23629 = vec4((-_11181).xyz, 0.0).xyz;
                        float _15157 = -dot(_23629, _24989);
                        vec3 _20481 = vec4((_23629 * _19008.w) + cross(_23629, _24989), _15157).xyz;
                        vec3 _23593 = _17795.xyz;
                        vec3 _12170 = ((_20481 * g_BarnLights_1._m0[_12610]._m5.w) + (_23593 * _15157)) + cross(_23593, _20481);
                        vec3 _14081 = vec3(vec2(atan(_12170.y, -_12170.x) * 0.15915493667125701904296875, acos(_12170.z) * 0.3183098733425140380859375), -g_BarnLights_1._m0[_12610]._m4.w);
                        vec2 _20564 = (_14081.xy * g_BarnLights_1._m0[_12610]._m9.zw) + g_BarnLights_1._m0[_12610]._m9.xy;
                        vec3 _20491 = _14081;
                        _20491.x = _20564.x;
                        _20491.y = _20564.y;
                        _12507 = _17828.xyz * textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightingConstantBufferGpu_t._m31], g_bindless_Sampler[_Globals_.g_sTrilinearWrap]), _20491.xyz, 0.0).xyz;
                    }
                    else
                    {
                        vec3 _13791 = vec3(fma(_22905.xy, vec2(0.5, -0.5), vec2(0.5)), g_BarnLights_1._m0[_12610]._m4.w);
                        vec2 _20563 = (_13791.xy * g_BarnLights_1._m0[_12610]._m9.zw) + g_BarnLights_1._m0[_12610]._m9.xy;
                        vec3 _20490 = _13791;
                        _20490.x = _20563.x;
                        _20490.y = _20563.y;
                        _12507 = _17828.xyz * textureLod(sampler3D(g_bindless_Texture3D_float4[PerViewLightingConstantBufferGpu_t._m31], g_bindless_Sampler[_Globals_.g_sCookieSampler]), _20490.xyz, 0.0).xyz;
                    }
                    _21548 = _12507;
                }
                if (all(equal(_21548.xyz, vec3(0.0))))
                {
                    _13212 = _13146;
                    _15670 = _16326;
                    break;
                }
                vec3 _22671;
                if (_24419)
                {
                    vec3 _19629;
                    if ((g_BarnLights_1._m0[_12610]._m13 & 4u) != 0u)
                    {
                        vec2 _6281 = _22905.yx * vec2(1.0, -1.0);
                        vec3 _23714 = _21642;
                        _23714.x = _6281.x;
                        _23714.y = _6281.y;
                        _19629 = _23714;
                    }
                    else
                    {
                        _19629 = _21642;
                    }
                    float _24972;
                    do
                    {
                        float _21462 = saturate(_19629.z + PerViewLightingConstantBufferGpu_t._m22);
                        vec2 _10393 = vec3(fma(_19629.xy, g_BarnLights_1._m0[_12610]._m8.zw, g_BarnLights_1._m0[_12610]._m8.xy), _19629.z).xy;
                        float _15312 = dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.z, PerViewLightingConstantBufferGpu_t._m3.z)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.y, PerViewLightingConstantBufferGpu_t._m3.z)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.z, PerViewLightingConstantBufferGpu_t._m3.y)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.y, PerViewLightingConstantBufferGpu_t._m3.y)).xy, _21462), 0.0)).xyzw, vec4(0.25));
                        bool _12897;
                        if (_15312 == 0.0)
                        {
                            _12897 = true;
                        }
                        else
                        {
                            _12897 = _15312 == 1.0;
                        }
                        if (_12897)
                        {
                            _24972 = _15312;
                            break;
                        }
                        _24972 = ((_15312 * (PerViewLightingConstantBufferGpu_t._m0.w * 4.0)) + dot(vec4(textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.z, 0.0)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(PerViewLightingConstantBufferGpu_t._m2.y, 0.0)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(0.0, PerViewLightingConstantBufferGpu_t._m3.y)).xy, _21462), 0.0), textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3((_10393 + vec2(0.0, PerViewLightingConstantBufferGpu_t._m3.z)).xy, _21462), 0.0)).xyzw, PerViewLightingConstantBufferGpu_t._m1.xxxx)) + (textureLod(sampler2DShadow(g_bindless_Texture2D_float4[PerViewLightingConstantBufferGpu_t._m30], g_bindless_Sampler_1[_Globals_.g_tShadowDepthBufferCmpSampler]), vec3(_10393, _21462), 0.0) * PerViewLightingConstantBufferGpu_t._m1.y);
                        break;
                    } while(false);
                    vec3 _19878 = _21548.xyz * mix(1.0, _24972, g_BarnLights_1._m0[_12610]._m12);
                    if (all(equal(_19878.xyz, vec3(0.0))))
                    {
                        _13212 = _13146;
                        _15670 = _16326;
                        break;
                    }
                    _22671 = _19878;
                }
                else
                {
                    _22671 = _21548;
                }
                float _11799 = max(0.0, dot(_16230.xyz, _11181.xyz));
                vec2 _9841 = max(_11004, vec2(g_BarnLights_1._m0[_12610]._m11));
                vec3 _21890 = (-normalize(_10061.xyz - PerViewConstantBuffer_t._m3.xyz)).xyz;
                vec3 _12282 = normalize(_11181.xyz + _21890).xyz;
                vec3 _19014 = mix(_17892, _11395, bvec3(all(equal(_17892, vec3(1.0))))).xyz;
                float _12387 = dot(_12282, _19014);
                vec3 _22996 = _12351.xyz;
                float _9851 = _9841.x;
                float _25213 = _9851 * _9851;
                float _24199 = _25213 / (((_12387 * _12387) * ((_25213 * _25213) - 1.0)) + 1.0);
                float _16151 = _9851 + 1.0;
                float _6836 = (_16151 * _16151) * 0.125;
                float _19571 = 1.0 - _6836;
                _13212 = _13146.xyz + ((((_22996 + ((vec3(1.0) - _22996) * pow(max(9.9999999747524270787835121154785e-07, 1.0 - max(0.0, dot(_11181.xyz, _12282))), 5.0))) * ((_24199 * _24199) / ((4.0 * ((_11799 * _19571) + _6836)) * ((max(0.0, dot(_19014, _21890)) * _19571) + _6836)))).xyz * _11799).xyz * _22671.xyz);
                _15670 = _16326.xyz + (vec3(_11799).xyz * _22671.xyz);
                break;
            } while(false);
            _13146 = _13212;
            _16326 = _15670;
            _17021 = _20344;
            continue;
        }
        _21567 = _17020 + 1u;
        _13145 = _16326;
        _16325 = _13146;
        _17020 = _21567;
        continue;
    }
    vec3 _19128 = _10061.xyz;
    vec3 _10145 = normalize(_19128 - PerViewConstantBuffer_t._m3.xyz);
    vec3 _19257 = -_10145;
    float _17138 = _11004.x + _11004.y;
    float _19582 = _17138 * _17138;
    float _17751 = dot(_11004.xy, vec2(0.5));
    vec3 _6520 = _17892.xyz;
    vec3 _19081 = _17892.xyz;
    float _23571 = PerViewLightingConstantBufferGpu_t._m15.y * sqrt(_17751);
    float _17225 = _17751 * _17751;
    float _20711 = saturate(1.0 - _17225);
    vec3 _7292 = normalize(mix(_6520, reflect(_10145.xyz, _19081).xyz, vec3(_20711 * (sqrt(_20711) + _17225))));
    uint _12111 = PerViewLightingConstantBufferGpu_t._m11.y + (_7519 * PerViewLightingConstantBufferGpu_t._m11.z);
    uint _23395 = PerViewLightingConstantBufferGpu_t._m11.x + (_6271 * PerViewLightingConstantBufferGpu_t._m11.z);
    vec4 _13148;
    float _16308;
    vec3 _17115;
    _13148 = vec4(0.0);
    _16308 = 0.00999999977648258209228515625;
    _17115 = vec3(0.0);
    uint _8898;
    vec4 _13154;
    vec3 _14892;
    float _16310;
    bool _18361;
    uint _17023 = 0u;
    bool _17135 = false;
    for (;;)
    {
        bool _12898;
        if (_17023 < PerViewLightingConstantBufferGpu_t._m11.z)
        {
            _12898 = !_17135;
        }
        else
        {
            _12898 = false;
        }
        if (!_12898)
        {
            break;
        }
        uint _14478 = subgroupOr(g_CullBits_1._m0[_12111 + _17023] & g_CullBits_1._m0[_23395 + _17023]);
        vec3 _13149;
        vec4 _16309;
        _13149 = _17115;
        _16309 = _13148;
        uint _10158;
        vec3 _13150;
        vec4 _16382;
        float _16480;
        uint _17024 = _14478;
        float _17136 = _16308;
        for (;;)
        {
            if (!(_17024 != 0u))
            {
                _13154 = _16309;
                _16310 = _17136;
                _14892 = _13149;
                _18361 = _17135;
                break;
            }
            uint _18156 = uint(findLSB(_17024));
            int _12611 = int(_18156 + (_17023 * 32u));
            _10158 = _17024 & (_17024 - 1u);
            vec3 _24590 = PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m0 * vec4(_19128, 1.0);
            vec3 _7749 = _24590.xyz;
            vec3 _8794 = saturate((_7749 - PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m1) * PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m5.xyz);
            vec3 _19653 = saturate((PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m3 - _7749) * PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m5.xyz);
            float _17267 = min(min(_8794.x, min(_8794.y, _8794.z)), min(_19653.x, min(_19653.y, _19653.z)));
            if (_17267 == 0.0)
            {
                _13150 = _13149;
                _16382 = _16309;
                _16480 = _17136;
                _13149 = _13150;
                _16309 = _16382;
                _17136 = _16480;
                _17024 = _10158;
                continue;
            }
            vec3 _24234 = _24590.xyz;
            vec3 _7648 = (PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m0 * vec4(_7292.xyz, 0.0)).xyz;
            vec3 _11253 = max(((PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m3.xyz - _24234) / _7648).xyz, ((PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m1.xyz - _24234) / _7648).xyz);
            float _11076 = ((_17267 * _17267) * (((-2.0) * _17267) + 3.0)) * (1.0 - _17136);
            float _13713 = _17136 + _11076;
            vec3 _15431 = _13149 + ((textureLod(samplerCubeArray(g_bindless_TextureCubeArray[PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m4], g_bindless_Sampler[_Globals_.g_sTrilinearWrap]), vec4(mix(_24234 + (_7648 * abs(min(_11253.x, min(_11253.y, _11253.z)))), _7648, vec3(_17751)).xyz, float(PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m2)), _23571).xyz * PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m6) * _11076);
            vec4 _7460 = _16309 + (PerViewLightingConstantBufferGpu_t._m16._m0[_12611]._m7 * _11076);
            if (_13713 > 0.9900000095367431640625)
            {
                _13154 = _7460;
                _16310 = _13713;
                _14892 = _15431;
                _18361 = true;
                break;
            }
            _13150 = _15431;
            _16382 = _7460;
            _16480 = _13713;
            _13149 = _13150;
            _16309 = _16382;
            _17136 = _16480;
            _17024 = _10158;
            continue;
        }
        _8898 = _17023 + 1u;
        _13148 = _13154;
        _16308 = _16310;
        _17115 = _14892;
        _17135 = _18361;
        _17023 = _8898;
        continue;
    }
    vec4 _11487 = textureLod(sampler2DArray(g_bindless_Texture2DArray_float4[PerViewConstantBufferCsgo_t._m4], g_bindless_Sampler[_Globals_.g_sBilinearClamp]), vec3((vec2(_17751, sqrt(1.0 - max(0.0, dot(_19257.xyz, _6520)))) * 0.984375) + vec2(0.0078125), 1.0).xyz, 0.0);
    vec3 _7300 = mix(_11487.xxx, _11487.yyy, _12351);
    float _21809 = 1.0 - _11487.y;
    vec3 _15517 = _12351 + ((vec3(1.0) - _12351) * vec3(0.0476190485060214996337890625));
    vec3 _23208 = ((_7300 * _15517) / (vec3(1.0) - (_15517 * _21809))) * _21809;
    vec3 _13436 = vec3(_21711 * _19068.x).xyz;
    vec3 _22686 = (_13145.xyz + ((_20940 * (vec3(1.0) - (_7300 + _23208))).xyz * _13436).xyz) * (_13138.xyz * (1.0 - _24595)).xyz;
    float _12931 = _22686.x;
    vec4 _11204 = vec4(_12931, _22686.yz, input_3.w);
    _11204.x = _12931;
    _11204.y = _22686.y;
    _11204.z = _22686.z;
    vec3 _15752 = _11204.xyz + ((_16325 * (vec3(1.0) + (_12351 * ((0.125 * (_19582 * _19582)) * saturate(dot(_17892, _19257)))))).xyz * _13436).xyz;
    vec4 _20492 = _11204;
    _20492.x = _15752.x;
    _20492.y = _15752.y;
    _20492.z = _15752.z;
    vec3 _15733 = _20492.xyz + ((((_17115 / vec3(_16308)).xyz * min(dot(_20940.xyz, vec3(0.2125000059604644775390625, 0.7153999805450439453125, 0.07209999859333038330078125)) / dot(vec4(_19081, 1.0), (_13148 / vec4(_16308)).xyzw), max((_17751 * PerViewLightingConstantBufferGpu_t._m4.x) + PerViewLightingConstantBufferGpu_t._m4.y, 1.0))).xyz * (_7300 + _23208)).xyz * _13436).xyz;
    vec4 _13888 = _20492;
    _13888.x = _15733.x;
    _13888.y = _15733.y;
    _13888.z = _15733.z;
    vec4 _6805;
    if (_Globals_.g_bFogEnabled != 0)
    {
        vec3 _21493;
        vec3 _6538 = _21379 - PerViewConstantBuffer_t._m3.xyz;
        vec3 _9057 = _6538.xyz;
        vec3 _19340;
        do
        {
            _21493 = _6538.xyz;
            bool _12899;
            if (dot(_21493, _21493) > PerViewConstantBufferCsgo_t._m18.x)
            {
                _12899 = (_10061.z * PerViewConstantBufferCsgo_t._m18.z) < PerViewConstantBufferCsgo_t._m18.y;
            }
            else
            {
                _12899 = false;
            }
            SPIRV_CROSS_BRANCH
            if (_12899)
            {
                vec2 _9342 = saturate(PerViewConstantBufferCsgo_t._m15.xy + (PerViewConstantBufferCsgo_t._m15.zw * vec2(length(_21493), _10061.z)));
                float _12872 = (pow(_9342.x, PerViewConstantBufferCsgo_t._m16.x) * pow(_9342.y, PerViewConstantBufferCsgo_t._m16.y)) * PerViewConstantBufferCsgo_t._m17.w;
                _19340 = mix(_13888.xyz, vec4(PerViewConstantBufferCsgo_t._m17.xyz, _12872).xyz, vec3(_12872));
                break;
            }
            _19340 = _13888.xyz;
            break;
        } while(false);
        vec4 _23944 = _13888;
        _23944.x = _19340.x;
        _23944.y = _19340.y;
        _23944.z = _19340.z;
        vec3 _19341;
        do
        {
            bool _12900;
            if (dot(_9057, _9057) > PerViewConstantBufferCsgo_t._m22.x)
            {
                _12900 = (PerViewConstantBufferCsgo_t._m22.z * _10061.z) < PerViewConstantBufferCsgo_t._m22.y;
            }
            else
            {
                _12900 = false;
            }
            if (_12900)
            {
                float _14602 = saturate(pow(max(0.0, (length(_21493) * PerViewConstantBufferCsgo_t._m19.y) + PerViewConstantBufferCsgo_t._m19.x), PerViewConstantBufferCsgo_t._m19.w)) * saturate(pow(max(0.0, (_10061.z * PerViewConstantBufferCsgo_t._m20.y) + PerViewConstantBufferCsgo_t._m20.x), PerViewConstantBufferCsgo_t._m20.z));
                float _8892 = saturate(_14602) * PerViewConstantBufferCsgo_t._m22.w;
                _19341 = mix(_23944.xyz, vec4((textureLod(samplerCube(g_bindless_TextureCube_float4[PerViewConstantBufferCsgo_t._m5], g_bindless_Sampler[_Globals_.g_sTrilinearClamp]), normalize((PerViewConstantBufferCsgo_t._m21 * vec4(_9057, 0.0)).xyz).xyz, PerViewConstantBufferCsgo_t._m20.w * saturate(1.0 - (_14602 * PerViewConstantBufferCsgo_t._m19.z))) * PerViewConstantBufferCsgo_t._m23.x).xyz, _8892).xyz, vec3(_8892));
                break;
            }
            _19341 = _23944.xyz;
            break;
        } while(false);
        _23944.x = _19341.x;
        _23944.y = _19341.y;
        _23944.z = _19341.z;
        _6805 = _23944;
    }
    else
    {
        _6805 = _13888;
    }
    output_0 = _6805;
}


