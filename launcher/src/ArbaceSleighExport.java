/*
 * The demo's own launcher of G3 (plan/G3.md §2), not Ghidra's: Arbace's one launcher class through G3 (the case study's
 * agentic-support target). It is compiled with Ghidra's classes into both builds, the JDK's reference and Arbace's program,
 * edits nothing of Ghidra and uses only Ghidra's public API, the way SoftwareModeling's own SolverTest loads a language:
 * the Application initialized in the layout found from the class path (GhidraApplicationLayout, a plain
 * ApplicationConfiguration: no class search, no extension point), then SleighLanguageProvider's singleton (every .ldefs of the
 * tree's modules validated against Ghidra's RELAX NG schemas, the language's .pspec, .cspec and compiled .sla read).
 *
 *   ArbaceSleighExport LANGUAGE-ID OUTDIR FILE...
 *
 * For each ELF64 little-endian FILE (a relocatable object or a static executable), writes OUTDIR/NAME.export (NAME the
 * file's name): each SHF_EXECINSTR section swept linearly from its first byte (the section's sh_addr in an executable, 0 in
 * an object) by Ghidra's Disassembler without a Program (pseudoDisassembleBlock over a ByteMemBuffer, fall-throughs only), a
 * block after another; where no instruction parses (or one parses whose length runs past the section's last byte:
 * PAST_SECTION_END), one :bad record of the language's instruction alignment and the sweep goes on after it (as LLVM's
 * disassemblers read a byte stream). One line a record, in address order, Clojure-reader data;
 * no timestamp, path or identity hash:
 *
 *   {:export "arbace-sleigh-export" :format 1 :language ID :language-version "MAJOR.MINOR" :file NAME :elf-type T :machine M}
 *   {:section NAME :index I :addr "0x..." :size N}
 *   {:at "0x..." :len N :bytes "HEX" :insn "MNEMONIC OPERANDS" :flow FLOWTYPE :fallthrough "0x..."|nil :pcode ["OP" ...]}
 *   {:ref "0x..." :to "0x..." :type REFTYPE :op I}      (operand references, Instruction.getOperandReferences)
 *   {:flow-ref "0x..." :to "0x..." :type FLOWTYPE}     (Instruction.getFlows)
 *   {:bad "0x..." :len N :bytes "HEX" :error TYPE}
 *   {:end NAME :instructions N :bad N :pcode-ops N :refs N :flow-refs N}
 *
 * :insn is the instruction as Ghidra prints it (Instruction.toString: the mnemonic and each operand's default
 * representation with the language's separators), :pcode each op of Instruction.getPcode() (PcodeOp.toString, raw
 * varnodes). Exit 0 when every file was exported, 1 otherwise; stdout one summary line a file.
 */
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;

import ghidra.GhidraApplicationLayout;
import ghidra.app.plugin.processors.sleigh.SleighLanguageProvider;
import ghidra.framework.Application;
import ghidra.framework.ApplicationConfiguration;
import ghidra.program.disassemble.Disassembler;
import ghidra.program.disassemble.DisassemblerMessageListener;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSpace;
import ghidra.program.model.lang.*;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.mem.ByteMemBufferImpl;
import ghidra.program.model.pcode.PcodeOp;
import ghidra.program.model.symbol.Reference;
import ghidra.util.task.TaskMonitor;

public final class ArbaceSleighExport {
	private static final int LIMIT = 100000; // instructions a block at most

	public static void main(String[] args) throws Exception {
		if (args.length < 3) {
			System.err.println("usage: ArbaceSleighExport LANGUAGE-ID OUTDIR FILE...");
			System.exit(2);
		}
		if (!Application.isInitialized()) {
			Application.initializeApplication(new GhidraApplicationLayout(), new ApplicationConfiguration());
		}
		Language lang = SleighLanguageProvider.getSleighLanguageProvider().getLanguage(new LanguageID(args[0]));
		if (lang == null) {
			System.err.println("ArbaceSleighExport: no language " + args[0]);
			System.exit(1);
		}
		File out = new File(args[1]);
		out.mkdirs();
		int failed = 0;
		for (int i = 2; i < args.length; i++) {
			File f = new File(args[i]);
			try {
				String summary = export(lang, f, new File(out, f.getName() + ".export"));
				System.out.println(f.getName() + " " + summary);
			}
			catch (Exception e) {
				failed++;
				System.out.println(f.getName() + " failed: " + e);
			}
		}
		System.exit(failed == 0 ? 0 : 1);
	}

	// --- ELF64 little-endian, section headers only -------------------------------------------------------------
	private static long u(byte[] b, int off, int n) {
		long v = 0;
		for (int i = n - 1; i >= 0; i--) {
			v = (v << 8) | (b[off + i] & 0xff);
		}
		return v;
	}

	private static String cstr(byte[] b, int off) {
		int e = off;
		while (b[e] != 0) {
			e++;
		}
		return new String(b, off, e - off, StandardCharsets.ISO_8859_1);
	}

	private static String hex(byte[] b, int off, int len) {
		StringBuilder s = new StringBuilder(len * 2);
		for (int i = off; i < off + len; i++) {
			s.append(Character.forDigit((b[i] >> 4) & 0xf, 16)).append(Character.forDigit(b[i] & 0xf, 16));
		}
		return s.toString();
	}

	private static String q(String s) {
		if (s == null) {
			return "nil";
		}
		StringBuilder b = new StringBuilder(s.length() + 2).append('"');
		for (int i = 0; i < s.length(); i++) {
			char c = s.charAt(i);
			if (c == '"' || c == '\\') {
				b.append('\\');
			}
			b.append(c);
		}
		return b.append('"').toString();
	}

	private static String a(Address x) {
		return x == null ? "nil" : "\"0x" + Long.toHexString(x.getOffset()) + "\"";
	}

	static String export(Language lang, File f, File outFile) throws IOException {
		byte[] b = Files.readAllBytes(f.toPath());
		if (b.length < 64 || b[0] != 0x7f || b[1] != 'E' || b[2] != 'L' || b[3] != 'F' || b[4] != 2 || b[5] != 1) {
			throw new IOException("not an ELF64 little-endian file");
		}
		int type = (int) u(b, 16, 2), machine = (int) u(b, 18, 2);
		long shoff = u(b, 0x28, 8);
		int shentsize = (int) u(b, 0x3a, 2), shnum = (int) u(b, 0x3c, 2), shstrndx = (int) u(b, 0x3e, 2);
		int strOff = (int) u(b, (int) (shoff + (long) shstrndx * shentsize + 0x18), 8);
		boolean exec = type == 2;
		AddressSpace space = lang.getAddressFactory().getDefaultAddressSpace();
		int align = Math.max(1, lang.getInstructionAlignment());
		int nInsn = 0, nBad = 0, nOps = 0, nRefs = 0, nFlows = 0;
		try (PrintWriter w = new PrintWriter(new OutputStreamWriter(new FileOutputStream(outFile), StandardCharsets.UTF_8))) {
			w.print("{:export \"arbace-sleigh-export\" :format 1 :language " + q(lang.getLanguageID().getIdAsString()) +
				" :language-version \"" + lang.getVersion() + "." + lang.getMinorVersion() + "\" :file " + q(f.getName()) +
				" :elf-type " + (exec ? "\"EXEC\"" : type == 1 ? "\"REL\"" : "\"" + type + "\"") + " :machine " + machine + "}\n");
			for (int si = 0; si < shnum; si++) {
				int h = (int) (shoff + (long) si * shentsize);
				int shType = (int) u(b, h + 4, 4);
				long flags = u(b, h + 8, 8), addr = u(b, h + 0x10, 8), off = u(b, h + 0x18, 8), size = u(b, h + 0x20, 8);
				if (shType != 1 || (flags & 0x4) == 0 || size == 0) {
					continue; // SHT_PROGBITS with SHF_EXECINSTR only
				}
				String name = cstr(b, strOff + (int) u(b, h, 4));
				long base = exec ? addr : 0;
				w.print("{:section " + q(name) + " :index " + si + " :addr \"0x" + Long.toHexString(base) + "\" :size " +
					size + "}\n");
				byte[] code = Arrays.copyOfRange(b, (int) off, (int) (off + size));
				Disassembler dis = Disassembler.getDisassembler(lang, lang.getAddressFactory(), TaskMonitor.DUMMY,
					DisassemblerMessageListener.IGNORE);
				int pos = 0;
				while (pos < code.length) {
					Address at = space.getAddress(base + pos);
					InstructionBlock block = dis.pseudoDisassembleBlock(
						new ByteMemBufferImpl(at, Arrays.copyOfRange(code, pos, code.length), lang.isBigEndian()), null,
						LIMIT);
					int took = 0;
					if (block != null) {
						for (Instruction in : block) {
							int len = in.getLength();
							int p = (int) (in.getAddress().getOffset() - base);
							if (p + len > code.length) {
								break; // its bytes run past the section: the :bad record below, from p on
							}
							StringBuilder s = new StringBuilder(160);
							s.append("{:at ").append(a(in.getAddress())).append(" :len ").append(len)
									.append(" :bytes \"").append(hex(code, p, len)).append("\" :insn ")
									.append(q(in.toString())).append(" :flow ").append(q(in.getFlowType().getName()))
									.append(" :fallthrough ").append(a(in.getFallThrough())).append(" :pcode [");
							PcodeOp[] ops = in.getPcode();
							for (int k = 0; k < ops.length; k++) {
								s.append(k == 0 ? "" : " ").append(q(ops[k].toString()));
							}
							s.append("]}\n");
							w.print(s);
							nInsn++;
							nOps += ops.length;
							for (int op = 0; op < in.getNumOperands(); op++) {
								for (Reference r : in.getOperandReferences(op)) {
									w.print("{:ref " + a(r.getFromAddress()) + " :to " + a(r.getToAddress()) + " :type " +
										q(r.getReferenceType().getName()) + " :op " + r.getOperandIndex() + "}\n");
									nRefs++;
								}
							}
							for (Address to : in.getFlows()) {
								w.print("{:flow-ref " + a(in.getAddress()) + " :to " + a(to) + " :type " +
									q(in.getFlowType().getName()) + "}\n");
								nFlows++;
							}
							took = p + len - pos;
						}
					}
					if (took > 0) {
						pos += took;
						continue;
					}
					InstructionError err = block == null ? null : block.getInstructionConflict();
					String why = err == null ? "NONE" : err.getInstructionErrorType().name();
					if (block != null && block.getInstructionCount() > 0 && err == null) {
						why = "PAST_SECTION_END"; // an instruction parsed whose length runs past the section's bytes
					}
					int len = Math.min(align, code.length - pos);
					w.print("{:bad " + a(at) + " :len " + len + " :bytes \"" + hex(code, pos, len) + "\" :error " +
						q(why) + "}\n");
					nBad++;
					pos += len;
				}
			}
			String end = ":instructions " + nInsn + " :bad " + nBad + " :pcode-ops " + nOps + " :refs " + nRefs +
				" :flow-refs " + nFlows;
			w.print("{:end " + q(f.getName()) + " " + end + "}\n");
			return end;
		}
	}
}
