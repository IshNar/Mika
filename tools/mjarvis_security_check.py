#!/usr/bin/env python3
"""Static branch invariants; complements, not replaces, compilation and emulator testing."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

R = Path(__file__).resolve().parents[1]
A = R / "app/src/main/java/com/wangzan101/mika"
C = R / "core/src/main/kotlin/com/wangzan101/mika/core"
P = R / "core/src/main/resources/prompts"
def read(p): return p.read_text()
checks = {}
def check(name, result):
    checks[name] = bool(result)
    print(("PASS " if result else "FAIL ") + name)

check("application ID isolated", 'applicationId = "com.ishnar.mjarvis"' in read(R/"app/build.gradle.kts"))
app_build = read(R/"app/build.gradle.kts")
check("no upstream signing task or lineage", all(s not in app_build for s in ["signReleaseApks", "mikaReleaseStoreFile", "mikaOldStoreFile", "mika.lineage", "--next-signer"]))
check("API 36 build toolchain pinned", 'compileSdk = 36' in app_build and 'agp = "8.10.1"' in read(R/"gradle/libs.versions.toml") and 'kotlin = "2.2.21"' in read(R/"gradle/libs.versions.toml"))
check("launcher name", ET.parse(R/"app/src/main/res/values/strings.xml").find(".//string[@name='app_name']").text == "mJarvis")
manifest=ET.parse(R/"app/src/main/AndroidManifest.xml").getroot()
ns="{http://schemas.android.com/apk/res/android}"
perms={n.get(ns+"name") for n in manifest.findall("uses-permission")}
check("no raw SMS read/receive permissions", not perms.intersection({"android.permission.READ_SMS","android.permission.RECEIVE_SMS"}))
check("Android backup disabled", manifest.find("application").get(ns+"allowBackup") == "false")
check("unsafe autonomous mode never accepted", "override fun autonomous(): Boolean = false" in read(A/"settings/ApprovalControl.kt") and "MutableStateFlow(false)" in read(A/"settings/ApprovalStore.kt"))
check("action gate not bypassed by autonomy", "if (autonomous || approvals.autonomous())" not in read(C/"action/ConfirmDecision.kt"))
check("critical remote and unattended actions denied", "run.ownerTask && run.origin == RunOrigin.Ui && run.attendance != Attendance.Unattended" in read(C/"action/Approval.kt"))
check("one-time approvals for outward actions", "!level.outward" in read(C/"action/Approval.kt"))
check("no device credentials retained", "override fun credential(): DeviceCredential? = null" in read(A/"settings/DeviceAccessSettings.kt"))
check("no lock-screen automated opt-in", "require(!on)" in read(A/"settings/DeviceAccessSettings.kt") and "virtualDisplayWhileLocked: Boolean = false" in read(A/"settings/DeviceAccessSettings.kt"))
check("no startup bulk data grants", "PhoneDataAutoGrant.watch" not in read(A/"MikaApp.kt"))
check("permissions checked without auto grant", "permissionsOf(access).all(::has)" in read(A/"cap/phonedata/PhoneDataSupport.kt"))
check("no accessibility/wireless permission auto recovery", "permissions.applyWhenRunning(control.status)" not in read(A/"cap/phone/setup/BuiltinShellRecovery.kt") and "accessibilityRepair.watch(" not in read(A/"cap/phone/setup/BuiltinShellRecovery.kt"))
check("raw SMS tools not advertised", '"sms_code"' not in read(C/"cap/phonedata/PhoneData.kt"))
check("root commands unavailable", "fun commandsAllowed(): Boolean = false" in read(A/"cap/phone/setup/RootControl.kt"))
check("public remote access disabled", "private val relayOn get() = false" in read(A/"mcp/McpRuntime.kt") and "private val tailscaleOn get() = false" in read(A/"mcp/McpRuntime.kt"))
check("LAN remote listener disabled", "McpModes.listen(false, usb.enabled.value)" in read(A/"mcp/McpRuntime.kt"))
check("original auto-updates blocked", "updatesAllowed = false" in read(A/"MikaApp.kt") and "check(updatesAllowed)" in read(A/"about/ApkUpdater.kt"))
check("mirror selection is disabled", "return MirrorSettings.OFF" in read(A/"about/UpdateMirrors.kt"))
net=ET.parse(R/"app/src/main/res/xml/network_security_config.xml").getroot()
check("TLS required for public endpoints", net.find("base-config").get("cleartextTrafficPermitted")=="false" and all(x.get("src")!="user" for x in net.iter("certificates")))
check("official package registries enforced at runtime", all(s in read(A/"cap/sandbox/RootfsInstaller.kt") and s in read(A/"cap/sandbox/ProcRunner.kt") for s in ["https://pypi.org/simple","https://registry.npmjs.org/"]))
check("no instructions to use SMS codes", "sms_code" not in read(P/"capabilities/phonedata.md") and "sms_code" not in read(P/"feedback/tools.md"))
check("Gradle distribution hash pinned", re.search(r"^distributionSha256Sum=[0-9a-f]{64}$",read(R/"gradle/wrapper/gradle-wrapper.properties"),re.M) is not None)
print(f"\n{sum(checks.values())}/{len(checks)} static invariants passed.")
raise SystemExit(0 if all(checks.values()) else 1)
