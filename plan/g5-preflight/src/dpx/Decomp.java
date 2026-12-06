package dpx;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.concurrent.TimeUnit;

/**
 * The pinned decompiler (Ghidra's Decompiler/os/linux_x86_64/decompile, args[0]) as DecompileProcess starts and speaks to
 * it, without a program: an unknown command (the decompiler's "Bad command" reply, bursts 6, 16, 17, 7), flushNative for an
 * architecture never registered (DecompileProcess's generateException path: bursts 6, 10, two strings, 11), then stdin
 * closed (the decompiler's own exit on EOF); a second child destroyed while it blocks on stdin.
 */
public class Decomp {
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

    /** the bytes up to the next burst and its type, as DecompileProcess's readToBuffer */
    static String readToBuffer(int[] type) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        int cur;
        for (;;) {
            for (;;) { cur = in.read(); if (cur <= 0) break; b.write(cur); }
            if (cur == -1) throw new IOException("Decompiler process died");
            do { cur = in.read(); } while (cur == 0);
            if (cur == 1) {
                cur = in.read();
                if (cur > 0) { type[0] = cur; return b.toString(); }
            }
            if (cur == -1) throw new IOException("Decompiler process died");
        }
    }

    static void write(int type) throws IOException { out.write(new byte[] {0, 0, 1, (byte) type}); }

    static void writeString(String s) throws IOException { write(14); out.write(s.getBytes()); write(15); }

    static void command(String name, String... params) throws IOException {
        write(2); writeString(name);
        for (String p : params) writeString(p);
        write(3);
        out.flush();
    }

    static Process start(String exe) throws Exception {
        Process p = Runtime.getRuntime().exec(new String[] {exe});
        System.out.println("waitFor(200 ms): " + p.waitFor(200, TimeUnit.MILLISECONDS) + ", isAlive " + p.isAlive());
        in = p.getInputStream();
        out = p.getOutputStream();
        return p;
    }

    public static void main(String[] args) throws Exception {
        Process p = start(args[0]);
        int[] t = new int[1];

        command("bogusCommand");
        int h = readToBurst();
        int s = readToBurst();
        String msg = readToBuffer(t);
        int c = readToBurst();
        System.out.println("bad command: bursts " + h + " " + s + " '" + msg + "' " + t[0] + " " + c);

        command("flushNative", "0");
        h = readToBurst();
        int x = readToBurst();
        int a = readToBurst(); String type = readToBuffer(t); int ta = t[0];
        int b = readToBurst(); String text = readToBuffer(t); int tb = t[0];
        int e = readToBurst();
        System.out.println("flushNative 0: bursts " + h + " " + x + " [" + a + " '" + type + "' " + ta + "] [" + b + " '" + text
                           + "' " + tb + "] " + e);

        out.close();
        System.out.println("stdin closed: waitFor " + p.waitFor() + ", isAlive " + p.isAlive() + ", read " + in.read());

        Process q = start(args[0]);
        q.destroy();
        System.out.println("destroyed: waitFor " + q.waitFor() + ", isAlive " + q.isAlive());
        System.out.println("done");
    }
}
