/* G5's launcher (plan/G5.md §3), the demo's own code: G4Headless (bin/ref-g4.d/launch/G4Headless.java) with its class name
 * made G5Headless and its post-script point's G4Export.write made G5Export.write (G4's export, then the decompiled C);
 * nothing else differs. bin/ref-g5 compile refuses this file unless it is G4Headless.java so rewritten (below this
 * comment, line for line).
 */
/* G4's launcher (plan/G4.md §2), the demo's own code: no Ghidra source edited.
 *
 *   java [-cp the program's class path] G5Headless PROJECT_DIR PROJECT_NAME OUT_DIR [--reopen] FILE...
 *
 * What analyzeHeadless does for `PROJECT_DIR PROJECT_NAME -import FILE... -postScript G4Export.java OUT_DIR -max-cpu 1`
 * (HeadlessAnalyzer.processLocal, processWithImport, processFileWithImport and analyzeProgram of Ghidra 12.2, followed
 * call for call), less what needs OSGi: no BundleHost is started and no script is compiled; the post-script's place
 * is a direct call of G5Export.write. It is also a GhidraLaunchable, so GhidraLauncher can start it on the JDK.
 *
 * --reopen: after the save, the project is opened again, each saved program read back from the project's database and
 * exported again into OUT_DIR/reopen/ (the save and the read back of the database, which analyzeHeadless leaves to a
 * later -process run).
 */
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import ghidra.GhidraApplicationLayout;
import ghidra.GhidraLaunchable;
import ghidra.app.plugin.core.analysis.AutoAnalysisManager;
import ghidra.app.util.importer.ProgramLoader;
import ghidra.app.util.opinion.LoadResults;
import ghidra.app.util.opinion.Loaded;
import ghidra.formats.gfilesystem.FSRL;
import ghidra.formats.gfilesystem.FileSystemService;
import ghidra.formats.gfilesystem.RefdFile;
import ghidra.framework.Application;
import ghidra.framework.HeadlessGhidraApplicationConfiguration;
import ghidra.framework.model.*;
import ghidra.framework.project.DefaultProjectManager;
import ghidra.framework.protocol.ghidra.Handler;
import ghidra.program.model.listing.Program;
import ghidra.program.util.GhidraProgramUtilities;
import ghidra.util.Msg;
import ghidra.util.SystemUtilities;
import ghidra.util.task.TaskMonitor;
import utility.application.ApplicationLayout;

public class G5Headless implements GhidraLaunchable {

	/** HeadlessAnalyzer's HeadlessGhidraProjectManager: no preferences written */
	static class ProjectManager extends DefaultProjectManager {
		@Override
		public void setLastOpenedProject(ProjectLocator projectLocator) {
			// as analyzeHeadless: nothing saved
		}

		@Override
		public ProjectLocator getLastOpenedProject() {
			return null;
		}

		@Override
		protected void updatePreferences() {
			// as analyzeHeadless: nothing saved
		}
	}

	public static void main(String[] args) throws Exception {
		new G5Headless().launch(new GhidraApplicationLayout(), args);
		System.exit(0);
	}

	@Override
	public void launch(GhidraApplicationLayout layout, String[] args) throws Exception {
		run(layout, args);
	}

	static void run(ApplicationLayout layout, String[] args) throws Exception {
		if (args.length < 4) {
			throw new IllegalArgumentException(
				"G5Headless PROJECT_DIR PROJECT_NAME OUT_DIR [--reopen] FILE...");
		}
		File out = new File(args[2]);
		boolean reopen = false;
		List<File> files = new ArrayList<>();
		for (int i = 3; i < args.length; i++) {
			if (args[i].equals("--reopen")) {
				reopen = true;
			}
			else {
				files.add(new File(args[i]));
			}
		}

		// HeadlessAnalyzer.getLoggableInstance(null, null, true)
		Application.initializeApplication(layout, new HeadlessGhidraApplicationConfiguration());
		// HeadlessAnalyzer's constructor
		Handler.registerHandler();
		System.setProperty("java.awt.headless", "true");
		System.setProperty(SystemUtilities.HEADLESS_PROPERTY, Boolean.TRUE.toString());
		FileSystemService fsService = FileSystemService.getInstance();
		// -max-cpu 1 (HeadlessOptions.setMaxCpu)
		System.setProperty("cpu.core.limit", "1");

		// processLocal, less the BundleHost
		Msg.info(G5Headless.class, "HEADLESS: execution starts");
		ProjectLocator locator = new ProjectLocator(new File(args[0]).getAbsolutePath(), args[1]);
		ProjectManager pm = new ProjectManager();
		Project project = pm.createProject(locator, null, false);
		List<String> saved = new ArrayList<>();
		try {
			for (File f : files) {
				FSRL fsrl = fsService.getLocalFSRL(f);
				// processWithImport(fsrl, folderPath, null, true): a plain file goes to processWithLoader
				try (RefdFile refdFile = fsService.getRefdFile(fsrl, TaskMonitor.DUMMY)) {
					if (refdFile.file.isDirectory()) {
						throw new IOException("not a file: " + f);
					}
				}
				if (!importOne(project, fsrl, "/", out, saved)) {
					Msg.error(G5Headless.class, "REPORT: Import failed for file: " + fsrl);
					throw new IOException("import failed: " + f);
				}
			}
		}
		finally {
			project.close();
		}

		if (reopen) {
			File again = new File(out, "reopen");
			Project p2 = pm.openProject(locator, false, false);
			try {
				for (String path : saved) {
					DomainFile df = p2.getProjectData().getFile(path);
					Object consumer = new Object();
					Program prog = (Program) df.getDomainObject(consumer, false, false,
						TaskMonitor.DUMMY);
					try {
						G5Export.write(prog, again);
					}
					finally {
						prog.release(consumer);
					}
				}
			}
			finally {
				p2.close();
			}
		}
	}

	/** HeadlessAnalyzer.processFileWithImport with the default options (no -readOnly, no -commit) */
	static boolean importOne(Project project, FSRL fsrl, String folderPath, File out,
			List<String> saved) throws Exception {
		Msg.info(G5Headless.class, "IMPORTING: " + fsrl);
		try (LoadResults<? extends DomainObject> loadResults = ProgramLoader.builder()
				.source(fsrl)
				.project(project)
				.projectFolderPath(folderPath)
				.loadAll()) {
			Msg.info(G5Headless.class,
				"IMPORTING: Loaded " + (loadResults.size() - 1) + " additional files");
			Loaded<? extends DomainObject> primary = loadResults.getPrimary();
			DomainObject primaryDomainObject = primary.getDomainObject(G5Headless.class);
			try {
				if (primaryDomainObject instanceof Program primaryProgram) {
					if (primaryProgram.getMemory().getAllInitializedAddressSet().isEmpty()) {
						Msg.error(G5Headless.class,
							"REPORT: Error: No memory blocks were defined for file " + fsrl);
						return false;
					}
					analyze(fsrl.toString(), primaryProgram, out);
				}
			}
			finally {
				primaryDomainObject.release(G5Headless.class);
			}
			for (Loaded<? extends DomainObject> loaded : loadResults) {
				if (!loaded.check(DomainObject::isTemporary)) {
					DomainFile domainFile = loaded.save(TaskMonitor.DUMMY);
					Msg.info(G5Headless.class,
						String.format("REPORT: Save succeeded for: %s (%s)", loaded, domainFile));
					saved.add(domainFile.getPathname());
				}
			}
			Msg.info(G5Headless.class, "REPORT: Import succeeded");
			return true;
		}
	}

	/** HeadlessAnalyzer.analyzeProgram with -postScript G4Export.java OUT and no timeout */
	static void analyze(String fileAbsolutePath, Program program, File out) throws Exception {
		AutoAnalysisManager mgr = AutoAnalysisManager.getAnalysisManager(program);
		mgr.initializeOptions();
		int txId = program.startTransaction("Analysis");
		try {
			Msg.info(G5Headless.class, "ANALYZING all memory and code: " + fileAbsolutePath);
			mgr.initializeOptions();
			mgr.reAnalyzeAll(null);
			mgr.startAnalysis(TaskMonitor.DUMMY);
			Msg.info(G5Headless.class, "REPORT: Analysis succeeded for file: " + fileAbsolutePath);
			GhidraProgramUtilities.markProgramAnalyzed(program);
		}
		finally {
			program.endTransaction(txId, true);
		}
		// the post-script's place
		G5Export.write(program, out);
		Msg.info(G5Headless.class, "ANALYZING changes made by post scripts: " + fileAbsolutePath);
		txId = program.startTransaction("Post-Analysis");
		try {
			mgr.startAnalysis(TaskMonitor.DUMMY);
		}
		finally {
			program.endTransaction(txId, true);
		}
		mgr.dispose();
	}
}
