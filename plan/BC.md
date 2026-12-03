# BC: bouncycastle's provider roots for G2 (GH16 (a), A19's risk)

2026-11-17, overnight (round 52), light: nothing fetched, no build, each process under 1 GiB. Arbace at next `42bf8614b`
(= main), stage 0 of next's worktree, javac's tool `gate-exe/javac-8526ceb9d1ea3ff0bd68`. Arbace's record: its journal,
2026-11-17, "Ghidra G2 BC" (branch `n-g2-bc`).

## 1. What A19 found, and what it asks

`CertTool`'s static initializer runs `Security.addProvider(new BouncyCastleProvider())`. bcprov 1.86's provider constructor
loads `PACKAGE + NAME + "$Mappings"` for each NAME of its nine tables (`ClassUtil.loadClass`: a class the loader cannot find is
skipped, `null`), makes each by `newInstance()` and calls its `configure`, which registers the services as class-name
strings; `Provider.Service.newInstance` makes those by `Class.forName` and `getConstructor` (Arbace's `Provider` variant: by
reflection for any provider that is not the JDK's). No analysis sees either name: A3's cut (javac's `-implicit:class`) and
j2g's closed world follow types, not strings. So the program must name both, to the cut as roots and to j2g as roots for
reflection.

## 2. The roots (`bin/bc-roots`, `plan/bc/`)

`bin/bc-roots` (python3 -I, 50 MB, 20 s) reads bcprov's, bcutil's and bcpkix's pinned sources jars at release 25's layer and
Ghidra's pinned tree, and writes `plan/bc/roots.edn` (the tables, the tiers, Ghidra's names, sizes), `plan/bc/all-services.edn`
(every asked `$Mappings` with its service classes), `plan/bc/modules.edn` (G2's three modules) and
`plan/bc/resources/META-INF/native-image/org.bouncycastle/bcprov-jdk18on/reflect-config.json`.

**The tables.** The provider asks for **108** `$Mappings` classes (DIGESTS 24, SYMMETRIC_GENERIC 7, SYMMETRIC_MACS 3,
SYMMETRIC_CIPHERS 40, ASYMMETRIC_GENERIC 6, ASYMMETRIC_CIPHERS 21, KEYSTORES 3, SECURE_RANDOMS 1, KDFS 3), all present in the
sources. The binary jar has **130** `$Mappings` classes (A19's 131 counted `asn1/x509/PolicyMappings` too, a correction); the 22
it does not ask for are `org.bouncycastle.pqc.jcajce.provider.*`'s, `BouncyCastlePQCProvider`'s tables.

**The services.** Each `$Mappings` file's string constants that name a class of the jar (`PREFIX + "X"`, a literal
`org.bouncycastle.` name, `X.class.getName() + "$Y"`), checked against the sources (the top-level file, each nested name
declared in it): **1,414** service classes over the 108, with setup()'s own 26 `put`s (both branches of its revocation-checker test; X509Store, X509StreamParser, the broken
PBE ciphers, CertPathValidator/Builder, CertStore). Only Skein's MAC names are built in a loop (`Skein$SkeinMac_` +
size), so the whole set undercounts Skein's; no tier needs it.

**The tiers: what ghidra.net reaches on "BC".** JDK providers come first, so the provider is reached only where Ghidra names
"BC" or the JDK has no such algorithm:

| tier | key | `$Mappings` | service class |
|---|---|---|---|
| tests | `CertificateFactory.X.509` (`CertTool.loadCertificates`, `JcaX509CertificateConverter.setProvider("BC")` in `loadPkcs7Certificates`) | `asymmetric.X509` | `asymmetric.x509.CertificateFactory` |
| tests | `KeyFactory.RSA`; a BC certificate's `getPublicKey` through the key info converter `RSA$Mappings` registers | `asymmetric.RSA` | `asymmetric.rsa.KeyFactorySpi` |
| tests | `Signature.SHA256WITHRSA` (`X509CertificateImpl.verify(PublicKey)` by BC's helper, in `buildCertificateChain`) | `asymmetric.RSA` | `asymmetric.rsa.DigestSignatureSpi$SHA256` |
| certtool | `KeyPairGenerator.RSA` on "BC" (`request`) | `asymmetric.RSA` | `asymmetric.rsa.KeyPairGeneratorSpi` |
| certtool | `Signature.SHA512WITHRSA` on "BC" (`request`'s `JcaContentSignerBuilder`) | `asymmetric.RSA` | `asymmetric.rsa.DigestSignatureSpi$SHA512` |
| certtool | `Cipher.AES` (the PEM key's `AES/CBC/PKCS5Padding` on "BC", `pkcs12`'s `loadKeyPair`) | `symmetric.AES` | `symmetric.AES$ECB` |
| certtool | `SecretKeyFactory.PBKDF-OPENSSL` (the PEM key's derivation: no JDK provider has it, so `savePrivateKey` too) | `symmetric.OpenSSLPBKDF` | `symmetric.OpenSSLPBKDF$PBKDF` |

| set | `$Mappings` | services | static closure of bcprov (files of 2,986) |
|---|---:|---:|---:|
| tests (`CertToolTest`'s paths) | 2 | 3 | 1,085 |
| **certtool** (the tests and CertTool's two commands; recommended) | **4** | **7** | 1,192 |
| all (every name of the tables) | 108 | 1,414 | 2,114 |

A19's lists had no run of the reference (R2 not run): the tiers are read from the sources (A19-1 (a)'s way); R2's loaded classes
check them (§5).

**Ghidra's names, by artifact** (`Utility`, `Generic`, `DB`, main and test: 5 files of `ghidra.net`): 21 bcprov classes
(`X500Name`, `asn1.x509.*`, `util.io.pem.*`, `BouncyCastleProvider`, ...), 18 bcpkix (`cert.*`, `cms.CMSSignedData`,
`openssl.*`, `operator.*`, `pkcs.*`), none of bcutil. Their static closure (bin/census-g1.py's kind: imports, same package,
qualified names; an over-approximation of javac's) reaches 1,040 bcprov files, 38 bcutil and 98 bcpkix; with the tier, 1,127
bcprov files.

## 3. How a plan declares them: the existing keys fit

- **The cut**: `bin/java-project`'s `:closure {:roots [...] :optional [...]}` (A3). A root names a class's file, a nested class
  by dots (`org.bouncycastle.jcajce.provider.asymmetric.RSA.Mappings`: `resolve_roots` walks back to `RSA.java`; a `$` would
  not resolve).
- **j2g's roots for reflection**: native-image's reachability metadata (A6, J2G-SPEC §4.1, "Roots from a program's metadata"):
  a `reflect-config.json` under `META-INF/native-image/` of a module's `:resources` directory, which `bin/java-project read`
  puts in `WORK/resources.jars` and `--build-program` gives j2g as a `--resources DIR`. bcprov ships no metadata, so the demo
  writes it: one entry a class, its no-argument constructor (`<init>`), on `condition.typeReachable`
  `BouncyCastleProvider`. j2g's reader (`arbace.j2g.meta/metadata-roots`) reads it as 11 conditional entries, each rooting
  the class's `<clinit>` and `<init>` (checked on stage 0, 0.48 GiB).
- No `:reflect-roots` key exists, and none is needed: a new key would duplicate A6. Under G2's default `:roots :all` (every
  member of the program's own classes) the cut alone already makes the constructors; the metadata keeps them under
  `:roots :entry`, and names the dependency on reflection where a reader of the plan finds it.

## 4. The plan entry (`plan/tests-g2.edn`, `plan/bc/modules.edn`)

- Generic's `:replace` removes the three binary jars (`bcprov`, `bcutil`, `bcpkix` 1.86) and adds the modules `bcprov` and
  `bcpkix` (bcutil comes with bcpkix's `:deps`); `:add-module-files ["bc/modules.edn"]` appends the three modules
  (bin/test-g2 plan's new key: a file of modules, relative to `plan/`).
- **bcprov**: `:closure :roots` the provider, the certtool tier's 4 `$Mappings` and 7 services, Ghidra's 21 names (32 roots);
  `:optional` the 308 bcprov classes the static closure of bcpkix's and bcutil's needs reaches (taken when they resolve, so
  bcpkix's cut finds them on its source path); `:resources ["$repo/plan/bc/resources"]` (the reflect-config).
- **bcutil**: `:deps ["bcprov"]`, `:optional` its 38 classes bcpkix's closure reaches.
- **bcpkix**: `:deps ["bcprov" "bcutil"]`, `:roots` Ghidra's 18 names, `:optional` the other 80 of its closure.

**Proved light** (in Arbace's worktree `n-g2-bc`): `bin/test-g2 plan` merges 15 modules (`bcprov bcutil bcpkix` last);
Arbace's `bin/java-project plan` resolves the merged program (0.49 GiB, 1.5 s): the order `... junit bcprov bcutil bcpkix
Generic DB ...`, Generic's class path without a bouncycastle jar, bcprov's 32 roots, 308 optional, its resources directory.
**The cut over bcprov alone** (`bin/java-project sources`, a plan of the 32 roots, no optional; the process tree capped at 1
GiB, peak 1.01 GB summed, 57 s): **1,286 files kept, 0 left out, 1 round**; every root's file kept and its class compiled
(`X509$Mappings`, `RSA$Mappings`, `AES$Mappings`, `OpenSSLPBKDF$Mappings`, `x509.CertificateFactory`, `rsa.KeyFactorySpi`,
`rsa.KeyPairGeneratorSpi`, `DigestSignatureSpi$SHA256`, `$SHA512`, `AES$ECB`, `OpenSSLPBKDF$PBKDF`). **The control**: of the
108 asked `$Mappings`, the cut keeps the 4 rooted and 3 more its static references reach (`keystore.BC`, `drbg.DRBG`,
`kdf.HKDF`, the files, not their `Mappings` classes): the 101 others are invisible to it, as A19 said.

## 5. Decided (taken overnight, round 52; the recommended option each)

- **BC-1: which roots.** (a) Taken: the certtool tier (the tests' 2+3 and CertTool's commands' 2+4: `CertTool` is a class of
  Generic's main, its `request` and `pkcs12` paths reachable by any test that runs it); the other 104 `$Mappings` absent, which
  the provider skips (`ClassUtil.loadClass` returns `null`), as a JVM does with a trimmed jar. (b) The tests' tier alone (one
  `$Mappings` and four services fewer). (c) All 108 and 1,414 (bcprov's static closure 2,114 files of 2,986, near all of it).
- **BC-2: the mechanism.** (a) Taken: the existing keys, A3's `:closure` and A6's metadata in bcprov's `:resources`; no
  Arbace change. (b) A `:reflect-roots` key in bin/java-project's model writing the metadata itself: a second way to say what
  A6 says.
- **BC-3: bcutil's and bcpkix's cut.** (a) Taken: from Ghidra's names, with the static closure of their needs as `:optional`
  (bcprov 308, bcutil 38, bcpkix 80); R2's loaded classes check it (§6). (b) `:optional ["**"]` for the three (all that
  compiles: 2,986 + 543 + 775 files read and translated).
- **BC-4: the plan's shape.** (a) Taken: the modules made by `bin/bc-roots` into `plan/bc/modules.edn`, merged by bin/test-g2's
  `:add-module-files`, so the lists are regenerated, not hand-kept. (b) The lists inline in `plan/tests-g2.edn` (430 lines).
- **BC-5: the sources jars' module-info.java** (queue 404, the VM, 2026-11-19). The three sources jars carry a
  `module-info.java` at their root. Arbace's `bin/java-project` leaves it out of the file lists (the class path) but
  not out of the unpacked tree, which sits on javac's `-sourcepath`. javac then compiles in single-module mode as
  `org.bouncycastle.provider`, so every module that depends on bcprov failed M3's first read. Generic, DB, Generic.test and
  DB.test failed with "package java.awt / javax.swing / java.beans / org.apache.commons.lang3 / org.jspecify.annotations
  is not visible (... module org.bouncycastle.provider does not read it)". bcprov's own cut was wrong too: 1,334 files and
  55 failed reads on "cannot find symbol". Taken: each module's demo patch `patches/<m>-1.86-module-info.patch` deletes
  the file; `bin/bc-roots.py` writes the `:patches`. With it, bcprov's cut is 1,248 files, bcutil and bcpkix have 0 left
  out, and DB.test reads 22 of 22 with 0 javac errors. The general fix, an unpack without `module-info.java`, is Arbace's.

## 6. What the main host must run by day

- The three modules' sources and read (javac's tool and repr/java, about 1-2 GiB):
  `bin/test-g2 plan`, then in Arbace's checkout `bin/java-project read WORK/program WORK/jp --only bcprov,bcutil,bcpkix
  --root ghidra=STORE/src/ghidra-Ghidra_12.2_build --root antlr=STORE/work/g1/antlr/gen --root arbace=/root/arbace --root
  repo=REPO --repository STORE/deps/maven` (WORK the store's `work/test-g2`): the three closures' reports
  (`WORK/jp/closure/*/report.edn`), bcpkix's 18 roots resolving, `WORK/jp/resources.jars/*-bcprov/META-INF/native-image/...`
  present.
- After R2 (`bin/ref-g2 junit`, by hand): the `org.bouncycastle` classes `CertToolTest`'s run loads against the tiers
  (`plan/bc/roots.edn`): a loaded `$Mappings` or service class outside the certtool tier joins `TIER_KEYS` in
  `bin/bc-roots.py`, then `bin/bc-roots`.
- Job 7's build (`bin/test-g2 build`) then carries them; j2g's `report.edn` `:metadata` lists the 11 roots (`:roots-absent`
  empty).
