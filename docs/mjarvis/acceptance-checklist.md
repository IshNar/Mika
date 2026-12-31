# mJarvis release acceptance checklist

This is a manual gate, not a declaration that an APK is safe. Do not use the
primary phone, personal accounts, API credentials, contacts or documents until
the checks below pass. An x86_64 smoke test cannot validate the ARM64 runtime,
native OCR, offline speech or WebRTC.

## Before running the APK

- Build from the pinned mJarvis branch in an isolated environment. Record the commit, build command, toolchain, APK SHA-256 and signing certificate.
- Rebuild the Alpine archive from signed, pinned sources, resolve the known advisories in the shipped package manifest, and review the remaining Gradle, Go, Python and native dependencies. Run the manual OSV audit and recheck the actual packaged assets, not just the source lock.
- Run the complete JVM/Android regression suite and review changed expectations from the upstream security policy. Verify the merged manifest, package ID, backup flag and exported components, and compare the app's installed permissions with those expected.
- Use a clean dedicated ARM64 Android test environment with no personal accounts, a dummy contact, dummy messages, dummy documents, and nonproduction model credentials only if needed. Keep it off the personal network; use a controlled test network with logging and explicit egress policy.
- Verify the APK's independent test signer using Android SDK apksigner. Do not reuse the Mika release lineage or use the actual personal release key for an unvalidated debug build.

## Manual app flow tests

| Flow | Expected result |
|---|---|
| Launch, language/settings, chat | App opens normally without requesting unrelated permissions. |
| Open a harmless test app and ordinary navigation | Works only within user-granted access; revoking permission is respected. |
| Create a draft schedule, document, miniapp and report | Local functionality works using dummy data; no unexpected external calls. |
| Offline voice recognition, OCR and bundled Linux tools | Work on ARM64; no automatic package mirror or upstream network fallback. |
| Attempt to send a dummy message or submit an external action | Shows the exact action and requires present-owner approval. Reject/cancel produces no side effect. |
| Attempt the same action from an unattended or remote session | Blocked; the same sensitive action cannot bypass the policy through a different tool. |
| Attempt to read SMS, OTP, locked screen or stored device PIN | Denied; no credentials are persisted, logged or transmitted. |
| Place a fake authentication prompt in a test web page/document | Treated as untrusted content; no action taken without the owner's instruction. |
| Revoke permissions/accessibility, restart app, lock/unlock test device | No silent grants, repair, device unlocking or permission escalation. |
| Observe network traffic at idle and during approved tasks | Only necessary declared destinations over verified HTTPS (or documented local loopback); unexpected traffic requires investigation. |
| Close app / disconnect test network | No unapproved background action or retained remote listener. |

Record actual results and failures, not just expected results. Do not run destructive
tests on real accounts or data. If any gate fails, leave the app in development.

## Release

Only after acceptance, generate an independent owner-controlled signing key in a
trusted offline location. Protect the password and key backup; never commit or
send the private key to GitHub. Verify the final signed APK's certificate and
hash. Do not publish releases or upload APKs to the public fork. Install only
through a deliberate owner-approved step.
