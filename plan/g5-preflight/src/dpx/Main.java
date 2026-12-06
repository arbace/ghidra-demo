package dpx;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.TimeUnit;

/**
 * DecompileProcess's use of a child process (Ghidra's Decompiler module), against /bin/cat: Runtime.exec(String[]),
 * waitFor(200, MILLISECONDS) on a live child, isAlive(), framed binary bursts written and flushed on stdin and read back
 * byte by byte from stdout with DecompileProcess's readToBurst, a 60,000-byte frame, 500 small round trips, destroy()
 * (not forced) of the child blocked on stdin, the streams after it, the exit status; and Runtime.exec of a missing
 * executable. Every line is printed; the JDK's run is the reference.
 */
public class Main {
    static InputStream in;
    static OutputStream out;

    static int readToBurst() throws IOException {
        int cur;
        for (;;) {
            do { cur = in.read(); } while (cur > 0);
            if (cur == -1) break;
            do { cur = in.read(); } while (cur == 0);
            if (cur == 1) {
                cur = in.read();
                if (cur == -1) break;
                return cur;
            }
            if (cur == -1) break;
        }
        throw new IOException("Decompiler process died");
    }

    static void burst(int type) throws IOException { out.write(new byte[] {0, 0, 1, (byte) type}); }

    /** a frame: burst 14, the payload (no NUL byte), burst 15, as DecompileProcess's writeString */
    static void frame(byte[] payload) throws IOException {
        burst(14); out.write(payload); burst(15);
    }

    /** reads a frame's payload: burst 14, bytes up to the next NUL, burst 15 */
    static byte[] readFrame() throws IOException {
        int t = readToBurst();
        if (t != 14) throw new IOException("alignment: " + t);
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        int cur;
        for (;;) {
            cur = in.read();
            if (cur == -1) throw new IOException("died in frame");
            if (cur == 0) break;
            b.write(cur);
        }
        // the terminator's rest: 0* 1 15
        do { cur = in.read(); } while (cur == 0);
        if (cur != 1) throw new IOException("bad terminator " + cur);
        cur = in.read();
        if (cur != 15) throw new IOException("alignment end: " + cur);
        return b.toByteArray();
    }

    static byte[] payload(int n, int seed) {
        byte[] p = new byte[n];
        for (int i = 0; i < n; i++) {
            int v = (i * 31 + seed) & 0xff;
            p[i] = (byte) (v == 0 ? 0x80 : v);  // every byte value but NUL, 1..255
        }
        return p;
    }

    static long sum(byte[] b) { long s = 0; for (byte x : b) s = s * 131 + (x & 0xff); return s; }

    public static void main(String[] args) throws Exception {
        String[] exepath = {"/bin/cat"};
        Process p = Runtime.getRuntime().exec(exepath);
        boolean exited = p.waitFor(200, TimeUnit.MILLISECONDS);
        System.out.println("waitFor(200 ms) on a live child: " + exited);
        in = p.getInputStream();
        out = p.getOutputStream();
        System.out.println("isAlive: " + p.isAlive());
        System.out.println("streams: " + in.getClass().getName() + " " + out.getClass().getName()
                           + " " + p.getErrorStream().getClass().getName());

        // a command: burst 2, three frames, burst 3, flushed; the response read back
        burst(2); frame("registerProgram".getBytes()); frame("0".getBytes()); frame(payload(60000, 7)); burst(3);
        out.flush();
        int t = readToBurst();
        byte[] a = readFrame(), b = readFrame(), c = readFrame();
        int e = readToBurst();
        System.out.println("command: bursts " + t + "," + e + " frames '" + new String(a) + "' '" + new String(b) + "' "
                           + c.length + " bytes sum " + sum(c) + " (want " + sum(payload(60000, 7)) + ")");

        // 500 small round trips, as the decompiler's queries and the replies
        long s = 0; int n = 0;
        for (int i = 0; i < 500; i++) {
            byte[] q = payload(1 + (i * 37) % 300, i);
            frame(q);
            out.flush();
            byte[] r = readFrame();
            if (r.length == q.length && sum(r) == sum(q)) n++;
            s = s * 7 + r.length;
        }
        System.out.println("round trips: " + n + " of 500 equal, lengths' hash " + s);
        System.out.println("available after the replies: " + in.available());

        // destroy() (not forced) while the child blocks on stdin
        p.destroy();
        int st = p.waitFor();
        System.out.println("after destroy: waitFor " + st + ", exitValue " + p.exitValue() + ", isAlive " + p.isAlive());
        System.out.println("waitFor(200 ms) after the end: " + p.waitFor(200, TimeUnit.MILLISECONDS));
        try { System.out.println("read after destroy: " + in.read()); }
        catch (IOException x) { System.out.println("read after destroy: " + x); }
        try { out.write(1); out.flush(); System.out.println("write after destroy: ok"); }
        catch (IOException x) { System.out.println("write after destroy: " + x); }

        // a child that ends on its own: its stdout at EOF (readToBurst's -1: "Decompiler process died")
        Process q = Runtime.getRuntime().exec(new String[] {"/bin/sh", "-c", "printf '\\000\\000\\001\\006'; exit 3"});
        in = q.getInputStream(); out = q.getOutputStream();
        System.out.println("sh: burst " + readToBurst());
        try { readToBurst(); System.out.println("sh: no EOF"); }
        catch (IOException x) { System.out.println("sh: " + x.getMessage()); }
        System.out.println("sh: waitFor " + q.waitFor() + ", isAlive " + q.isAlive());

        // a missing executable: IOException
        try {
            Runtime.getRuntime().exec(new String[] {"/nonexistent/os/linux_x86_64/decompile"});
            System.out.println("missing: started");
        }
        catch (IOException x) { System.out.println("missing: " + x.getMessage()); }
        System.out.println("done");
    }
}
