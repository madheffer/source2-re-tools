"""Collect the expression corpus for expr_native.py: every *Expression string in the decoded base-CS2 vsmart files
(tools/re/out/vsmart/**/*.vsmart.json) plus hand-written edge cases (precedence, literals, errors, components,
built-ins, folding). Variables: every identifier of the corpus not used as a call (registered as float).

    python gen_cases.py <out cases.json>
"""
import json, os, re, sys

VSMART = r"D:/_cursor projects/cs2-hammer-browser/tools/re/out/vsmart"
TYPED = {"bVar", "bOff", "i8", "i16", "i32", "u8", "u16", "u32", "v2", "v3", "c4"}

EDGE = r"""
1 + 2 * 3
(1 + 2) * 3
10 - 4 - 3
100 / 10 / 5
7 % 3
-7 % 3
7.5 % 2
1 / 0
-1 / 0
0 / 0
x / 0
2 < 3
3 < 2
2 > 3
2 <= 2
2 >= 3
1 == 1.0005
1 == 1.002
x == x + 0.0005
x != x + 0.0005
x == 1.0
1 != 2
1 && 2
0 && 2
x && 3
x && 0
0 || x
x || 3
bOff || 5
bOff && 5
!0
!5
!x
-x
- 3
-(-3)
--3
!!x
x ? 1 : 2
bOff ? 1 : 2
1 ? 2 : 3
0 ? 2 : 3
x > 1 ? x : -x
x ? y ? 1 : 2 : 3
x ? (y ? 1 : 2) : 3
(x ? 1 : 2) ? 3 : 4
a < b < c
a == b == c
1 2
1 +
+ 1
* 3
( 1
1 )
()
)
x.
x.y
v3
v3.x
v3.y
v3.z
v3.w
v3.r
v3.g
v3.b
v3.a
v3.X
v3.q
v3.xy
c4.w
c4.a
v2.y
v2.z
x.x
(x).x
(v3).x
sin(1).x
bVar
bOff
i8
i16
i32
u8
u16
u32
i8 * 2
u32 / 2
true
false
TRUE
True
pi
PI
Pi
pi * 2
true + true
sin(1)
sin(x)
cos(0.5)
tan(0.7)
asin(0.5)
acos(0.25)
atan(3)
sinh(1.5)
cosh(1.5)
tanh(0.5)
frac(3.75)
frac(-3.75)
frac(x)
saturate(1.5)
saturate(-1)
saturate(x)
floor(2.5)
floor(-2.5)
ceil(2.1)
ceil(x)
round(2.5)
round(-2.5)
round(x)
log(10)
log2(10)
log10(1000)
log10(x)
exp(1)
exp2(10)
sqrt(2)
sqrt(-1)
sqrt(x)
rsqrt(4)
rsqrt(0)
rsqrt(-4)
rsqrt(x)
sign(-3)
sign(0)
sign(5)
sign(x)
abs(-2.5)
abs(x)
pow(2, 10)
pow(x, 0.5)
min(3, 4)
max(3, 4)
min(x, y)
clamp(5, 0, 3)
clamp(-5, 0, 3)
clamp(x, 0, 3)
lerp(0, 10, 0.25)
lerp(x, y, 0.5)
smoothstep(0, 1, 0.25)
smoothstep(0, 10, x)
smoothstep(1, 1, 1)
sqr(3)
sqr(x)
deg2rad(180)
rad2deg(pi)
rad2deg(x)
length2d(3, 4)
length3d(1, 2, 2)
length2d(x, y)
SIN(1)
Sin(x)
sin()
sin(1, 2)
nosuchfunc(1)
pow(1)
clamp(1, 2)
min(1, 2, 3)
RandomFloat(1, 5)
RandomFloat(-2 * x, 2 * x)
RandomInt(1, 5)
randomfloat(1, 5)
InstanceIndex()
instanceindex()
INSTANCECOUNT()
InstanceCount() == 0
InstanceIndex
LinearScale()
LinearScale(1)
UScale() / 16
TestFold2(1, 2)
TestFold2(x, 2)
TestArgs3(1, 2, 3)
TestArgs3(x, y, 3)
nosuchvar
nosuchvar + 1
x + nosuchvar
$x
$x + 1
x + $y
"hello"
'hello'
"hello" == 1
0x10
0X1f
0x
0xg
010
08
0
00
1'000
0'7
1e3
1.5e3
1.5e-3
1.5E+2
.5
5.
5.e2
1.
1.5f
1.5.3
1e
1e+
007.5
0.5
123456789
2147483647
2147483648
99999999999
1.0000001
3.4e38
3.5e38
1e39
1e-50
x // comment
x /* block */ + 1
/* only */
// only
x /* unterminated
x # y
x @ y
x ` y
x ~ y
x ^ y
x & y
x | y
x = 1
x; y
{x}
[x]
x : y
x ? y
?x
x::y
foo::bar
::x
@x
x$
x y
x	+	y
x
+
y


"unterminated
'unterm
"a\"b"
"a\nb"
"tab\t"
'it''s'
x.1
x .x
v3 . x
v3.x.y
1.x
(1).x
f(x)
sin (1)
sin(1,)
sin(,1)
min(1,,2)
min((1,2))
max(min(1, 2), 3)
clamp(x, min(y, 2), max(y, 5))
1 ? 2 : 3 ? 4 : 5
x > 0 && y > 0 || x < 0
x > 0 || y > 0 && x < 0
!(x > 0)
-x * -y
-x ^ 2
2 * -x
2 - -x
x--y
x - - y
1 + 2 + 3 + 4 + 5 + 6 + 7 + 8 + 9 + 10
x + y + 1 + 2
1 + 2 + x
x * 0
x * 1 + 0
(1 + 2) * x
sin(1) * x
pow(2, 0.5) + x
1 < 2 && 3 < 4
x < 2 && 3 < 4
x < 2 && 3 > 4
1 && x && 0
x || y || 1
x && y && z && 1
(x && y) && z
x && (y && z)
x ? y : z
1 ? x : y
0 ? x : y
true ? x : y
x ? 1 + 2 : 3 * 4
é
x é
"é"
"""

# Cases added for the TS port's checks: AST ToString through the property error, NaN through fold and VM, lexer
# corners, V_atof rounding. Python literals (some hold CR / LF or quotes).
EDGE_EXTRA = [
    "(-x).x", "(!x).x", "(x+1).x", "(x-1).x", "(x*2).x", "(x/2).x", "(x%2).x", "(x<1).x", "(x>1).x", "(x<=1).x",
    "(x>=1).x", "(x==1).x", "(x!=1).x", "(x&&y).x", "(x||y).x", "(x?1:2).x", "(1.5).x", "(true).x", "(false).x",
    "('s').x", "(v3.y).x", "(nosuch).x", "(pi).x", "(1e40).x", "(1.0e-7).x", "(sin(x)).x", "(min(x, y)).x",
    "(x-x)/(x-x)", "-((x-x)/(x-x))", "-(0/0)", "0/0", "1/0", "-1/0", "abs(0/0)", "sign(0/0)", "min(0/0, 1)",
    "min(1, 0/0)", "max(0/0, 1)", "max(1, 0/0)", "clamp(0/0, 0, 1)", "clamp(0.5, 0/0, 1)", "clamp(0.5, 0, 0/0)",
    "saturate(0/0)", "sqrt(0/0)", "sqrt(-1)", "rsqrt(-1)", "rsqrt(0)", "sqrt(-x-1)", "rsqrt(-x-1)", "(0/0) ? 1 : 2",
    "!(0/0)", "(0/0) == (0/0)", "(0/0) != (0/0)", "(0/0) < 1", "(0/0) > 1", "(0/0) && 1", "(0/0) || 0",
    "((x-x)/(x-x)) ? 1 : 2", "!((x-x)/(x-x))", "((x-x)/(x-x)) == ((x-x)/(x-x))", "((x-x)/(x-x)) != 1",
    "((x-x)/(x-x)) && 1", "((x-x)/(x-x)) || 0", "((x-x)/(x-x)) < 1", "((x-x)/(x-x)) >= 1", "x % 0", "5 % 0",
    "pow(0/0, 0)", "pow(1, 0/0)", "pow(-8, 1/3)", "pow(-x-1, 0.5)", "frac(0/0)", "floor(0/0)", "lerp(0/0, 1, 0.5)",
    "smoothstep(0, 0, x)", "smoothstep(1, 0, 0.25)", "length2d(0/0, 1)", "length3d(x, y, 0/0)", "sqr(0/0)",
    "x == x + 0.0005", "x == x + 0.002", "x != x + 0.0005", "x && 3", "0 && x", "x || 3", "y || x", "bOff || 7",
    "bOff && 7", "x && y && 2", "x || y || 2", "(x && y) || 2", "x && (y || 2)", "x ? y : bOff ? 1 : 2",
    "1 2 3", "x & y", "x | y", '"""abc"""', '""" a\r\nb """', "'a\\'b'", '"\\101"', '"\\8"', '"a\\tb"', "x\r\ny",
    "1e5x", "0xFFFFFFFF", "0x100000000", "1''2", "x::y::z", "$", "@", "\\", ".5e", ".5e3", "1.e3", "1.", ".5",
    "1\xe9", "/*\xe9*/ 1", "// \xe9\n1", "--3", "- -3", "!!x", "!-x", "x ? y ? 1 : 2 : 3", "x ? (y ? 1 : 2) : 3",
    "x\t+\x0by", "x\x00y", "\x7f", "~x", "x^2", "[x]", "x[0]", "x;", "x,y", "#", "`", "x . y", "v3 . y", "v3.Y",
    "v3.xy", "v3.w", "c4.A", "c4.q", "v2.b", "x.x", "@x.y", "pi.x", "true.x", "sin.x", "sin", "sin()", "sin(1, 2)",
    "SIN(1)", "Pi", "TRUE", "X", "InstanceCount", "InstanceCount()", "RandomFloat(1, 5)", "RandomFloat(5, 1)",
    "TestFold2(1, 2)", "TestFold2(x, 2)", "TestFold2(1, 2) + x", "x + TestFold2(1, 2)", "TestArgs3(1, 2, 3)",
    "x + (1 + 2)", "(1 + 2) + x", "x * (2 * 3)", "(2 * 3) * x", "x ? 1 + 2 : 3 * 4", "sin(x) + sin(1)",
    "i8 + i16 + i32 + u8 + u16 + u32", "u32 * 2", "bVar + bOff", "i8 * 1.5", "v2.x + v2.y", "c4.r + c4.g + c4.b + c4.a",
    "123456789012345678901234567890", "0.1", "0.3", "1.17549435e-38", "1.4e-45", "7e-46", "3.4028235e38",
    "3.4028236e38", "3.4028235677973366e38", "16777217", "16777217.0", "1e308", "1e309", "1e-400", "1e22", "1e23",
    "9.999999999999999e22", "123.456e-2", "1e-163", "1e210", "1e304", "2147483647", "2147483648", "4294967296",
    "99999999999", "0.000001e6", "1E2", "1e+2", "1e-2", "0e0", "0.0", "00.5", "007",
    "x < y < 1", "x == y == 1", "x < y == 1", "x == y < 1", "x - y - 1", "x / y / 2", "x && y || 1",
]


def main():
    exprs, seen = [], set()
    for root, _, files in os.walk(VSMART):
        for f in sorted(files):
            if not f.endswith(".vsmart.json"):
                continue
            text = open(os.path.join(root, f), encoding="utf-8").read()
            for m in re.finditer(r'"m_[A-Za-z]*Expression[A-Za-z]*"\s*:\s*("(?:[^"\\]|\\.)*")', text):
                s = json.loads(m.group(1))
                if s not in seen:
                    seen.add(s); exprs.append(s)
    for s in EDGE.split("\n")[1:-1] + EDGE_EXTRA:
        if s not in seen:
            seen.add(s); exprs.append(s)
    for s in ["x" + " + x" * 40, "(" * 30 + "x" + ")" * 30, "-(" * 10 + "x" + ")" * 10,
              " + ".join("sin(%d)" % k for k in range(20)), " ? ".join(["x"] * 3) + " : 1 : 2"]:
        if s not in seen:
            seen.add(s); exprs.append(s)
    calls = set(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", " ".join(exprs)))
    names = []
    for s in exprs:
        for n in re.findall(r"(?<![0-9.$])\b[A-Za-z_][A-Za-z0-9_]*\b", s):
            if n.lower() in ("true", "false", "pi") or n in TYPED or n in names or n.startswith("nosuch"):
                continue
            if n in calls and not re.search(r"\b%s\b(?!\s*\()" % re.escape(n), " ".join(exprs)):
                continue
            names.append(n)
    json.dump({"vars": names, "exprs": exprs}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(len(exprs), "exprs", len(names), "vars")


if __name__ == "__main__":
    main()
