# The order mask of ANTLR 3's generated files (plan/G1.md §13, GJ1: the user, 2026-12-01). Two places of ANTLR 3.5.2's
# output follow a HashSet whose elements hash by identity, an order Java leaves unspecified (on the JDK, HotSpot's identity
# hashes): the rewrite comments `// elements: a, b, ...` (DefineGrammarItemsWalker's rewriteRefsDeep, a HashSet<GrammarAST>
# whose hashCode is its token's, and antlr-runtime's CommonToken does not override Object.hashCode), and a composite
# grammar's delegated rules (the lines after `// Delegated rules`, one method a line, blank lines between). order_mask
# sorts each comment's list and the delegated rules' method lines in their own slots; nothing else moves. Read by
# bin/ref-g1's antlr_digests and bin/antlr-g1 run (exec'd: python3 -I reads no module path).
import re

def order_mask(b):
    out = []
    for l in b.split(b'\n'):
        m = re.match(rb'^(\s*// elements: )(.*)$', l)
        out.append(m.group(1) + b', '.join(sorted(x.strip() for x in m.group(2).split(b','))) if m else l)
    i = 0
    while i < len(out):
        if re.match(rb'^\s*// Delegated rules\s*$', out[i]):
            j, slots = i + 1, []
            while j < len(out) and (out[j] == b'' or re.search(rb'throws RecognitionException \{ (return )?g\w+\.\w+\(', out[j])):
                if out[j] != b'':
                    slots.append(j)
                j += 1
            for s, v in zip(slots, sorted(out[s] for s in slots)):
                out[s] = v
            i = j
        else:
            i += 1
    return b'\n'.join(out)
