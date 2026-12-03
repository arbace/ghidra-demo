# The class paths of G1's reference (bin/ref-g1's definitions, restated for the G3 tools): the ten modules in the DAG's
# order, each one's upstream modules and Gradle api dependencies; cp_runtime W, SoftwareModeling's runtime class path over
# the work tree W (W/classes/MODULE, W/resources/MODULE) as ref-g1 compiled it. Sourced after bin/lib/store.bash.
m2=$ARBACE_GHIDRA_STORE/deps/maven
jar() { local g a v; IFS=: read -r g a v <<<"$1"; echo "$m2/${g//.//}/$a/$v/$a-$v.jar"; }
modules=(Utility Generic DB Gui Help Docking FileSystem Project Graph SoftwareModeling)
declare -A up api
up[Utility]=""; up[Generic]="Utility"; up[DB]="Generic"; up[Gui]="Generic"; up[Help]="Gui"; up[Docking]="Help"
up[FileSystem]="DB Docking"; up[Project]="Generic FileSystem"; up[Graph]="Docking"; up[SoftwareModeling]="Project Graph"
api[Utility]=""
api[Generic]="com.google.guava:guava:32.1.3-jre com.google.guava:failureaccess:1.0.1 com.google.j2objc:j2objc-annotations:2.8 org.jdom:jdom2:2.0.6.1 org.apache.logging.log4j:log4j-api:2.26.1 org.apache.logging.log4j:log4j-core:2.26.1 org.apache.commons:commons-collections4:4.6.0 org.apache.commons:commons-compress:1.27.1 commons-codec:commons-codec:1.18.0 org.apache.commons:commons-lang3:3.20.0 org.apache.commons:commons-text:1.10.0 commons-io:commons-io:2.19.0 com.google.code.gson:gson:2.13.2 com.google.errorprone:error_prone_annotations:2.41.0 org.bouncycastle:bcpkix-jdk18on:1.86 org.bouncycastle:bcprov-jdk18on:1.86 org.bouncycastle:bcutil-jdk18on:1.86"
api[DB]=""; api[Gui]="com.formdev:flatlaf:3.5.4"
api[Help]="net.java.dev.timingframework:timingframework:1.0 javax.help:javahelp:2.0.05"
api[Docking]=""; api[FileSystem]=""; api[Project]="org.tukaani:xz:1.9"
api[Graph]="net.sf.jung:jung-api:2.1.1 net.sf.jung:jung-algorithms:2.1.1 net.sf.jung:jung-graph-impl:2.1.1 net.sf.jung:jung-visualization:2.1.1 org.jgrapht:jgrapht-core:1.5.1 org.jgrapht:jgrapht-io:1.5.1 org.jheaps:jheaps:0.13"
api[SoftwareModeling]="msv:msv:20050913 msv:xsdlib:20050913 org.antlr:antlr-runtime:3.5.2 msv:isorelax:20050913"
runtime_only="msv:relaxngDatatype:20050913"
closure() {
  local seen=" " out=()
  visit() { local x; for x in ${up[$1]}; do visit "$x"; done; case "$seen" in *" $1 "*) ;; *) seen+="$1 "; out+=("$1") ;; esac; }
  visit "$1"; echo "${out[@]}"
}
cp_runtime() {
  local W=$1 parts=() x c
  for x in $(closure SoftwareModeling); do parts+=("$W/classes/$x" "$W/resources/$x"); done
  for x in $(closure SoftwareModeling); do for c in ${api[$x]}; do parts+=("$(jar "$c")"); done; done
  for c in $runtime_only; do parts+=("$(jar "$c")"); done
  local IFS=:; echo "${parts[*]}"
}
