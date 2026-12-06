// G3's listener (bin/ref-g3 junit, bin/test-g3 run; plan/G3.md §8 step 6): G2's RefJUnitG2 (repo-g2's bin/ref-g2.d/junit) without
// its round-3 XML diagnostic: G1's RefJUnit, and after the run one more EDN line, the modules Ghidra's Application found in its
// layout (GhidraTestApplicationLayout's ClasspathFilter over java.class.path, and the Processors modules it adds), or nil when
// the class did not initialize the Application: {:class CLASS :modules [NAME ...]}. Demo glue: it calls Generic's Application.
// Usage: RefJUnitG3 OUT CLASS
import java.io.PrintWriter;
import java.util.TreeSet;
import ghidra.framework.Application;

public class RefJUnitG3 {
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
    };
    RefJUnit.main(a);
  }
}
