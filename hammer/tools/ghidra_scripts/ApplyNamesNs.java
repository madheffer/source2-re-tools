// Apply names (with C++ namespaces) and plate comments from a TSV onto the current program.
//
// Each line: <hex address> \t <kind> \t <name> [\t <comment>]
//   kind  f = function (created if the address is executable and has none), l = data label
//   name  may be qualified, "CToolClipper::Cmd_ToggleClipMode"; the namespaces are created
//         (as plain namespaces, or kept as classes when Ghidra already made them classes)
// A function that already has a USER_DEFINED name is renamed only if -force is the second arg.
//
// headless:
//   analyzeHeadless D:\tools\ghidra_projects hammer -process hammer.dll -noanalysis \
//       -scriptPath tools\ghidra_scripts -postScript ApplyNamesNs.java names.tsv [force]
//@category Analysis

import ghidra.app.script.GhidraScript;
import ghidra.app.util.NamespaceUtils;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.*;

import java.io.*;

public class ApplyNamesNs extends GhidraScript
{
    @Override
    public void run() throws Exception
    {
        String[] args = getScriptArgs();
        boolean force = args.length > 1 && args[1].equals("force");
        int fn = 0, created = 0, lab = 0, kept = 0, bad = 0;
        SymbolTable st = currentProgram.getSymbolTable();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(new FileInputStream(args[0]), "UTF-8")))
        {
            String line;
            while ((line = in.readLine()) != null)
            {
                if (line.isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split("\t");
                if (p.length < 3) continue;
                Address at = toAddr(p[0]);
                String kind = p[1], full = p[2];
                String comment = p.length > 3 ? p[3] : null;
                try
                {
                    Namespace ns = currentProgram.getGlobalNamespace();
                    String leaf = full;
                    int cut = full.lastIndexOf("::");
                    if (cut > 0 && !full.contains("<"))
                    {
                        ns = NamespaceUtils.createNamespaceHierarchy(full.substring(0, cut), null, currentProgram, SourceType.ANALYSIS);
                        leaf = full.substring(cut + 2);
                    }
                    leaf = leaf.replace(' ', '_');
                    if (kind.equals("f"))
                    {
                        Function f = getFunctionAt(at);
                        if (f == null && currentProgram.getMemory().getBlock(at) != null && currentProgram.getMemory().getBlock(at).isExecute())
                        {
                            disassemble(at);
                            f = createFunction(at, null);
                            if (f != null) created++;
                        }
                        if (f == null) { bad++; continue; }
                        if (!force && f.getSymbol().getSource() == SourceType.USER_DEFINED && !f.getName().equals(leaf)) { kept++; continue; }
                        f.setParentNamespace(ns);
                        f.setName(leaf, SourceType.USER_DEFINED);
                        fn++;
                        if (comment != null && !comment.isEmpty()) f.setComment(comment);
                    }
                    else
                    {
                        Symbol s = st.createLabel(at, leaf, ns, SourceType.USER_DEFINED);
                        s.setPrimary();
                        lab++;
                        if (comment != null && !comment.isEmpty())
                            currentProgram.getListing().setComment(at, CodeUnit.PLATE_COMMENT, comment);
                    }
                }
                catch (Exception e)
                {
                    bad++;
                    if (bad < 30) println("ApplyNamesNs: " + p[0] + " " + full + ": " + e.getMessage());
                }
            }
        }
        println(String.format("ApplyNamesNs: functions %d (created %d), labels %d, kept %d, failed %d", fn, created, lab, kept, bad));
    }
}
