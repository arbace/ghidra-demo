// G2's diagnostic for ThreadedXmlParserTest.testBadXml (job 7's round 3, plan/G2.md section 12.1, cause 3): the test's malformed
// XML parsed as the test parses it, and on stderr what hasNext() throws (the parser thread's stored exception, which the test
// swallows) and what the error handler saw. In package ghidra.xml for ThreadedXmlPullParserImpl's package-private constructor.
// Run by RefJUnitG2 after that class, only under -Drefjunit.diag.xml=true (the Go run's property): stderr alone, no judged line.
package ghidra.xml;

import java.io.ByteArrayInputStream;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXParseException;

public class RefJUnitXmlDiag {
  public static void run() {
    String bad = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + "<doc>" +
      "<project name=\"foo\"/>" + "<project name=\"foo\"/" + "<project name=\"foo\"/>" +
      "<project name=\"foo\"/>" + "<project name=\"foo\"/>" + "<project name=\"foo\"/>" +
      "<project name=\"foo\"/>" + "</doc>";
    final SAXParseException[] seen = new SAXParseException[2];
    ErrorHandler h = new ErrorHandler() {
      public void error(SAXParseException e) { seen[0] = e; }
      public void fatalError(SAXParseException e) { seen[1] = e; }
      public void warning(SAXParseException e) { }
    };
    try {
      ThreadedXmlPullParserImpl p =
        new ThreadedXmlPullParserImpl(new ByteArrayInputStream(bad.getBytes()), "refjunit-diag", h, false, 3);
      try {
        p.start("doc");
        while (p.hasNext()) p.next();
        System.err.println("refjunit-diag: the parse ended with no exception");
      }
      catch (Throwable t) {
        System.err.println("refjunit-diag: caught (with its causes):");
        t.printStackTrace();
      }
      System.err.println("refjunit-diag: handler error: " + seen[0]);
      System.err.println("refjunit-diag: handler fatalError: " + seen[1]);
      p.dispose();
    }
    catch (Throwable t) {
      System.err.println("refjunit-diag: the diagnostic failed:");
      t.printStackTrace();
    }
  }
}
