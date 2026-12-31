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
