# bin/lib/tests-g3.bash: what bin/ref-g3 junit and bin/test-g3 share of G3's tests (plan/tests-g3.edn; plan/G3.md §8 step 6).
# Sourced after $repo, $src, $top and $ARBACE_GHIDRA_STORE are set (bin/lib/store.bash). Defines:
#   tests_g3_classes          the 23 classes, plan/tests-g3.classes
#   tests_g3_slas             the .sla paths of plan/tests-g3.edn's :slas, relative to the tree's top
#   tests_g3_cp TREE          plan/tests-g3.edn's java.class.path with $tree as TREE, one entry a line
#   tests_g3_tree DIR W1      the private tree: the pinned tree copied into DIR (DIR/TOP), the :slas put in from G1's
#                             reference work tree W1 (W1/sleigh/run1/ghidra/REL), each checked against ref/sla-jdk26.edn's
#                             SHA-256 first (as bin/run-g3 tree checks x86-64.sla and AARCH64.sla), the test sets' Gradle
#                             directories that java.class.path names made (empty)
#   tests_g3_pinned_clean     fails when the pinned tree was written to (newer than its tarball)
#   tests_g3_written TREE     the tree's files written after its layout (DIR/.laid-out, touched last by tests_g3_tree and by
#                             bin/ref-g3's jars), build/ aside, relative to TREE, sorted: what the runs wrote (the .sla.lock
#                             files, x86.sla recompiled by SleighLanguageProviderTest's children)
tests_g3_classes() { grep -v '^ *$' "$repo/plan/tests-g3.classes"; }
tests_g3_slas() { sed -n '/^ *:slas \[/,/\]/p' "$repo/plan/tests-g3.edn" | grep -o '"Ghidra/[^"]*\.sla"' | tr -d '"'; }
tests_g3_cp() {
  sed -n 's/^ *:properties {"java.class.path" "\([^"]*\)".*/\1/p' "$repo/plan/tests-g3.edn" | tr ':' '\n' | sed "s|^\\\$tree/|$1/|"
}
tests_g3_tree() {
  local d=$1 W1=$2 rel s want e n=0
  [ -d "$src/Ghidra" ] || { echo "tests-g3: no pinned tree at $src (bin/fetch-ghidra)" >&2; return 1; }
  # every .sla checked before the copy, so a bad one costs nothing
  for rel in $(tests_g3_slas); do
    s=$W1/sleigh/run1/ghidra/$rel
    want=$(grep -o "{:spec \"${rel%.sla}.slaspec\" [^}]*" "$repo/ref/sla-jdk26.edn" | sed -n 's/.*:sha256 "\([0-9a-f]*\)".*/\1/p')
    [ -n "$want" ] && [ -f "$s" ] && [ "$(sha256sum "$s" | cut -d' ' -f1)" = "$want" ] \
      || { echo "tests-g3: $s is not ref/sla-jdk26.edn's (${want:-no row})" >&2; return 1; }
  done
  rm -rf "$d"; mkdir -p "$d"; cp -a "$src" "$d/"
  for rel in $(tests_g3_slas); do cp "$W1/sleigh/run1/ghidra/$rel" "$d/$top/$rel"; n=$((n + 1)); done
  while IFS= read -r e; do
    case $e in
      "$d/$top"/*/build/classes/java/*) mkdir -p "$e" ;;
      "$d/$top"/*) ;;
      *) echo "tests-g3: a class-path entry outside the private tree: $e" >&2; return 1 ;;
    esac
  done < <(tests_g3_cp "$d/$top")
  touch "$d/.laid-out"
  echo "tests-g3: tree $d/$top, $n .sla files from G1's reference" >&2
}
tests_g3_pinned_clean() {
  [ -z "$(find "$src" -type f -newer "$ARBACE_GHIDRA_STORE/src/$(edn_str "$repo/pin/ghidra.edn" file)" | head -1)" ] \
    || { echo "tests-g3: the pinned tree $src was written to" >&2; return 1; }
}
tests_g3_written() {
  find "$1" -type f -newer "$(dirname "$1")/.laid-out" ! -path '*/build/*' | sed "s|^$1/||" | LC_ALL=C sort
}
