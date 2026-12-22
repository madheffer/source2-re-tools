# Generic expressions (mathlib/extended/generic_expr) — smartprops_20261124.dll

The expression language smart props use for every `m_*Expression` field (`.vsmart`). Ported 1:1 to
`web/src/lib/smartprops/expr/`; tools and vector generators in `tools/re/smartprops/expr/`. Every ported function names
its address next to the code. The libm the built-ins call is in `libm/` (tier0_20261124 exports, bit-exact).

## 1. Pipeline

| stage | dll | TS |
| --- | --- | --- |
| lexer (ANTLR3 C, 8-bit char stream of the UTF-8 bytes) | `mTokens` DFA 30 (79 states, special s0 0x180087a90), rules 0x180088250..0x18008ac90, float DFA 12 | `lexer.ts`, `lexer-rules.ts`, `lexer-literal-rules.ts`, `lexer-dfa-tables.ts` (dumped by `dump_tables.py`) |
| DFA predict | 0x1800cac80 | `antlr-dfa.ts` |
| parser runtime (match, single-token recovery, follow sets, recover) | 0x1800ce340, 0x1800ceb20, 0x1800ce150, 0x1800ced90, 0x1800ce860 | `parser-runtime.ts`, `parser-tables.ts` (token names 0x180150e20, follow sets 0x180150fc8..0x1801514f0) |
| exceptions, error display | 0x1800cd740 / 0x1800cd700, 0x180087000 | `antlr-runtime.ts` |
| parser rules | expr 0x18008de30 … funcCall 0x18008c8a0 | `parser.ts` |
| parse driver (error counts, `$` names) | 0x1800875b0, 0x1800872c0, walk 0x1800878d0 | `parse-expr.ts` |
| AST ToString (used in errors) | 0x18008b5b0 … 0x18008ba90 | `ast.ts` |
| literals | tier0 V_atof 0x180018bf0, V_atoi, unescape 0x1800ab3c0 | `str-tools.ts` |
| symbols (constants, variables, functions; MurmurHash2 of the lowercased name, seed 0x31415926) | init 0x180078ae0, 0x1800786f0, 0x1800793c0, 0x180078de0 | `symbols.ts` |
| constant folding | 0x18007bd80, 0x18007c1f0, 0x18007c490 | `fold.ts` |
| code generation | entry 0x18007b520, node 0x18007cbf0, helpers 0x18007d010 … 0x18007db80, fixups 0x18007ca30 | `compiler.ts` |
| VM | 0x18007e360 (jump table 0x18007e9f4), evaluator 0x18007dd40 / 0x18007e300 | `vm.ts`, `vm-ops.ts` |
| built-ins (34, table 0x1800d4630) | 0x180086bd0 … | `builtins.ts`, `sse-f32.ts` |

## 2. Behaviour worth knowing

- Grammar: `ternary := logor ('?' logor ':' logor)?` — the branches are `logor`, so `a ? b ? 1 : 2 : 3` and
  `1 ? 2 : 3 ? 4 : 5` are parse errors. `unary := ('-' | '!')? postfix`: `--3` is an error. `postfix := primary ('.' ID)?`.
  Equality and relational take one operator (`a < b < c` is an error); `+ - * / % && ||` chain left-associatively.
- Lexer errors are all reported before parsing; the message ends with `Lexer encountered N error(s)`, else
  `Parser encountered N error(s)`. Single-token deletion / insertion messages (`Unwanted token`, `Missing token`) come
  from ANTLR's recovery; the tree of a failed parse is dropped.
- Literals: INT via V_atoi, FLOAT via tier0 V_atof (doubles: `val*10 + c - 48`, `pow(10, exp)` before the fraction is
  divided out one 10 at a time; tier0's pow(10, n) is correctly rounded except n = −163, 23, 210, 304, one ulp up), then
  rounded to float. Strings are refused (`String Literals are not supported`; compiler +0xf8 is 0 in smart props).
- Folding: a node folds when its operands fold, left to right; the first that does not fold stops the node, so
  `x + (1 + 2)` compiles the inner add and `(1 + 2) + x` pushes 3. Folded `==` / `!=` compare exactly; the VM's have a
  0.001 tolerance. Folded `&&` / `||` give 0 / 1; at run time they short-circuit and leave the deciding operand
  (`x && 3` is 3).
- Variables: only floats may have several components (`v.x/.r`, `.y/.g`, `.z/.b`, `.w/.a`, one letter, any case); a
  vector used whole is an error. Op 0x14's fourth operand byte is uninitialised stack in the dll (masked in the vectors).
- VM: float32 stack (24 slots in the dll; deeper programs overrun its frame — not ported, the TS stack grows), 16
  temps (no syntax makes temps), op 0 ends the program. A null function body or unbound variable crashes the dll; the
  TS throws.

## 3. Smart prop call sites (not ported here)

- `FUN_180014b90` builds the expression context: symbols (0x180078ae0) plus the non-foldable smart prop functions
  `InstanceCount`, `InstanceIndex`, `EvaluationDepth`, `MaxEvaluationDepth`, `PathParameter`, `LinearScale`,
  `LineLength`, `RandomFloat(a, b)` (0x180014a70: `a < b` → uniform RandomFloat(a, b), else a), `RandomInt(a, b)`
  (0x180014ae0), `UScale`, `VScale`; then the evaluator (0x18007dd40). Callers 0x1800084fd, 0x18000d64e.
- `FUN_180015710` @0x1800157ca: clears the variables (0x18007a070), registers each smart prop variable as float with
  `FUN_180096970(type)` components, flag 1, resizes the evaluator (0x18007e300) and binds each to its record + 0x20
  (stride 0x30).
- `FUN_180015aa0`: compile cache keyed by a case-insensitive FNV-1a of the text (0x811c9dc5, ×0x1000193, final
  `(h << 17 ^ h) + (h >> 21)`); compiles through 0x18007b520 at 0x180015d78.
- Evaluations: 0x18000856c (`FUN_1800084a0`, success flag), 0x1800117ce (`FUN_180011770`, float), 0x18001185e
  (`FUN_180011800`, bool: `|r| > 0.0001`).

## 4. Checks

`expr_native.py` loads smartprops_20261124.dll + tier0 with ctypes and runs the dll's own compile and VM on
`gen_cases.py`'s corpus (every `m_*Expression` in the base vsmarts plus edge cases: errors, ToString, NaN through fold
and VM, lexer corners, V_atof rounding); `generic-expr-vectors.test.ts` compares 764 cases (606 compiled) bit for bit:
compile result, error text, bytecode, used variables, result bits, registration errors. `expr-units.test.ts` covers
pow10, V_atof, unescape, SSE NaN rules and V_powf against every tier0 powf row (signalling NaNs included).
