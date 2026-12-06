/* G4's canonical export (plan/G4.md §3), the demo's own code: no Ghidra source edited.
 *
 * One source, two routes:
 *  - as a GhidraScript (analyzeHeadless -postScript G4Export.java OUTDIR), compiled at run time by Ghidra's OSGi
 *    bundle host: the JDK's cross-check that the demo's launcher does what analyzeHeadless does;
 *  - as a class compiled with the program, its static write(...) called by the demo's launcher G4Headless at the
 *    point where analyzeHeadless runs its post-scripts (after the analysis, before the save): the route the Go build
 *    runs (no OSGi, no compile at run time).
 *
 * write(program, dir) writes DIR/NAME.export.edn (the judged export) and DIR/NAME.meta.edn (what ran: the modules the
 * Application found, the analyzers enabled and run, the extension points ClassSearcher found; judged too) and
 * DIR/NAME.threads.txt (the live threads' names: information only). Canonical: one item a line, sorted by address
 * (then by the fields shown), no database keys, no symbol IDs, no times, no absolute paths, ASCII only (\\uXXXX).
 */
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

import ghidra.app.plugin.core.analysis.AutoAnalysisManager;
import ghidra.app.script.GhidraScript;
import ghidra.framework.Application;
import ghidra.framework.options.OptionType;
import ghidra.framework.options.Options;
import ghidra.program.model.address.*;
import ghidra.program.model.data.DataType;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.symbol.*;
import ghidra.util.classfinder.ClassSearcher;
import ghidra.util.classfinder.ClassFileInfo;

public class G4Export extends GhidraScript {

	public static final int VERSION = 1;

	@Override
	protected void run() throws Exception {
		String[] a = getScriptArgs();
		if (a.length < 1) {
			throw new IllegalArgumentException("G4Export OUTDIR");
		}
		write(currentProgram, new File(a[0]));
	}

	public static void write(Program p, File dir) throws Exception {
		dir.mkdirs();
		String name = p.getName();
		try (PrintWriter w = open(new File(dir, name + ".export.edn"))) {
			export(p, w);
		}
		try (PrintWriter w = open(new File(dir, name + ".meta.edn"))) {
			meta(p, w);
		}
		try (PrintWriter w = open(new File(dir, name + ".threads.txt"))) {
			List<String> t = new ArrayList<>();
			for (Thread x : Thread.getAllStackTraces().keySet()) {
				t.add(x.getName() + (x.isDaemon() ? " daemon" : ""));
			}
			Collections.sort(t);
			for (String s : t) {
				w.println(s);
			}
		}
	}

	static PrintWriter open(File f) throws IOException {
		return new PrintWriter(new BufferedWriter(
			new OutputStreamWriter(new FileOutputStream(f), StandardCharsets.US_ASCII)));
	}

	static String q(String s) {
		if (s == null) {
			return "nil";
		}
		StringBuilder b = new StringBuilder("\"");
		for (int i = 0; i < s.length(); i++) {
			char c = s.charAt(i);
			if (c == '"' || c == '\\') {
				b.append('\\').append(c);
			}
			else if (c < 0x20 || c >= 0x7f) {
				b.append(String.format("\\u%04x", (int) c));
			}
			else {
				b.append(c);
			}
		}
		return b.append('"').toString();
	}

	static String hex(byte[] bs) {
		StringBuilder b = new StringBuilder();
		for (byte x : bs) {
			b.append(String.format("%02x", x & 0xff));
		}
		return b.toString();
	}

	static String a(Address x) {
		return x == null ? "nil" : q(x.toString());
	}

	static String ranges(AddressSetView s) {
		StringBuilder b = new StringBuilder("[");
		for (AddressRange r : s) {
			if (b.length() > 1) {
				b.append(' ');
			}
			b.append('[').append(a(r.getMinAddress())).append(' ').append(a(r.getMaxAddress())).append(']');
		}
		return b.append(']').toString();
	}

	static String dt(DataType t) {
		return t == null ? "nil" : q(t.getPathName());
	}

	static void export(Program p, PrintWriter w) throws Exception {
		Listing listing = p.getListing();
		w.println(";; G4's canonical export (bin/ref-g4.d/export/G4Export.java), version " + VERSION);
		w.println("{:program {:name " + q(p.getName()) + " :language " +
			q(p.getLanguageID().getIdAsString()) + " :compiler " +
			q(p.getCompilerSpec().getCompilerSpecID().getIdAsString()) + " :format " +
			q(p.getExecutableFormat()) + " :sha256 " + q(p.getExecutableSHA256()) + " :image-base " +
			a(p.getImageBase()) + " :min " + a(p.getMinAddress()) + " :max " + a(p.getMaxAddress()) + "}");

		w.println(" :memory [");
		for (MemoryBlock m : p.getMemory().getBlocks()) {
			String digest = "nil";
			if (m.isInitialized() && m.getSize() < (1L << 28)) {
				byte[] bs = new byte[(int) m.getSize()];
				m.getBytes(m.getStart(), bs);
				digest = q(hex(MessageDigest.getInstance("SHA-256").digest(bs)));
			}
			w.println("  {:name " + q(m.getName()) + " :start " + a(m.getStart()) + " :end " +
				a(m.getEnd()) + " :size " + m.getSize() + " :perm " +
				q((m.isRead() ? "r" : "-") + (m.isWrite() ? "w" : "-") + (m.isExecute() ? "x" : "-") +
					(m.isVolatile() ? "v" : "")) +
				" :type " + q(m.getType().toString()) + " :initialized " + m.isInitialized() +
				" :overlay " + m.isOverlay() + " :sha256 " + digest + "}");
		}
		w.println(" ]");

		w.println(" :functions [");
		List<Function> fs = new ArrayList<>();
		p.getFunctionManager().getFunctions(true).forEach(fs::add);
		p.getFunctionManager().getExternalFunctions().forEach(fs::add);
		fs.sort(Comparator.comparing((Function f) -> f.getEntryPoint())
				.thenComparing(f -> f.getName(true)));
		for (Function f : fs) {
			StringBuilder b = new StringBuilder("  {:entry " + a(f.getEntryPoint()) + " :name " +
				q(f.getName(true)) + " :body " + ranges(f.getBody()) + " :signature " +
				q(f.getPrototypeString(true, true)) + " :convention " +
				q(f.getCallingConventionName()) + " :signature-source " +
				q(f.getSignatureSource().toString()) + " :noreturn " + f.hasNoReturn() +
				" :varargs " + f.hasVarArgs() + " :inline " + f.isInline() + " :thunk-of " +
				(f.isThunk() ? a(f.getThunkedFunction(false).getEntryPoint()) : "nil") +
				" :external " + f.isExternal() + " :stack-purge " + f.getStackPurgeSize());
			b.append(" :return {:type ").append(dt(f.getReturnType())).append(" :storage ")
					.append(q(f.getReturn().getVariableStorage().toString())).append('}');
			b.append(" :params [");
			for (Parameter v : f.getParameters()) {
				b.append("{:name ").append(q(v.getName())).append(" :type ").append(dt(v.getDataType()))
						.append(" :storage ").append(q(v.getVariableStorage().toString())).append('}');
			}
			b.append("] :locals [");
			List<String> ls = new ArrayList<>();
			for (Variable v : f.getLocalVariables()) {
				ls.add("{:name " + q(v.getName()) + " :type " + dt(v.getDataType()) + " :storage " +
					q(v.getVariableStorage().toString()) + " :first-use " + v.getFirstUseOffset() + "}");
			}
			Collections.sort(ls);
			b.append(String.join("", ls)).append("]}");
			w.println(b);
		}
		w.println(" ]");

		w.println(" :instructions [");
		for (Instruction i : listing.getInstructions(true)) {
			StringBuilder b = new StringBuilder("  {:addr " + a(i.getAddress()) + " :bytes " +
				q(hex(i.getBytes())) + " :text " + q(i.toString()) + " :flow " +
				q(i.getFlowType().toString()) + " :fallthrough " + a(i.getFallThrough()) +
				" :flows [");
			Address[] fl = i.getFlows();
			Arrays.sort(fl);
			for (int k = 0; k < fl.length; k++) {
				b.append(k > 0 ? " " : "").append(a(fl[k]));
			}
			b.append("] :pcode [");
			PcodeOp[] ops = i.getPcode();
			for (int k = 0; k < ops.length; k++) {
				b.append(k > 0 ? " " : "").append(q(ops[k].toString()));
			}
			w.println(b.append("]}"));
		}
		w.println(" ]");

		w.println(" :references [");
		ReferenceManager rm = p.getReferenceManager();
		List<String> rs = new ArrayList<>();
		for (Address from : rm.getReferenceSourceIterator(p.getMinAddress(), true)) {
			List<Reference> refs = new ArrayList<>(Arrays.asList(rm.getReferencesFrom(from)));
			refs.sort(Comparator.comparingInt(Reference::getOperandIndex)
					.thenComparing(Reference::getToAddress)
					.thenComparing(r -> r.getReferenceType().toString()));
			for (Reference r : refs) {
				w.println("  {:from " + a(r.getFromAddress()) + " :to " + a(r.getToAddress()) +
					" :type " + q(r.getReferenceType().toString()) + " :op " + r.getOperandIndex() +
					" :source " + q(r.getSource().toString()) + " :primary " + r.isPrimary() + "}");
			}
		}
		w.println(" ]");

		w.println(" :symbols [");
		List<String[]> ss = new ArrayList<>();
		for (Symbol s : p.getSymbolTable().getAllSymbols(true)) {
			ss.add(new String[] { s.getAddress().toString(), s.getName(true),
				"  {:addr " + a(s.getAddress()) + " :name " + q(s.getName(true)) + " :type " +
					q(s.getSymbolType().toString()) + " :source " + q(s.getSource().toString()) +
					" :primary " + s.isPrimary() + " :external " + s.isExternal() + " :global " +
					s.isGlobal() + "}" });
		}
		ss.sort(Comparator.comparing((String[] x) -> x[0]).thenComparing(x -> x[1])
				.thenComparing(x -> x[2]));
		for (String[] x : ss) {
			w.println(x[2]);
		}
		w.println(" ]");

		w.println(" :data [");
		for (Data d : listing.getDefinedData(true)) {
			w.println("  {:addr " + a(d.getAddress()) + " :type " + dt(d.getDataType()) + " :length " +
				d.getLength() + " :value " + q(d.getDefaultValueRepresentation()) + "}");
		}
		w.println(" ]");

		w.println(" :datatypes [");
		List<String> ts = new ArrayList<>();
		p.getDataTypeManager().getAllDataTypes().forEachRemaining(
			t -> ts.add("  {:path " + q(t.getPathName()) + " :length " + t.getLength() + "}"));
		Collections.sort(ts);
		for (String t : ts) {
			w.println(t);
		}
		w.println(" ]");

		w.println(" :comments [");
		for (CommentType ct : CommentType.values()) {
			for (Address x : listing.getCommentAddressIterator(ct, p.getMemory(), true)) {
				w.println("  {:addr " + a(x) + " :kind " + q(ct.toString()) + " :text " +
					q(listing.getComment(ct, x)) + "}");
			}
		}
		w.println(" ]");

		w.println(" :bookmarks [");
		List<String> bs = new ArrayList<>();
		p.getBookmarkManager().getBookmarksIterator().forEachRemaining(
			k -> bs.add("  {:addr " + a(k.getAddress()) + " :type " + q(k.getTypeString()) +
				" :category " + q(k.getCategory()) + " :comment " + q(k.getComment()) + "}"));
		Collections.sort(bs);
		for (String k : bs) {
			w.println(k);
		}
		w.println(" ]}");
	}

	static void meta(Program p, PrintWriter w) {
		w.println(";; G4's run metadata (bin/ref-g4.d/export/G4Export.java), version " + VERSION);
		List<String> mods = new ArrayList<>(Application.getApplicationLayout().getModules().keySet());
		Collections.sort(mods);
		w.println("{:ghidra " + q(Application.getApplicationVersion()) + " :release " +
			q(Application.getApplicationReleaseName()));
		w.println(" :modules [" + String.join(" ", mods.stream().map(G4Export::q).toList()) + "]");
		Options o = p.getOptions(Program.ANALYSIS_PROPERTIES);
		List<String> on = new ArrayList<>(), off = new ArrayList<>();
		for (String n : o.getOptionNames()) {
			if (!n.contains(".") && o.getType(n) == OptionType.BOOLEAN_TYPE) {
				(o.getBoolean(n, false) ? on : off).add(q(n));
			}
		}
		Collections.sort(on);
		Collections.sort(off);
		w.println(" :analyzers-enabled [" + String.join(" ", on) + "]");
		w.println(" :analyzers-disabled [" + String.join(" ", off) + "]");
		String[] ran = AutoAnalysisManager.getAnalysisManager(p).getTimedTasks();
		List<String> rn = new ArrayList<>();
		for (String r : ran) {
			rn.add(q(r));
		}
		w.println(" :tasks-run [" + String.join(" ", rn) + "]");
		// ClassSearcher's search: every potential extension point found (name, suffix, module), then which of them were
		// loaded by the time of the export and which were found not to be of interest (false positives)
		w.println(" :extension-points [");
		List<String> ep = new ArrayList<>();
		for (ClassFileInfo i : ClassSearcher.getExtensionPointInfo()) {
			// the module by its directory's name alone (ClassFileInfo gives its absolute path: no path in a judged file)
			String mod = i.module() == null || i.module().isEmpty() ? "" : new File(i.module()).getName();
			ep.add("  [" + q(i.name()) + " " + q(i.suffix()) + " " + q(mod) + "]");
		}
		Collections.sort(ep);
		for (String c : ep) {
			w.println(c);
		}
		w.println(" ]");
		w.println(" :extension-points-loaded [");
		List<String> el = new ArrayList<>();
		for (ClassFileInfo i : ClassSearcher.getLoaded()) {
			el.add("  " + q(i.name()));
		}
		Collections.sort(el);
		for (String c : el) {
			w.println(c);
		}
		w.println(" ]");
		List<String> fp = new ArrayList<>();
		for (ClassFileInfo i : ClassSearcher.getFalsePositives()) {
			fp.add(q(i.name()));
		}
		Collections.sort(fp);
		w.println(" :extension-points-not-of-interest [" + String.join(" ", fp) + "]");
		w.println(" ]}");
	}
}
