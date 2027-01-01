# mJarvis — private-use Android assistant (security baseline)

mJarvis is a personal-use derivative of [Mika](https://github.com/wangzan101/Mika), based on upstream commit `530dbc8b28dcad41811c4969579f4498bd8fe04b`. The original Apache-2.0 license, NOTICE and third-party notices remain in this repository. The Kotlin namespace stays unchanged to retain compatibility with the existing modules; the installable application ID is `com.ishnar.mjarvis`.

This branch is a **security-first development baseline**, not a safe-to-install release. Do not install the original APK or an unverified build on a personal phone.

## Changes

- Launcher name and separate application ID/version; original Mika main remains untouched.
- Remove autonomous approval bypass in the action executor; read/ordinary changes remain automatic. External, irreversible, unknown and payment actions require a present phone owner or are denied. Sensitive confirmations are not task-wide. Agent tools/prompts align with those rules.
- No stored device PIN/password or locked-screen automation. Direct SMS reading/verification-code processing and SMS database writes disabled. Sending SMS must receive explicit approval.
- No background personal-data permission grants or auto-recovery of revoked permissions/accessibility/wireless debugging; use Android's permission UI. Root commands not exposed.
- Disable upstream APK update checks/download/install and automatic updates; remove preset mirrors. Local development only. Disable LAN/public relay/Tailscale remote modes and direct remote device/call/miniapp mutations for now. Authenticated USB task access is retained, subject to the same action policy.
- System-trusted HTTPS by default; loopback HTTP retained. Networked local LLMs need an HTTPS endpoint. Disable Android backup of app data.
- Configure bundled Linux runtime before package restoration to use official PyPI/npm registries; process environment pins these defaults without trusting an unsafe host. Future runtime builds use official sources and never bake build-machine proxy settings. The original rootfs archive is **not rebuilt in this commit**; the runtime configuration is rewritten before use.
- Pin Gradle distribution SHA-256 and retain third-party license notices.

## Validation and remaining gates

Run `python3 tools/mjarvis_security_check.py` for static policy invariants. Focused JVM tests in `ApprovalPolicyTest`, `ApprovalStoreTest`, `DeviceAccessSettingsTest` cover changed policy. Full Gradle/Android build, upstream suite, arm64 emulator network tests and functionality regression remain mandatory. No binary or release is published by this branch.

Before installing: resolve OSV advisories and pin/verify all Gradle/Go/Python dependencies, rebuild and compare native binaries and rootfs, verify signed APK using an independent test key, and test in a clean isolated Android environment with no accounts. Inspect notification/UI sensitive-text redaction and app allowlisting; direct SMS read is blocked but other UI/input surfaces require additional guards. Verify each approval and refusal path, Android permission revocation, network egress/TLS and all kept features. Restore authenticated, scope-limited remote access only after dedicated security tests. Do not assume these initial controls prove absence of backdoors.

### Baseline checks performed (2026-12-31)

- 23/23 offline static invariants passed; `git diff --check` clean.
- Compiled the actual `ApprovalPolicy`, `RunProvenance` and `DeviceAccessSettings` against their source-defined JVM types with the checksummed official Kotlin 2.1.20 compiler. JUnit ran 4 focused tests successfully (policy matrix / one-use approvals / device credentials rejected / old credentials discarded).
- Compiled and executed the actual `ApprovalStore` and `AtomicFiles` persistence smoke test: fresh config, legacy autonomous=true and re-enable attempt all remained off.
- These are focused JVM and static tests, not the entire Android or Gradle suite. Installation and runtime network tests have not been performed.

### First dependency and compile follow-up

- Upgrade jsoup 1.18.3 → 1.23.2 to address [GHSA-65r4-943x-97jj](https://osv.dev/vulnerability/GHSA-65r4-943x-97jj) and [GHSA-pmhh-3w7g-xqp8](https://osv.dev/vulnerability/GHSA-pmhh-3w7g-xqp8). Official Maven JAR checksum matched; actual existing HtmlReader regression tests passed (4/4).
- Do not build or embed the Tailscale companion while public remote access is deliberately disabled. This reduces the APK attack surface and removes exposure to its currently flagged Go dependencies in that disabled module. Keep source and notices for a future reviewed reintroduction.
- Full compile attempt: official Android SDK 36, build-tools 35.0.0, JDK 17 and Gradle 8.11.1 were independently downloaded and checksummed. Gradle failed during configuration resolving Android Gradle plugin 8.7.3 from official repositories; the Android source compiler was not reached. Retry with a normal verified Maven/Google Gradle connection; never disable TLS or use an untrusted mirror.
- Tests above do not establish functional parity or safety of the full application. Remaining Linux runtime advisories require a fresh signed/rootfs build and network tests before real-device use.

### Build toolchain and signing follow-up (2026-12-31)

- Android's [API support matrix](https://developer.android.com/build/releases/about-agp#api-level-support) lists AGP 8.9.1 as the minimum for compileSdk 36; the inherited 8.7.3 pin was below that minimum. Pin AGP 8.10.1 and Kotlin 2.2.21, within the documented [AGP/Gradle/JDK compatibility](https://developer.android.com/build/releases/agp-8-10-0-release-notes#compatibility) and [Kotlin compatibility](https://kotlinlang.org/docs/gradle-configure-project.html) ranges. Keep Gradle 8.11.1, JDK 17, minSdk and targetSdk unchanged. This version change still requires full build and regression validation.
- A fresh cloud network probe successfully retrieved both official plugin marker POMs through HTTPS (curl, Java HTTP client, Gradle); Gradle also retrieved AGP/Kotlin module metadata. The scratch dependency-resolution probe did not complete due to its own missing JDK/variant-selection configuration. This does not establish full project plugin resolution or compilation.
- Remove the inherited post-build signing task and its Mika key rotation lineage. mJarvis release output is unsigned until deliberately signed with an independent owner-controlled release key. For initial isolation tests use the local debug build only. Before personal deployment, create/store the independent release key securely off-repository, sign the aligned APK with Android SDK apksigner, and run `apksigner verify --verbose --print-certs` on the final APK to compare against the intended certificate fingerprint. Do not reuse the upstream key, debug-key lineage, passwords or upstream release workflow; never commit key material. No key has been generated and no APK has been signed.

- Static branch checks: 25/25 invariants passed against the pinned baseline sources plus this patch, including API-36 toolchain pins and absence of the inherited release signing task. No full application build or signing was attempted in this follow-up.

### Runtime dependency recheck (2026-12-31)

Run `python3 tools/mjarvis_runtime_audit.py` manually to check the actual committed runtime manifest against the [OSV API](https://google.github.io/osv.dev/api/). It sends only public Alpine package names and versions, groups packages by source origin, and exits nonzero on a finding or an incomplete check. No scheduled CI workflow is added. Its three offline unit tests passed.

The committed Alpine runtime currently contains 102 packages (75 unique source package/version pairs). All 75 pairs were checked; 52 unique advisories match 7 groups. The signature-verified official v3.22 APKINDEX has newer versions for each group; OSV returned no matches for those seven upgraded versions on this date.

| Source origin | Bundled version | Signed-index candidate |
|---|---|---|
| busybox | 1.37.0-r20 | 1.37.0-r24 |
| openssl | 3.5.9-r0 | 3.5.10-r0 |
| expat | 2.10.0-r0 | 2.11.0-r0 |
| libfontenc | 1.1.8-r0 | 1.1.10-r0 |
| nodejs | 22.23.5-r0 | 22.24.0-r0 |
| sqlite | 3.49.2-r1 | 3.49.2-r2 |
| zlib | 1.3.2-r1 | 1.4-r0 |

The official newer minirootfs 3.22.8 was checksum-verified, but it still contains the vulnerable base busybox/OpenSSL/zlib versions. The inherited builder keeps base packages from minirootfs even when the branch index is newer, so simply switching the minirootfs version is insufficient. Implement verified base package replacement (including file ownership, database, script/trigger integrity, and dependency closure), rebuild the archive from signed sources, and retest on isolated arm64. The scratch re-resolution was bounded and did not complete; no runtime archive or package lock was changed. The inherited sandbox build tools' 36 Python unit tests passed. Advisory matching does not imply every issue is reachable, and absence of matches does not establish safety.

### Successful development APK build (2026-12-31)

- Build succeeded in a disposable cloud environment from code baseline `62d8fd8a16193dfaa276cb198529a626dbaf7b72` plus the documentation/audit-tool-only changes in `0fdc6124`. The original main branch was not modified. Official SDK 36, Build Tools 35.0.0, JDK 17 and pinned Gradle 8.11.1 downloads were checksum-verified. The Gradle proxy was configured for that invocation and Android preferences pointed to a writable isolated directory.
- Full Core Kotlin compilation succeeded (5m 24s). After downloading the remaining official Compose compiler dependency, `:app:assembleDebug -PdevInstall` succeeded (11m 11s on a warmed cache). We used JDK 17, a 6 GiB Gradle heap, `-Pkotlin.compiler.execution.strategy=in-process -Pkotlin.incremental=false`. The debug package was 192,195,921 bytes, application ID `com.ishnar.mjarvis.dev`, version `0.1.0-mjarvis-alpha01`. APK SHA-256: `90396e3084f1edbb5f6839d520a58612e9096a4eb551fe633ae32506842fb3bf`.
- Android SDK apksigner verified the generated debug APK (v2, fresh Android Debug certificate SHA-256 `8d95e4f1349d373d806516f35c17be639c4189bc59f9156cbfab5943cd84bb15`, not the upstream Mika signer). No owner release key was generated, and the APK was not uploaded to GitHub or installed.
- JUnit against the actual compiled Core and app classes: ApprovalPolicyTest, HtmlReaderTest, DeviceAccessSettingsTest, ApprovalStoreTest passed 10/10. The static policy check passed 25/25, runtime-script unit tests 36/36, newly added audit tool tests 3/3. The merged manifest confirmed separate debug application ID, no raw SMS read/receive permission, disabled backups, explicit network security configuration and protected exported providers (5/5 assertions). These are focused tests rather than a full regression suite.
- The APK contains the exact committed rootfs and packages manifest; their SHA-256 values match the repository (rootfs `7b1a5d5e336142c87098e4664a2f4a5babb2a860e5299ed0025581d2c7dbd866`, package manifest `20cd45fda0a8a15e58ce18b1ec69c3705f3dc35b02d1e6cd407ecfaaa38e6651`). Tailscale native library is absent. Existing runtime vulnerabilities therefore remain. Rebuilding and verifying this archive is still mandatory. Re-run `build-runtime.py --check`, compare actual APK-embedded archive and manifest to the new generated marker, and validate installed runtime version and packages on ARM64 (including upgrade from any preceding test build). The installer can reuse an already-ready runtime when its version marker is unchanged, so app-version-only or manifest-only changes are insufficient.
- Actual Android/ARM64 execution is **not verified**. This cloud is x86_64 without KVM, and an x86_64 launch would not validate the ARM64-only functions. Use the [release acceptance checklist](acceptance-checklist.md) in a suitable isolated ARM64 environment. Do not install this diagnostic APK on a personal phone.

### Phone-only security follow-up (2027-01-01 KST)

The first ARM64 acceptance pass must include ordinary phone-only operation,
cold reboot and Wi-Fi reconnection, a due dummy reminder while locked, and
manual recovery after permissions are revoked. See the updated
[acceptance checklist](acceptance-checklist.md). The inherited Mika FAQ is not
mJarvis setup documentation.

Found an inherited reboot gate that checked the applied permission flag but
ignored the declined consent flag. A stale applied flag could therefore bypass
the default decline when the app had previously been granted the system
permission. The gate now checks consent before acting; a declined flag wins
regardless of whether permission is still held. The earlier private diagnostic
APK predates this change and remains **not for installation**. A new full APK
build and real Android permission/reboot testing are required.

Compiled the actual RecoveryPolicy, RecoveryPermissions and BuiltinShell source with the Kotlin 2.2.21 compiler. The new regression failed against the pre-fix gate and all 14 RecoveryPolicyTest cases passed after the fix. This is a focused JVM test, not a complete APK rebuild or physical-device test.

### Document-runtime ABI and supported Alpine candidate (2027-01-01 KST)

The earlier wheel lock selected two glibc/manylinux ARM64 wheels in the musl-based
Alpine runtime: lxml 6.1.3 and cryptography 50.0.2. That is a verified ABI mismatch,
not evidence that an import was exercised on a phone. Replace both with the
same-version CPython 3.12-compatible musllinux ARM64 wheels from official PyPI.
Their declared licenses are unchanged. The new builder rejects unsupported
libc/architecture tags, Python 2-only wheels and mismatched CPython versions
before unpacking. The runtime currently targets musl 1.2; re-review the tag
ceiling if the base changes.

- Reviewed the official PyPI metadata and SHA-256 hashes for both replacement
  wheels; ELF headers and dynamic dependency entries identify AArch64 and musl.
- All 23 pinned wheel downloads matched their hashes and unpacked successfully
  into a synthetic CPython 3.12 site-packages tree. This did not execute native
  code or validate the complete Alpine runtime or document workflow.
- Added regression cases: the old builder accepted incompatible manylinux,
  non-ARM64 and newer-musl tags and Python 2-only wheels. All 40 sandbox Python
  tests now pass. The manual OSV audit now checks the Alpine manifest and
  planned PyPI wheel lock separately; 5 audit unit tests pass. OSV reported
  zero matches for the 23 wheel package/version pairs and 52 advisories in
  seven still-shipped Alpine package groups. This is not a scan of embedded
  third-party C libraries or proof of actual installed metadata.
- Before rebuilding the APK, verify the actual installed wheel metadata and
  run native imports of lxml.etree, cffi and cryptography on isolated ARM64.
  Create and reopen a one-paragraph dummy Korean DOCX using python-docx.

Alpine 3.22 community packages are no longer regularly maintained; see the
[Alpine release support matrix](https://alpinelinux.org/releases/). Prefer a
supported main-and-community branch rather than treating a 3.22 patch as the
long-term baseline. In a **resolution-only scratch probe**, the official
3.25.1 ARM64 minirootfs checksum and both APKINDEX signatures were verified
and the inherited resolver reached the download stage for 87 additional
packages. Python 3.14.11-r0, Node 26.15.1-r0, npm 12.2.3-r0, Pillow 13.0.0-r0
and pypdf 7.2.0-r0 were among them. OSV found four advisories in one BusyBox
group across 76 candidate origin/version pairs (including the actual older
base). The newer signed-index BusyBox 1.38.0-r13 had no OSV matches at this
check. Seven base entries lag the index; the existing archive builder still
cannot upgrade them. No package payloads were fetched in this probe, no
3.25 lock or rootfs was committed, and no compatibility is asserted. Validate
APK format, install scripts, native runtime and exact Python/Node behavior.
PyPI offers matching CPython 3.14 musllinux ARM64 wheels for lxml 6.1.3 and
cffi 2.1.1, but those are only migration candidates, not this lock.

The existing APK/rootfs still contains the original wheels and packages.
The revised lock and builder require a full signed-source runtime rebuild,
`build-runtime.py --check`, archive-to-APK comparison, and isolated ARM64
acceptance before producing another personal-installable build.

### Default-off Linux network and local report gate (2027-01-01 KST)

New or missing sandbox network settings now default to off. Only the actual
JSON boolean true is an opt-in; malformed values and strings such as "true"
do not grant access. Previously persisted explicit boolean choices are kept.
This controls Linux commands launched with the native network filter, not
all Android app traffic. Android HTTPS configuration and the runtime's
default registries are not an egress allowlist. On a device that cannot
enforce Linux off-mode, the launcher must refuse commands rather than silently
turn networking on. Enabling the setting can permit arbitrary Linux network
connections, so the English and Korean settings now make that risk explicit.

The three new policy regressions failed against the earlier SandboxState;
all five SandboxStateTest cases passed afterward using the actual Kotlin
source, AtomicFiles, SandboxTree and the pinned JVM dependencies (Android
and UI seams substituted in the focused harness). The rootfs installer test
expectations were adjusted for explicit consent and an offline upgrade test
was added. A dedicated on-device Kotlin test now runs native imports and
round-trips a dummy Korean DOCX in off-mode. Neither the full Android suite
nor the ARM64 test has run, and no new APK was built. Verify actual monitored
egress, including existing processes and the local app bridge, separately
from the reported setting. Model chat may independently need a configured
network provider. See the [acceptance checklist](acceptance-checklist.md).

Important Alpine migration constraint: the inherited InstallDeviceTest
explicitly documents apk-tools 3 database write failures under PRoot and
asserts apk-tools 2 on 3.22. Verify this on the isolated test device before
adopting a newer supported branch that ships apk-tools 3. Package workspaces
and offline built-in report tools must remain usable after the migration;
optional package restore is an independent test, deferred until explicit
network opt-in.

### Preserve failed optional-package migration selections (2027-01-01 KST)

An inherited restore path silently discarded non-network failures after
refreshing package indexes, including a potential apk-tools DB write error.
The failure is now preserved in a separate app-private review list before
the active retry queue is reduced. Settings shows a bounded preview in
English/Korean. Non-transient failures are not retried at every startup;
transient download/index failures remain pending. A later successful
restoration can clear the corresponding review entry. A failed write of
the review list leaves the original pending selections intact.

The old restore function failed all five new or strengthened review-list
regressions. Compiled the actual installer, state, filesystem gate, archive
extractor, process argv builder and workspace synchronization code with
Kotlin 2.2.21 and the pinned JVM libraries; Android/native/catalog/i18n seams
were substituted and the package manager was faked. Corrected the two
upgrade test fixtures to represent legacy and current home layouts (current
configure() already moves home). All 29 focused RootfsPackageRestoreTest,
RootfsInstallerTest and SandboxStateTest cases passed. The real Android
package transaction and settings UI remain unverified.

Do not infer apk-tools 3 compatibility from those JVM tests. In the exact
isolated ARM64 PRoot candidate, after explicit network opt-in use a signed
harmless optional package and verify installation, DB and file state after
reopening the sandbox, then removal. Test failed restoration and preserved
dummy workspaces separately. The old APK has not been rebuilt.

### Exact Alpine solver cross-check (2027-01-01 KST)

The inherited name-only resolver is not a full Alpine dependency solver. It
can silently accept a version-constrained dependency or ignore a conflict.
Before a new APK build, use `tools/sandbox/check-runtime-closure.py` with a
trusted host apk-tools binary of the same version as the candidate.
```sh
python3 tools/sandbox/check-runtime-closure.py \
  --archive app/src/main/assets/runtime/rootfs.tar.xz \
  --sha256 EXPECTED_ROOTFS_SHA256 \
  --manifest app/src/main/assets/runtime/packages.json \
  -- /path/to/verified/host/apk
```
The gate reads the actual installed database, checks the manifest inventory,
pins every package version, and runs the real solver with an empty repository
list, no network, no cache, no scripts, and simulation enabled in a disposable
root. It refuses version mismatch, errors or package-set changes. Use
`--installed-db` only for explicitly labeled metadata-only preflight, not
as a substitute for the actual archive check.

- The old committed 3.22.7 archive (SHA-256 previously recorded) passed exact
  102-package closure with apk-tools 2.14.12 and matching manifest. This does
  not resolve its security advisories or stale wheels.
- The signed-index 3.25.1 metadata candidate passed exact 103-package closure
  with its original minirootfs apk-tools 3.0.12-r0. A hypothetical replacement
  of the seven lagging base records passed with matching apk-tools 3.0.15-r0.
  The latter host tool came from a verified signed Alpine apk-tools-static
  package. Neither 3.25 inventory is an assembled or tested runtime. The
  updated package payloads, script/trigger behavior, ownership and actual
  Android PRoot write compatibility remain unverified.
- Fifteen real solver fixture checks passed across 2.14.12, 3.0.12 and 3.0.15,
  including good and bad minimum-version and virtual-provide constraints and
  a negative dependency. Six new tool unit tests and all 46 sandbox Python
  unit tests passed. No new APK build or Android execution was performed.

### Alpine 3.25.1 host-only prototype (2027-01-01 KST)

A real scratch package transaction succeeded with verified Alpine
apk-tools-static 3.0.15-r0 in an isolated host user/network namespace. The
pinned ARM64 3.25.1 minirootfs and signed indexes were revalidated; 94 signed
APK payloads (87 additions, 7 base replacements) passed RSA, index control
checksum, payload and metadata checks. The resulting installed database
matched all 103 expected names/versions. No scripts ran automatically.

The inspected signed lifecycle scripts required explicit setup: BusyBox
applet links and klogd group/user, certificate hook, font cache and font-scale
entries. Using verified QEMU AArch64 11.1.4 in a network-less chroot, the direct
BusyBox and font commands passed. The certificate updater encountered an
exec-format error invoking its child hook under QEMU (no binfmt registration);
executing the reviewed c_rehash hook directly succeeded and the original
certificate bundle SHA-256 remained unchanged. This is not automatic trigger
or PRoot verification. The Alpine 3.x host database uses scripts.tar.gz rather
than the inherited builder's scripts.tar.

All 23 locked wheels were independently SHA-256 verified, with CPython 3.14
musllinux lxml and cffi replacements. Installed into the scratch ARM64 guest
using offline pip (no deps, no compile); its musl loader subprocess probe
cannot exec under the host QEMU setup, so a scratch-only adapter supplied the
independently verified musl 1.2.6 version. Adapted pip check found no broken
requirements. QEMU guest runtime actually executed Python 3.14.11, Node
26.15.1, native lxml/cffi/cryptography operations, Korean DOCX/XLSX round-trips,
Pillow font rendering and a one-page PDF round-trip. This does not prove
Android PRoot, automatic package triggers, speech, OCR or device security.

- The cleaned **host-only prototype archive**, not the committed app asset,
  is 65,845,320 bytes; SHA-256 `7092c390c6bcfc3607bdd5ec474518b5551878542a5bd6c28f9cc74aaf0f4ddb`.
  Its actual archive dependency gate passed, and the existing app's JVM
  RootfsExtractor extracted 7,634 files, 1,279 directories and 860 symlinks,
  no skipped entries. Re-running native imports, Korean DOCX and Node from
  those extracted bytes passed; installed metadata matched all 23 wheel
  versions. No QEMU, test data or source wheels are inside the archive.
- OSV returned zero advisories for 76 actual Alpine origin/version pairs and
  23 PyPI wheel/version pairs. The prototype's 252 AArch64 ELF files passed
  narrow 16 KiB PT_LOAD alignment/congruence preflight. Neither result proves
  the APK safe or its native code works on a 16 KiB Android device.
- Host apk audit of the extracted archive reported exactly the intentional
  `usr/lib/python3.14/EXTERNALLY-MANAGED` removal (inherited on-demand pip
  behavior). Revisit this policy and the device audit assertion. The actual
  APK package install, persistent DB and automatic triggers must be tested
  in the target Android PRoot with signed small/simple and trigger-running
  packages. Verified `tree 2.3.2-r0` has a single executable, no lifecycle
  scripts, depends on musl; `font-dejavu 2.37-r6` has 22 font files under the
  watched directory, no own scripts, and exercises fontconfig/mkfontscale
  triggers already recorded in the candidate. Neither optional package
  is in the bundled candidate; do not use a real device or real data yet.

The archive and pinned input evidence are kept privately for continuation.
The development branch still ships the old committed rootfs; no new APK or
release has been published. Production builder changes, deterministic
rebuild and `--check`, source notices, APK verification and isolated Android
acceptance remain mandatory.

### Protect built-in reports and preserve Python add-on intent (2027-01-01 KST)

The old on-demand pip policy removed Alpine's EXTERNALLY-MANAGED marker and
shared system site-packages with built-in report dependencies. Rootfs upgrade
preserved home/workspaces but restored only Alpine apk world entries. A
legacy optional Python wheel could disappear; an optional global installation
could also overwrite or shadow built-in dependencies.

The builder now requires and retains the PEP 668 marker. Bundled report
dependencies remain pinned; optional tools should use a separate recreatable
workspace environment with dependency intent and verified hashes. This is a
package-management guard, not a security boundary against arbitrary scripts.
Before replacing the old rootfs, the installer inventories ordinary legacy
system-pip distributions (dist-info with INSTALLER=pip and valid Name/Version),
compares exact identities against the new bundle, and durably records missing
identities for Settings review. No old executable environment is copied, no
automatic Python reinstall, no package source inferred and no network enabled.
Malformed identified metadata aborts migration before old rootfs is removed.
This does not discover packages in arbitrary --target paths, user-site or
workspace venvs; preserve source/data and explicit dependency manifests, not
the old environment. MCP package caches are also separated by the bundled
runtime ID so old interpreter binaries are not mistaken for ready packages.

Verified in a network-less host experiment with the actual previously shipped
3.22.7 rootfs and the recovered 3.25.1 prototype archive: installed an original
harmless local wheel using old guest Python 3.12.16 (pip QEMU musl probe adapter),
confirmed its import from system site-packages, and retained a dummy Korean
DOCX. The actual updated RootfsInstaller ran through a focused JVM harness
with Android/native seams, swapped the actual archives in scratch, preserved
the report byte-for-byte, recorded mjarvis-dummy-tool==1.0 without running apk
or restoring Python, and removed the old executable files. Direct QEMU on the
extracted new root reopened the retained report, confirmed docx 1.2.0 and lxml
from Python 3.14 musllinux paths, and confirmed the optional tool was not
globally importable.

Separately restored the exact EXTERNALLY-MANAGED bytes from the verified
3.25 Python APK into a scratch prototype copy: the original harmless global
pip install was refused and an explicit isolated prefix install succeeded
using only the local wheel; the default built-in import was unchanged.
This used the host QEMU adapter and test-local PYTHONPATH, not a real Android
MCP launch or a complete per-tool venv test. The stored prototype archive
still predates this marker policy; the next deterministic build must retain
the marker and must not suppress audit drift. All 32 focused installer/state/
inventory JVM tests passed (the new integration test failed on the old
installer), one focused actual MCP cache-version regression passed, and all
46 sandbox Python tests passed. No rebuilt APK or device validation yet.

### Python MCP console entry points (2027-01-01 KST)

The earlier pip prefix approach could install a console script and leave a
ready marker even though its shebang still pointed to system Python and the
package could not be imported. An original local console wheel reproduced
this on the host using the actual previous McpPackageManager, with no
injected PYTHONPATH: install returned success, then the executable failed
with ModuleNotFoundError. The new Python cache layout uses a venv created at
its final path with --without-pip; bundled pip's --python option installs
into that environment. The console script is launched directly from its bin
directory. Old prefix-only markers are not reused. Installation is serialized
within the manager; nonzero, timed-out or system-killed setup commands fail
without reporting a prepared prefix, and the ready-marker command is checked.
The existing explicit install consent and network requirement remain, as
does offline reuse of an already prepared cache. npm install arguments are
unchanged.

A focused JVM test using the updated actual provisioner and a real host
process port under an isolated network namespace installed the original
local console wheel, launched it without PYTHONPATH, and obtained initialize
and tools/list responses for cold, cached and new-runtime launches.
The test verified old prefix marker rejection and recovery after simulated
marker-write failure. The same fixture failed on the previous provisioner.
The reproducible fixture generator is under tools/sandbox/fixtures; its
output wheel SHA-256 was ee3e3b142facaf647ec0069389d2975a0323399f35807bf3e356b9c27fec1353.
The Alpine 3.25 ARM64 scratch guest successfully created a --without-pip
venv, reported its own site-packages and kept the system marker. Its pip
--python child execution was blocked by the host QEMU exec-format limitation.
Do not classify this as an Android result; actual PRoot child execution and
stdio connectivity are explicit device gates. No real user packages or
credentials were used.

### Pinned Alpine 3.25 candidate builder

`tools/sandbox/build-runtime-325.py` now prepares a separate candidate output
directory from a local archived input set. It uses the exact 94 signed APK
payloads (including seven base replacements), pinned signed indices,
minirootfs, separately verified host apk-tools and QEMU, 23 CP314-compatible
wheel inputs and the reviewed 103-package manifest. It has no download path.
Actual apk-tools 3 assembles the DB in an unprivileged, network-isolated
Linux namespace; the lifecycle scripts are content-pinned and applicable
setup is reproduced by reviewed individual guest commands. The bundled
pip marker remains, the QEMU tool/wheels/test data are removed, local
apk transaction logs and generated timestamps are normalized, and package
file audit must report no drift. The script does not write the committed
APK assets. The old assets, locks and default builder are still in place.

Use the archived input directory with the same file names/structure as
the candidate lock and private checkpoint:
```sh
python3 tools/sandbox/build-runtime-325.py --inputs INPUTS --out-dir CANDIDATE
python3 tools/sandbox/build-runtime-325.py --inputs INPUTS --out-dir CANDIDATE --check
python3 tools/sandbox/runtime-sources.py SOURCEPACK --manifest CANDIDATE/packages.json \
  --pip-lock tools/sandbox/runtime/pip-325.lock
```
The source pack command requires both explicit candidate paths together
and checks the Python ABI; source collection itself remains a release gate.
The pinned candidate is not a device release. Two independently installed
and prepared file trees have been compared for file bytes, link targets and
permissions after normalization (9713 entries each, zero differences);
both independently prepared trees then ran the finalizer, producing
byte-identical 72,667,480-byte rootfs archives, packages.json and
BundledRuntime.kt. Rootfs SHA-256:
`dc56ca4f507484a197064406cba21b47d7f6bffbb6eb41c5253b43089dd7df45`.
The independent archive closure checker verified all 103 concrete
packages with apk-tools 3.0.15-r0 and no proposed package changes.
Both final host package audits reported no drift. The candidate checkpoint
is private and is not an APK. A separate clean end-to-end run of the final builder's --check then
matched all three artifacts byte-for-byte. The actual JVM RootfsExtractor
reported 7633 files, 1226 directories, 854 symlinks, zero skipped entries
on these bytes; the re-extracted archive passed ARM64 QEMU native lxml,
cffi and cryptography operations, Korean DOCX/XLSX round-trips and Node
26.15.1. Package file audit again reported no drift. All 252 AArch64 ELF
files passed the 16 KiB PT_LOAD preflight. These are host results, not
Android device acceptance; native/device validation and source collection
remain. All 50 host sandbox Python tests pass. The candidate device
test checks apk-tools 3 for Alpine 3.25, retains the file-audit check and
requires the Python marker; successful Android package writes and automatic
triggers still must be demonstrated before any personal phone installation.

### Development APK using verified Alpine 3.25 candidate

A private scratch checkout of source commit `09b6d99b7a9795e465a331ce53a5ce863df546e7`
overlaid the exact three generated candidate files (rootfs, packages.json
and BundledRuntime.kt). Gradle 8.11.1 / Temurin 17.0.21.1 / SDK 36 and
build-tools 35 assembled the debug APK in 24m 8s. The app is
`com.ishnar.mjarvis.dev` version `0.1.0-mjarvis-alpha01`, APK SHA-256
`d147aa2fb72b1cff000e4dab2fe187d689014bd1fb5b9cef5bcac08941e1e831`,
204,228,065 bytes. It passed APK Signature Scheme v2, archive CRC and
`zipalign -c -P 16 -v 4`. The actual embedded runtime and package
manifest matched the candidate byte-for-byte. Five merged-manifest/network
assertions (including default TLS/system CA and exact loopback exceptions,
backup off, no SMS read/receive, exported providers protected) and
25/25 static policy assertions passed. The Android instrumentation APK
also assembled and has the matching debug certificate. Neither APK has
been installed or run on an Android device. The main Android APK and
matching test APK are private engineering checkpoints, not releases.
No personal or owner signing credentials were generated/shared.
The original committed runtime asset remains unchanged until the
reviewed candidate can be integrated through an authorized large-file
repository workflow. The next release gate is testing on a data-free
isolated ARM64 Android device, especially the apk-tools 3 PRoot database
and lifecycle triggers, phone autonomy/permissions and Python MCP stdio.

The selected app JVM tests compiled and ran through Gradle on the actual
built source: 42/42 passed after replacing the two old upstream network
test assertions (which expected public HTTP and user CAs) with tests
requiring the deliberately hardened TLS default, exact loopback exceptions,
and system-only trust even in debug. Specifically: NetworkSecurityConfig
2/2, PythonMigrationInventory 2/2, RootfsInstaller 18/18,
RootfsPackageRestore 7/7, SandboxState 5/5 and McpPackageManager 8/8.
The main APK hash did not change after updating test-only code. Android
instrumentation package SHA-256
`6082c390c8f683d9618cf468378c388d41db96eaae16b479a0b984fc90c2f2db`,
same debug signing certificate; CRC and signature verified, no actual
device tests executed. Inherited compatibility with user-installed CAs
or LAN HTTP is intentionally restricted; any later opt-in exception needs
a separate scoped security design rather than relaxing these regression
checks.
