# bin/ref-g5.d/knobs/slowpipe.py EXE [ARG...]: the slowpipe knob's decompiler (plan/G5-judging.md §2). Runs EXE (the pinned
# decompiler) as its child and relays both pipes, the JVM's stdin to the child and the child's stdout to the JVM, each
# chunk cut into pieces of 1-512 bytes, every piece written after a sleep of 0-2 ms (a seeded generator a direction:
# SLOWPIPE_SEED, default 5; SLOWPIPE_MAX_MS, default 2). So every message of the protocol reaches the other side late and
# in fragments, as no ordinary run delivers it. stderr is the child's own. SIGTERM (Process.destroy) is passed on to the
# child; stdin's EOF closes the child's stdin; the exit status is the child's (0x80 + signal as the shell gives it).
import os, random, signal, subprocess, sys, threading, time

exe = sys.argv[1:]
seed = int(os.environ.get('SLOWPIPE_SEED', '5'))
max_ms = float(os.environ.get('SLOWPIPE_MAX_MS', '2'))
child = subprocess.Popen(exe, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)

def relay(src, dst, rnd, close_dst):
    try:
        while True:
            b = os.read(src, 65536)
            if not b:
                break
            i = 0
            while i < len(b):
                n = rnd.randint(1, 512)
                time.sleep(rnd.uniform(0, max_ms) / 1000.0)
                os.write(dst, b[i:i + n])
                i += n
    except OSError:
        pass
    finally:
        if close_dst:
            try: os.close(dst)
            except OSError: pass

def term(sig, frame):
    try: child.send_signal(signal.SIGTERM)
    except OSError: pass
    os._exit(128 + signal.SIGTERM)

signal.signal(signal.SIGTERM, term)
t_in = threading.Thread(target=relay, args=(0, child.stdin.fileno(), random.Random(seed), True), daemon=True)
t_out = threading.Thread(target=relay, args=(child.stdout.fileno(), 1, random.Random(seed + 1), False), daemon=True)
t_in.start(); t_out.start()
st = child.wait()
t_out.join()
sys.stdout.flush()
os._exit(st if st >= 0 else 128 - st)
