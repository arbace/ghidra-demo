// G1's reference (bin/ref-g1 junit): JUnit 4's JUnitCore over one test class (Gradle's forkEvery = 1), one EDN line
// a method into OUT: its result (:pass :fail :ignored :assumption), the failure's exception class, and the size
// and SHA-256 of what the method wrote to System.out (System.out is swapped for a buffer from testStarted to
// testFinished; log4j is initialized before the first test so that its console appender keeps the real stdout).
// A class that cannot be loaded or run is one line with :method nil.
// Usage: RefJUnit OUT CLASS
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.junit.runner.*;
import org.junit.runner.notification.*;

public class RefJUnit {
  // G2's hook (bin/ref-g2.d/junit/RefJUnitG2.java): called with OUT and the class after the run, before OUT is closed
  public static java.util.function.BiConsumer<PrintWriter, String> after;
  static String q(String s) {
    if (s == null) return "nil";
    StringBuilder b = new StringBuilder("\"");
    for (char c : s.toCharArray()) {
      if (c == '"' || c == '\\') b.append('\\').append(c);
      else if (c == '\n') b.append("\\n");
      else if (c < 32) b.append(' ');
      else b.append(c);
    }
    return b.append('"').toString();
  }
  static String sha(byte[] d) throws Exception {
    StringBuilder b = new StringBuilder();
    for (byte x : MessageDigest.getInstance("SHA-256").digest(d)) b.append(String.format("%02x", x));
    return b.toString();
  }
  public static void main(String[] a) throws Exception {
    final PrintStream real = System.out;
    final PrintWriter out = new PrintWriter(new OutputStreamWriter(new FileOutputStream(a[0], true), StandardCharsets.UTF_8), true);
    final String cls = a[1];
    try { org.apache.logging.log4j.LogManager.getLogger("ref-g1"); } catch (Throwable t) { }
    final ByteArrayOutputStream buf = new ByteArrayOutputStream();
    final PrintStream cap = new PrintStream(buf, true, "UTF-8");
    final String[] state = new String[2];
    Class<?> c;
    try {
      c = Class.forName(cls);
    } catch (Throwable t) {
      out.println("{:class " + q(cls) + " :method nil :result :load-error :failure " + q(t.getClass().getName()) + "}");
      return;
    }
    JUnitCore core = new JUnitCore();
    core.addListener(new RunListener() {
      public void testStarted(Description d) { buf.reset(); state[0] = ":pass"; state[1] = null; System.setOut(cap); }
      public void testFailure(Failure f) {
        // -Drefjunit.trace=true (G2's Go runs, plan/tests-g2.edn; never the references'): the failure's stack on stderr,
        // the class's log, for the triage (job 7, 2026-12-05: RefJUnit's lines name only the exception's class); the
        // judged lines and the captured stdout unchanged
        if (Boolean.getBoolean("refjunit.trace")) {
          System.err.println("refjunit: failure: " + f.getDescription());
          f.getException().printStackTrace(System.err);
        }
        if (f.getDescription().getMethodName() == null) {
          out.println("{:class " + q(cls) + " :method nil :result :class-failure :failure " + q(f.getException().getClass().getName()) + " :message " + q(String.valueOf(f.getException().getMessage())) + "}");
          return;
        }
        state[0] = ":fail"; state[1] = f.getException().getClass().getName();
      }
      public void testAssumptionFailure(Failure f) { state[0] = ":assumption"; state[1] = f.getException().getClass().getName(); }
      public void testIgnored(Description d) {
        out.println("{:class " + q(cls) + " :method " + q(d.getMethodName()) + " :result :ignored}");
      }
      public void testFinished(Description d) {
        System.setOut(real);
        cap.flush();
        byte[] b = buf.toByteArray();
        try {
          out.println("{:class " + q(cls) + " :method " + q(d.getMethodName()) + " :result " + state[0]
              + (state[1] != null ? " :failure " + q(state[1]) : "")
              + " :stdout-bytes " + b.length + " :stdout-sha256 " + q(sha(b)) + "}");
        } catch (Exception e) { throw new RuntimeException(e); }
      }
    });
    Result r = core.run(c);
    System.setOut(real);
    real.println("junit: " + cls + " run " + r.getRunCount() + " failed " + r.getFailureCount() + " ignored " + r.getIgnoreCount());
    if (after != null) after.accept(out, cls);
    out.close();
    System.exit(0);
  }
}
