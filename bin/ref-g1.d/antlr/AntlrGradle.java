// G1's reference (bin/ref-g1 antlr): ANTLR 3's org.antlr.Tool driven as Gradle's ANTLR plugin drives it for
// ANTLR 3 (AntlrExecuter's Antlr3Tool: setInputDirectory(the source set's antlr directory),
// setForceRelativeOutput(true), processArgs(["-o", OUT, the grammars relative to it...]), process()).
// Reconstructed from Gradle's AntlrExecuter as remembered (no network); the grammars' order is build.gradle's.
// Usage: AntlrGradle INPUT-DIR OUT-DIR GRAMMAR...
public class AntlrGradle {
  public static void main(String[] a) throws Exception {
    org.antlr.Tool tool = new org.antlr.Tool();
    tool.setInputDirectory(new java.io.File(a[0]).getAbsolutePath());
    tool.setForceRelativeOutput(true);
    String[] args = new String[a.length];
    args[0] = "-o";
    args[1] = new java.io.File(a[1]).getAbsolutePath();
    System.arraycopy(a, 2, args, 2, a.length - 2);
    tool.processArgs(args);
    tool.process();
    int errors = tool.getNumErrors();
    System.out.println("antlr: " + errors + " errors");
    System.exit(errors == 0 ? 0 : 1);
  }
}
