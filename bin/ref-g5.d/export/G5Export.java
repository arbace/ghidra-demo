/* G5's export (plan/G5.md §3), the demo's own code: no Ghidra source edited.
 *
 * G4's canonical export (G4Export: NAME.export.edn, NAME.meta.edn, NAME.threads.txt), then NAME.decompile.edn: each
 * function's decompiled C as the decompiler process (Decompiler/os/linux_x86_64/decompile, found by
 * Application.getOSFile) gives it to DecompInterface, the way a script asks it: DecompileOptions taken from the program,
 * the "decompile" simplification style, C code and syntax tree on, decompileFunction(f, TIMEOUT, monitor) per function.
 *
 * As G4Export, one source, two routes: a GhidraScript (analyzeHeadless -postScript G5Export.java OUTDIR, with
 * G4Export.java beside it in the script directory) and a class compiled with the program, whose static write(...) the
 * demo's launcher G5Headless calls at the post-script point.
 *
 * Canonical as G4's §3: the functions sorted by entry (then name), externals left out (they have no body to decompile),
 * one item a line: each function's header line, then its C one line a quoted string; no times, no paths, ASCII only
 * (\\uXXXX).
 */
import java.io.File;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileOptions;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.DecompiledFunction;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Program;
import ghidra.util.task.TaskMonitor;

public class G5Export extends GhidraScript {

	public static final int VERSION = 1;
	/** seconds a function; the functions are small, and a timeout is recorded as such (:timed-out) */
	public static final int TIMEOUT = 60;

	@Override
	protected void run() throws Exception {
		String[] a = getScriptArgs();
		if (a.length < 1) {
			throw new IllegalArgumentException("G5Export OUTDIR");
		}
		write(currentProgram, new File(a[0]));
	}

	public static void write(Program p, File dir) throws Exception {
		G4Export.write(p, dir);
		try (PrintWriter w = G4Export.open(new File(dir, p.getName() + ".decompile.edn"))) {
			decompile(p, w);
		}
	}

	static void decompile(Program p, PrintWriter w) {
		w.println(";; G5's decompiled C (bin/ref-g5.d/export/G5Export.java), version " + VERSION);
		DecompInterface ifc = new DecompInterface();
		try {
			DecompileOptions opts = new DecompileOptions();
			opts.grabFromProgram(p);
			ifc.setOptions(opts);
			ifc.toggleCCode(true);
			ifc.toggleSyntaxTree(true);
			ifc.setSimplificationStyle("decompile");
			boolean open = ifc.openProgram(p);
			w.println("{:program " + G4Export.q(p.getName()) + " :sha256 " +
				G4Export.q(p.getExecutableSHA256()) + " :timeout " + TIMEOUT + " :open " + open +
				" :open-message " + G4Export.q(open ? "" : ifc.getLastMessage()));
			w.println(" :functions [");
			List<Function> fs = new ArrayList<>();
			p.getFunctionManager().getFunctions(true).forEach(fs::add);
			fs.sort(Comparator.comparing((Function f) -> f.getEntryPoint())
					.thenComparing(f -> f.getName(true)));
			for (Function f : fs) {
				if (!open) {
					break;
				}
				DecompileResults r = ifc.decompileFunction(f, TIMEOUT, TaskMonitor.DUMMY);
				DecompiledFunction df = r.getDecompiledFunction();
				w.println("  {:entry " + G4Export.a(f.getEntryPoint()) + " :name " +
					G4Export.q(f.getName(true)) + " :completed " + r.decompileCompleted() +
					" :valid " + r.isValid() + " :timed-out " + r.isTimedOut() +
					" :failed-to-start " + r.failedToStart() + " :error " +
					G4Export.q(r.getErrorMessage()) + " :signature " +
					G4Export.q(df == null ? null : df.getSignature()));
				w.println("   :c [");
				if (df != null && df.getC() != null) {
					for (String line : df.getC().split("\n", -1)) {
						w.println("    " + G4Export.q(line));
					}
				}
				w.println("   ]}");
			}
			w.println(" ]}");
		}
		finally {
			ifc.dispose();
		}
	}
}
