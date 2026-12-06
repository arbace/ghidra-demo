# The demo's locations, resolved once for every script of bin/ (sourced after it sets $repo; never /root hard-coded):
#   ARBACE               Arbace's checkout (github.com/arbace/arbace). Default: the nearest directory above this clone that
#                        is an Arbace checkout (a clone kept inside Arbace's .tmp/, as this host keeps .tmp/ghidra/repo),
#                        else ../arbace beside this clone.
#   ARBACE_GHIDRA_STORE  the shared store of pinned inputs and work (never committed): Ghidra's tarball and tree under src/,
#                        the Maven artifacts under deps/maven/ in Maven's layout, the runs under work/. Default: the
#                        directory that holds this clone when the clone is Arbace's .tmp/ghidra/NAME, else
#                        $ARBACE/.tmp/ghidra.
#   GHIDRA_DEMO_JDK      jdk26u's tree (its build's images/jdk runs the references, the oracle tier): $JDK, else jdk26u
#                        beside Arbace's checkout. JDK itself is left as the caller set it (Arbace's tools read it too).
if [ -z "${ARBACE:-}" ]; then
  d=$(cd "$repo/.." && pwd)
  while [ "$d" != / ]; do
    if [ -x "$d/bin/arbace-go" ] && [ -d "$d/arbace" ] && [ -e "$d/.git" ]; then ARBACE=$d; break; fi
    d=$(dirname "$d")
  done
  [ -n "${ARBACE:-}" ] || ARBACE=$(cd "$repo/.." && pwd)/arbace
  unset d
fi
export ARBACE
if [ -z "${ARBACE_GHIDRA_STORE:-}" ]; then
  if [ "$(basename "$(dirname "$repo")")" = ghidra ] && [ -d "$(dirname "$repo")/../../.git" ]; then
    ARBACE_GHIDRA_STORE=$(cd "$repo/.." && pwd)
  else
    ARBACE_GHIDRA_STORE=$ARBACE/.tmp/ghidra
  fi
fi
export ARBACE_GHIDRA_STORE
export GHIDRA_DEMO_JDK=${JDK:-$(dirname "$ARBACE")/jdk26u}
# GHIDRA_DEMO_RESOLVE_ONLY=1: the locations alone, nothing made (bin/demo, before it decides where the store is)
if [ "${GHIDRA_DEMO_RESOLVE_ONLY:-}" = 1 ]; then return 0; fi
mkdir -p "$ARBACE_GHIDRA_STORE"
if [ -z "${TMPDIR:-}" ]; then
  export TMPDIR=$ARBACE_GHIDRA_STORE/tmp
fi
mkdir -p "$TMPDIR"

# edn_str FILE KEY: the string value of a top-level :KEY "..." line.
edn_str() { sed -n "s/^[ {]*:$2 \"\\([^\"]*\\)\".*/\\1/p" "$1" | head -1; }
# edn_num FILE KEY: the number value of a top-level :KEY N line.
edn_num() { sed -n "s/^[ {]*:$2 \\([0-9][0-9]*\\).*/\\1/p" "$1" | head -1; }
