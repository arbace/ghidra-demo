# G1's two premises at the oracle tier (by hand, 2026-11-15)

JDK: /root/jdk26u/build/linux-x86_64-server-release/images/jdk, `javac 26.0.2.1-internal`, OpenJDK 26.0.2.1-internal (build 26.0.2.1-internal-adhoc.root.jdk26u).
Sources: Arbace's fixture test/programs/junit4 at commit ba27c43dc (branches java-night, w-retire-3), extracted by git archive; sources jars from
/root/arbace/.tmp/maven (hamcrest-core-1.3-sources.jar sha256 e223d2d8..0f84df, junit-4.13.2-sources.jar sha256 34181df6..9e3a... see full below).
Flags as the fixture's program.edn: `--release 25 -Xlint:none -encoding UTF-8`. Scratch: /root/arbace/.tmp/ghidra/premises.
Full hashes: hamcrest-core sources e223d2d8fbafd66057a8848cc94222d63c3cedd652cc48eddc0ab5c39c0f84df; junit sources 34181df6482d40ea4c046b063cb53c7ffae94bdf1b1d62695bdf3adf9dea7e3a.

## 1. The JDK's javac rejects AnyOf/AllOf

Command: `javac --release 25 -Xlint:none -encoding UTF-8 -d out $(find src-h -name '*.java')` over the unpatched hamcrest-core 1.3 sources: exit 1, 2 errors.

- org/hamcrest/core/AnyOf.java:50 `return anyOf(Arrays.asList(matchers));`: "error: no suitable method found for anyOf(List<Matcher<? super T#1>>)";
  `AnyOf.<T#2>anyOf(Iterable<Matcher<? super T#2>>)` "is not applicable (inference variable T#3 has incompatible bounds, equality constraints: Matcher<? super CAP#1>, lower bounds: Matcher<? super T#1>)"
- org/hamcrest/core/AllOf.java:60 `return allOf(Arrays.asList(matchers));`: the same, for allOf.

With Arbace's patch (hamcrest-core-1.3-javac.patch, `Arrays.<Matcher<? super T>>asList(matchers)`) the same javac compiles hamcrest-core with exit 0.
JUnit 4.13.2 unpatched (against the patched hamcrest) is rejected too: Result.java:192-194.. "unreported exception ClassNotFoundException" (GetField.get); with junit-4.13.2-jdk18.patch exit 0.

Verdict: CONFIRMED. The JDK's javac rejects the same two calls, at the same lines, as javac on Arbace does (per the patch's description); no divergence of javac on Arbace found.
Not compared here: the exact diagnostic text of javac on Arbace (not run; only the rejection of the same two calls and the JDK's own messages).

## 2. The junit4 fixture's expected output on the JDK

Commands (patched hamcrest-core and JUnit built as modules as above, then runner and tests):
`javac $F -cp out-j:out-h -d out-r runner/src/arbace/junit/EdnRun.java`, `javac $F -cp out-j:out-h -d out-t $(find tests/src ...)` (both exit 0), then
`java -cp out-r:out-t:out-j:out-h arbace.junit.EdnRun $(cat runs/all.args)` (args: the six classes demo.tests.{BasicsTest,RulesTest,MatchersTest,ParamTest,TimeoutTest,Absent}).

Result: exit status 2 = runs/all.code (2); stdout 46 lines, `diff run.out runs/all.out` empty; stderr empty.

Verdict: CONFIRMED. The fixture prints its expected output (runs/all.out, byte for byte) and exit code on the JDK's java.
