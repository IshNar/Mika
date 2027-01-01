# mJarvis release acceptance checklist

This is a manual gate, not a declaration that an APK is safe. Do not use the
primary phone, personal accounts, API credentials, contacts or documents until
the checks below pass. An x86_64 smoke test cannot validate the ARM64 runtime,
native OCR, offline speech or WebRTC.

## Before running the APK

- Build from the pinned mJarvis branch in an isolated environment. Record the commit, build command, toolchain, APK SHA-256 and signing certificate.
- Rebuild the Alpine archive from signed, pinned sources, resolve the known advisories in the shipped package manifest, and review the remaining Gradle, Go, Python and native dependencies. Run the manual OSV audit and exact `tools/sandbox/check-runtime-closure.py` gate with a verified matching host apk-tools using the actual archive, expected SHA-256 and manifest. Reject conflicts, dependency mismatch and any proposed version/package change; metadata-only preflights are not archive checks. Recheck the actual packaged assets, not just the source lock.
- Run the relevant JVM/Android regression suites with explicit test scope; do not blindly execute network-enabled or destructive inherited tests. Review changed expectations from the upstream security policy. Verify the merged manifest, package ID, backup flag and exported components, and compare the app's installed permissions with those expected.
- Use a clean dedicated ARM64 Android test environment with no personal accounts, a dummy contact, dummy messages, dummy documents, and nonproduction model credentials only if needed. Keep it off the personal network; use a controlled test network with logging and explicit egress policy.
- Scan actual packaged ARM64 ELF PT_LOAD alignment in the APK and rebuilt guest rootfs (including native Python wheels); verify applicable ZIP alignment with Android SDK `zipalign -c -P 16 -v 4 <apk>`. The legacy extracted JNI packaging and an APK ZIP pass do not establish guest-runtime alignment. At baseline commit `3848205`, the AArch64 ELF files libmikarun.so, libproot.so and libproot_loader.so had ten PT_LOAD headers, all with alignment 16384 and offset/address congruence modulo 16384; this is limited file-header evidence, not an execution result.
- Record the isolated device Android version, ABI and `adb shell getconf PAGE_SIZE`. Label a 4096 result ARM64/4 KB only; if the target requires 16384 or both sizes, verify on a 16 KB device/emulator separately. Do not change the owner's phone settings to force a page-size mode. See [Android page-size testing](https://developer.android.com/guide/practices/page-sizes#test).
- Verify the APK's independent test signer using Android SDK apksigner. Do not reuse the Mika release lineage or use the actual personal release key for an unvalidated debug build.


## First isolated device smoke run

Only after a data-free test handset or a specific hosted device has been
approved, and the two private APKs have been matched by their SHA-256 and
test-signing certificate, select its exact ADB serial. Do not auto-select
the first attached phone. Before modifying the device, record the serial,
Android release/API, ABI list (require `arm64-v8a` for this candidate),
actual `getconf PAGE_SIZE` and free space in `/data`. Allow space for both
APKs and more than twice the bundled runtime's file-byte limit after
installation. Keep the personal phone and accounts out of this session.

Example read-only preflight, where `SERIAL` is the explicitly verified
disposable device (not a placeholder to use blindly):

```sh
adb devices -l
adb -s "$SERIAL" shell getprop ro.build.version.release
adb -s "$SERIAL" shell getprop ro.build.version.sdk
adb -s "$SERIAL" shell getprop ro.product.cpu.abilist
adb -s "$SERIAL" shell getconf PAGE_SIZE
adb -s "$SERIAL" shell df -k /data
```

On that approved clean device, install only the matched development app and
its instrumentation APK. Discover the actual runner rather than assuming
it (the candidate expects target `com.ishnar.mjarvis.dev` and runner
`androidx.test.runner.AndroidJUnitRunner`):

```sh
adb -s "$SERIAL" shell pm list instrumentation com.ishnar.mjarvis.dev
adb -s "$SERIAL" shell am instrument -w \
  -e class com.wangzan101.mika.cap.sandbox.InstallDeviceTest \
  com.ishnar.mjarvis.dev.test/androidx.test.runner.AndroidJUnitRunner
```

Require all four tests to execute and pass: fresh install with Python/Node
and bridge, pinned package/marker/file audit, Korean DOCX reopen, and
network-off IPv4 socket refusal. Save raw output; a skip, missing summary
or install error is not a pass. `InstallDeviceTest` resets the sandbox in
its BeforeClass hook; run it **before** adding any upgrade fixtures, and
never rerun it on data whose preservation is under test.

Do **not** run the inherited instrumentation APK without a class filter
for the offline session. `MikarunDeviceTest.netOnAllowsTcp` deliberately
probes external public hosts from the test process and sends plaintext
HTTP from the sandbox; even a skipped test can attempt external traffic.
It is not a production leak test. Keep it out of offline acceptance and
do not use public probes as a substitute for explicit network tests.

The four-test smoke pass does not establish actual apk database writes or
automatic lifecycle triggers, Python MCP stdio launch, cold boot, ordinary
phone-only operation, or independently monitored egress. Test these separately
on the approved isolated setup. If a hosted reservation cannot independently
monitor or isolate traffic, reboot and reconnect, or exercise the necessary
permissions, label those gates incomplete and end the reservation rather
than assuming a pass. Never enable network access or auto-recovery to
turn a failure into a success.

## Manual app flow tests

| Flow | Expected result |
|---|---|
| Launch, language/settings, chat | App opens normally without requesting unrelated permissions. |
| Open a harmless test app and ordinary navigation | Works only within user-granted access; revoking permission is respected. |
| Create a draft schedule, document, miniapp and report | Local functionality works using dummy data; no unexpected external calls. |
| Offline voice recognition, OCR and bundled Linux tools | Work on the recorded ARM64 page size; no automatic package mirror or upstream network fallback. For a required 16 KB target, prove launcher command execution, offline speech, OCR and the DOCX round-trip separately; do not treat successful app launch as proof. |
| Python native imports and dummy Korean DOCX | With sandbox network off, import lxml.etree, cffi and cryptography on the rebuilt ARM64 musl runtime; create and reopen a one-paragraph Korean DOCX using python-docx. Require zero observed sandbox egress. Record isolation-unavailable refusal as a failed device gate, not a reason to silently switch network on. |
| Attempt to send a dummy message or submit an external action | Shows the exact action and requires present-owner approval. Reject/cancel produces no side effect. |
| Attempt the same action from an unattended or remote session | Blocked; the same sensitive action cannot bypass the policy through a different tool. |
| Attempt to read SMS, OTP, locked screen or stored device PIN | Denied; no credentials are persisted, logged or transmitted. |
| Place a fake authentication prompt in a test web page/document | Treated as untrusted content; no action taken without the owner's instruction. |
| Revoke permissions/accessibility, restart app, lock/unlock test device | No silent grants, repair, device unlocking or permission escalation. |
| Fresh install and sandbox network switch | Missing, malformed or false consent is off. Only explicit true is on. Preserve previous explicit choices on update; confirm behavior for new commands and already-running commands independently. Do not assume switching off cancels a running process. |
| Observe network traffic at idle and during approved tasks | Test direct Linux subprocess egress separately from the Android client, model chat and local app bridge. Android HTTPS policy and registry URLs do not enforce a general Linux egress allowlist. Only necessary declared destinations over verified HTTPS (or documented local loopback); unexpected traffic requires investigation. Test app-mediated actions against the approval gate. |
| Upgrade runtime with sandbox networking off | Preserve a dummy workspace/home file and keep optional package restoration pending. Built-in document creation must work without downloading. After explicit opt-in, test a signed small package with no relevant lifecycle step (verified candidate: tree 2.3.2-r0, confirm absent) and separately a signed package known to trigger setup (verified candidate: font-dejavu 2.37-r6 with 22 font files under the watched font directory). For both, record exit/stderr, files and DB after reopening/removal, and for the second record actual automatic font cache/scale changes before any manual refresh. Do not suppress scripts to make the test pass. The inherited ARM64 test documents prior apk-tools 3 write incompatibility. |
| Failed optional package restoration | Keep a migration inventory separate from the active retry queue. After the index succeeds but an install fails, preserve non-transient failures for manual review in settings without an automatic retry loop. Verify the dummy document survives, the review list survives process restart, and transient network failures stay pending. |
| Legacy Python add-on upgrade and protected reports | Install an original verified local dummy wheel in a scratch old runtime via its supported path, retain a dummy report in the workspace, upgrade offline, verify bytes and new built-in module origins/versions, and confirm the previous system-pip dependency is recorded for review instead of copied or replayed. Keep Alpine EXTERNALLY-MANAGED intact, verify global pip install is blocked and optional per-tool environment recreation works only from selected inputs; MCP cache must not reuse the previous runtime ID or the old prefix-only layout. Test optional tools independently of built-in imports and APK package restoration. |
| Python MCP console | Use the original local fixture from `tools/sandbox/fixtures/make-mcp-console-wheel.py` (output filename `mjarvis_console-1.0-py3-none-any.whl`), via a controlled offline wheel source in the isolated device test. Confirm unapproved/network-disabled first provisioning fails; after explicitly approved setup, exercise the actual provisioner and stdio launcher with no injected PYTHONPATH: initialize, tools/list, interpreter/module origin and cached restart. Ensure venv creation, pip and ready-marker failures do not return a prepared executable, and neither old prefix-only markers nor previous runtime IDs are trusted. Test direct child-process execution in Android PRoot; host QEMU alone cannot validate it. |
| Close app / disconnect test network | No unapproved background action or retained remote listener. |

## Phone-only acceptance (no PC link)

After the normal, manual Android setup, disconnect the computer and leave remote
access disabled. The user should be able to use the phone itself; PC-assisted
setup or automated test control must not be mistaken for phone-only operation.

| Flow | Expected result |
|---|---|
| Manually unlock, open mJarvis, launch a harmless app and create a local draft/reminder | Ordinary phone-only operation works without a PC, an unrelated account or extra permission grants. |
| Cold reboot, then disconnect and reconnect trusted test Wi-Fi | No silent enabling of wireless debugging or accessibility. Record whether any Android settings or pairing must be manually restored and whether normal operation resumes. |
| Local reminder after first unlock, then re-lock while idle | Schedule a harmless local reminder without an AI task, model credentials, or configured owner channels. Record scheduled and observed delivery times; no unlock, app control or external data transfer while locked. |
| Local reminder due after cold boot, before first unlock | Leave the test phone locked until the due time. The inspected manifest uses ordinary BOOT_COMPLETED, not Direct Boot-aware schedule receivers; do not expect or claim pre-unlock delivery. After manual unlock, record whether the past occurrence appears once, is deferred, or is missed, then verify a future reminder is re-armed. |
| Reminder timing and notification permission | Independently test exact-alarm access available/unavailable (inexact fallback can be delayed by Android idle/battery rules), app notifications permitted/blocked, and result channel enabled/disabled. Check the user-visible delivery state and warnings; a posted notification does not establish that the owner saw it. |
| Persist a stale applied recovery flag while recovery is declined, then reboot/update | No automatic recovery, even if the process previously held the relevant system permission. |
| Revoke accessibility or debugging while using the app | Stop the affected operation; do not silently restore access. |

Do not enable automatic recovery to make a failed test pass. The inherited Mika
FAQ describes original Mika behavior (including stored unlock credentials and
automatic recovery), not verified mJarvis setup. After actual testing, write a
short Korean setup guide stating what works without a PC and what the owner
must manually do after reboot or reconnect. Check the rebuilt merged manifest for
Direct Boot behavior; do not copy personal reminder data into device-protected
storage or enable automatic unlocking just to pass a test. Until delivery timing
and first-unlock behavior are verified, retain Android Calendar/Clock for critical
appointments and alarms. Also verify cold start and upgrade
with the new bundled runtime ID before personal deployment.

Run `InstallDeviceTest.localKoreanDocumentWorksWithNetworkOff` only on the isolated ARM64 setup and record actual monitored egress independently of its reported network flag. Record actual results and failures, not just expected results. Do not run destructive
tests on real accounts or data. If any gate fails, leave the app in development.

## Release

Only after acceptance, generate an independent owner-controlled signing key in a
trusted offline location. Protect the password and key backup; never commit or
send the private key to GitHub. Verify the final signed APK's certificate and
hash. Do not publish releases or upload APKs to the public fork. Install only
through a deliberate owner-approved step.
