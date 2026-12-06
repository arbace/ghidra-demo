// G2's listener (bin/ref-g2 junit, bin/test-g2 run; plan/G2.md §4.2): G1's RefJUnit, and after the run one more EDN line,
// the modules Ghidra's Application found in its layout (ClasspathFilter's choice from java.class.path), or nil when the class
// did not initialize the Application: {:class CLASS :modules [NAME ...]}. Demo glue: it calls Generic's Application.
// Usage: RefJUnitG2 OUT CLASS
import java.io.PrintWriter;
import java.util.TreeSet;
import ghidra.framework.Application;

public class RefJUnitG2 {
  public static void main(String[] a) throws Exception {
    RefJUnit.after = (PrintWriter out, String cls) -> {
      StringBuilder b = new StringBuilder("{:class ").append(RefJUnit.q(cls)).append(" :modules ");
      if (!Application.isInitialized()) b.append("nil");
      else {
        TreeSet<String> names = new TreeSet<>(Application.getApplicationLayout().getModules().keySet());
        b.append('[');
        for (String n : names) b.append(b.charAt(b.length() - 1) == '[' ? "" : " ").append(RefJUnit.q(n));
        b.append(']');
      }
      out.println(b.append('}'));
      // round 3's diagnostic of testBadXml (plan/G2.md section 12.1, cause 3): the Go run's property alone; stderr only
      if (Boolean.getBoolean("refjunit.diag.xml") && "ghidra.xml.ThreadedXmlParserTest".equals(cls)) {
        try { Class.forName("ghidra.xml.RefJUnitXmlDiag").getMethod("run").invoke(null); }
        catch (Throwable t) { System.err.println("refjunit-diag: not run: " + t); }
      }
    };
    RefJUnit.main(a);
  }
}
