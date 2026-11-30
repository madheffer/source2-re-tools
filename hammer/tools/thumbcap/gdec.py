"""gdec.py <dll> <addr>... : import <dll> into a scratch Ghidra project (no auto-analysis, once), create functions at
the addresses and print their decompilation. Strings referenced are annotated by the decompiler when the data is typed;
we type every referenced address that holds a C string first."""
import os, sys
os.environ.setdefault("GHIDRA_INSTALL_DIR", r"D:\tools\ghidra_12.1.3_PUBLIC")
os.environ.setdefault("JAVA_HOME", r"C:\Program Files\Java\jdk-22")
import pyghidra
from pyghidra.launcher import HeadlessPyGhidraLauncher
L = HeadlessPyGhidraLauncher(install_dir=os.environ["GHIDRA_INSTALL_DIR"]); L.add_vmargs("-Xmx8G"); L.start()
from java.io import File
from ghidra.base.project import GhidraProject
from ghidra.app.decompiler import DecompInterface, DecompileOptions
from ghidra.util.task import ConsoleTaskMonitor
from ghidra.program.model.symbol import SourceType
from ghidra.program.model.data import TerminatedStringDataType
from ghidra.app.cmd.function import CreateFunctionCmd
proj_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ghidra"))
dll = sys.argv[1]; name = os.path.basename(dll)
try:
    gp = GhidraProject.openProject(proj_dir, os.environ.get("GDEC_PROJECT", "scratch"), False)
except Exception:
    gp = GhidraProject.createProject(proj_dir, os.environ.get("GDEC_PROJECT", "scratch"), False)
try:
    prog = gp.openProgram("/", name, False)
except Exception:
    prog = gp.importProgram(File(dll))
    gp.saveAs(prog, "/", name, True)
mon = ConsoleTaskMonitor()
af = prog.getAddressFactory(); listing = prog.getListing(); mem = prog.getMemory()
dec = DecompInterface(); opts = DecompileOptions(); dec.setOptions(opts); dec.openProgram(prog)
tx = prog.startTransaction("dec")
def cstr_at(a):
    try:
        bs = bytearray()
        for i in range(200):
            b = mem.getByte(a.add(i)) & 0xff
            if b == 0: break
            if b < 0x20 or b > 0x7e: return None
            bs.append(b)
        return bs.decode() if len(bs) >= 3 else None
    except Exception:
        return None
for s in sys.argv[2:]:
    if s.startswith('del:'):
        fm = prog.getFunctionManager(); f0 = fm.getFunctionContaining(af.getAddress(s[4:]))
        if f0: fm.removeFunction(f0.getEntryPoint())
        continue
    a = af.getAddress(s)
    f = prog.getFunctionManager().getFunctionContaining(a)
    if f is None:
        CreateFunctionCmd(a).applyTo(prog, mon)
        f = prog.getFunctionManager().getFunctionAt(a)
    if f is None:
        print("// no function at", s); continue
    # type strings the function references so the decompiler prints them
    from ghidra.app.cmd.disassemble import DisassembleCommand
    for ins in listing.getInstructions(f.getBody(), True):
        for r in ins.getReferencesFrom():
            t = r.getToAddress()
            if listing.getDefinedDataAt(t) is None and listing.getInstructionAt(t) is None:
                st = cstr_at(t)
                if st:
                    try: listing.createData(t, TerminatedStringDataType.dataType)
                    except Exception: pass
    res = dec.decompileFunction(f, 120, mon)
    print("// ====", f.getName(), f.getEntryPoint())
    print(res.getDecompiledFunction().getC() if res.decompileCompleted() else "// failed: " + res.getErrorMessage())
prog.endTransaction(tx, True)
gp.save(prog)
gp.close()
