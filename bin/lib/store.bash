# The shared store of pinned inputs (never committed): Ghidra's tarball and tree under src/, the Maven
# artifacts under deps/maven/ in Maven's layout. ARBACE_GHIDRA_STORE names it; by default the directory
# that holds this clone when the clone is Arbace's .tmp/ghidra/repo, else Arbace's main checkout's.
# Sourced by bin/ after it sets $repo.
if [ -z "${ARBACE_GHIDRA_STORE:-}" ]; then
  if [ "$(basename "$(dirname "$repo")")" = ghidra ] && [ -d "$(dirname "$repo")/../../.git" ]; then
    ARBACE_GHIDRA_STORE=$(cd "$repo/.." && pwd)
  else
    ARBACE_GHIDRA_STORE=/root/arbace/.tmp/ghidra
  fi
fi
export ARBACE_GHIDRA_STORE
mkdir -p "$ARBACE_GHIDRA_STORE"
if [ -z "${TMPDIR:-}" ]; then
  export TMPDIR=$ARBACE_GHIDRA_STORE/tmp
fi
mkdir -p "$TMPDIR"

# edn_str FILE KEY: the string value of a top-level :KEY "..." line.
edn_str() { sed -n "s/^[ {]*:$2 \"\\([^\"]*\\)\".*/\\1/p" "$1" | head -1; }
# edn_num FILE KEY: the number value of a top-level :KEY N line.
edn_num() { sed -n "s/^[ {]*:$2 \\([0-9][0-9]*\\).*/\\1/p" "$1" | head -1; }
