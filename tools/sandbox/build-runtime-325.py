#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a pinned Alpine 3.25 ARM64 candidate in a disposable Linux x86_64 user/network namespace.

Inputs are the exact archived signed index, minirootfs, APK and wheel files in
runtime/candidate-325.lock.json and runtime/pip-325.lock. No downloads occur.
Writes candidates only to the specified output directory, not committed APK assets.
--check rebuilds and compares all three candidate outputs byte-for-byte.
"""
import argparse
import gzip
import hashlib
import importlib.util
import io
import json
import lzma
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("legacy_builder", HERE / "build-runtime.py")
legacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legacy)
LOCK = HERE / "runtime/candidate-325.lock.json"
PIP_LOCK = HERE / "runtime/pip-325.lock"
FILES = ("rootfs.tar.xz", "packages.json", "BundledRuntime.kt")
NS = ["unshare", "-Urn"]
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "TZ": "UTC", "HOME": "/root", "PYTHONDONTWRITEBYTECODE": "1", "PIP_CONFIG_FILE": "/dev/null", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONHASHSEED": "0"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, sha):
    data = path.read_bytes()
    require(digest(data) == sha, f"SHA-256 mismatch: {path.name}")
    return data


def run(args, *, allowed_stderr=None, show=False, expected_exit=0):
    r = subprocess.run(NS + [str(a) for a in args], env=ENV, capture_output=True, text=True)
    require(r.returncode == expected_exit, f"{args[0]} failed ({r.returncode}): {r.stdout[-2000:]} {r.stderr if len(r.stderr) <= 4000 else r.stderr[:2000]+r.stderr[-2000:]}")
    if allowed_stderr is not None:
        require(r.stderr.strip() == allowed_stderr, f"Unexpected stderr from {args[0]}: {r.stderr}")
    if show or r.stderr:
        print(r.stdout[-2000:], r.stderr if len(r.stderr) <= 4000 else r.stderr[:2000]+r.stderr[-2000:], flush=True)
    return r.stdout


def base_info(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        keys = {Path(m.name).name: t.extractfile(m).read() for m in t if m.isreg() and m.name.startswith("./etc/apk/keys/")}
        db = legacy.parse_index(t.extractfile("./lib/apk/db/installed").read().decode())
        world = t.extractfile("./etc/apk/world").read().decode().split()
        epoch = t.getmember("./lib/apk/db/installed").mtime
    return keys, db, world, epoch


def index(data, keys):
    sig, body = legacy.gzip_streams(data)
    (sm, sd), = legacy.tar_members(sig)
    legacy.rsa_verify(keys, sm.name, sd, body)
    records = dict((m.name, d) for m, d in legacy.tar_members(body))
    return {(x["P"], x["V"]): x for x in legacy.parse_index(records["APKINDEX"].decode())}


def verify_apk(data, keys, record, arch):
    sig, control, payload = legacy.gzip_streams(data)
    (sm, sd), = legacy.tar_members(sig)
    legacy.rsa_verify(keys, sm.name, sd, control)
    require(legacy.q1(hashlib.sha1(control).digest()) == record["C"], "APK control checksum mismatch")
    files = dict((m.name, d) for m, d in legacy.tar_members(control))
    info = {}
    for line in files[".PKGINFO"].decode().splitlines():
        if " = " in line:
            k, v = line.split(" = ", 1)
            info.setdefault(k, []).append(v)
    for k, expected in (("pkgname", record["P"]), ("pkgver", record["V"]), ("datahash", digest(payload))):
        require(info.get(k) == [expected], f"{record['P']}: signed {k} mismatch")
    require(info["arch"][0] in (arch, "noarch"), f"{record['P']}: wrong arch")
    for short, long in (("D", "depend"), ("p", "provides"), ("i", "install_if")):
        require(sorted(record.get(short, "").split()) == sorted(" ".join(info.get(long, [])).split()), f"{record['P']}: signed dependency metadata differs")
    scripts = {n: digest(d) for n, d in files.items() if n.startswith(".") and n != ".PKGINFO"}
    return payload, scripts, info.get("triggers", [])


def host_binary(data, keys, record, member, want, dest):
    payload, _, _ = verify_apk(data, keys, record, "x86_64")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as t:
        m = t.getmember(member)
        require(m.isreg(), "host tool is not regular file")
        dest.write_bytes(t.extractfile(m).read())
    require(digest(dest.read_bytes()) == want, "host tool SHA mismatch")
    dest.chmod(0o700)


def package_rows(root, expected):
    records = legacy.parse_index((root / "lib/apk/db/installed").read_text())
    repos = {p["name"]: p["repo"] for p in expected}
    actual = sorted(({"name": p["P"], "version": p["V"], "origin": p.get("o", ""), "license": p.get("L", ""), "url": p.get("U", ""), "commit": p.get("c", ""), "repo": repos.get(p["P"], "")} for p in records), key=lambda p: p["name"])
    require(actual == sorted(expected, key=lambda p: p["name"]), "installed manifest differs from reviewed exact closure")
    return actual


def guest_setup(root, qemu, wheels, epoch):
    # QEMU is copied only into the disposable guest. No binfmt or host root.
    scratch = root / "tmp/mjarvis-build"
    scratch.mkdir()
    shutil.copyfile(qemu, scratch / "qemu")
    (scratch / "qemu").chmod(0o700)
    def guest(argv, **kwargs):
        return run(["chroot", root, "/tmp/mjarvis-build/qemu", *argv], **kwargs)
    # Reviewed BusyBox post-upgrade/trigger equivalents. Reject stale applets
    # rather than silently ship them. The original minirootfs owns base users.
    applets = set(guest(["/bin/busybox", "--list-full"]).splitlines())
    for directory in ("bin", "sbin", "usr/bin", "usr/sbin"):
        for p in (root / directory).iterdir():
            if p.is_symlink() and os.readlink(p) == "/bin/busybox" and p.relative_to(root).as_posix() not in applets:
                p.unlink()
    for name in ("bin/ping", "bin/ping6"):
        p = root / name
        if p.is_symlink() and os.readlink(p) == "/bin/bbsuid":
            p.unlink()
    guest(["/bin/busybox", "--install", "-s"])
    if not any(x.startswith("klogd:") for x in (root / "etc/group").read_text().splitlines()):
        guest(["/bin/busybox", "addgroup", "-S", "klogd"])
    if not any(x.startswith("klogd:") for x in (root / "etc/passwd").read_text().splitlines()):
        guest(["/bin/busybox", "adduser", "-S", "-D", "-H", "-h", "/dev/null", "-s", "/sbin/nologin", "-G", "klogd", "-g", "klogd", "klogd"])
    # BusyBox adduser records the wall-clock day in /etc/shadow.
    # This is a locked service account; normalize only that generated date.
    shadow = root / "etc/shadow"
    rows = shadow.read_text().splitlines()
    for i, row in enumerate(rows):
        fields = row.split(":")
        if fields[0] == "klogd":
            require(fields[1] == "!", "unexpected service account password field")
            fields[2] = str(epoch // 86400)
            rows[i] = ":".join(fields)
    shadow.write_text("\n".join(rows) + "\n")
    # The CA updater's single child hook cannot exec under user QEMU.
    # Verify exact expected limitation and invoke its reviewed c_rehash hook directly.
    bundle = root / "etc/ssl/certs/ca-certificates.crt"
    old_bundle = digest(bundle.read_bytes())
    guest(["/usr/sbin/update-ca-certificates"], allowed_stderr="run-parts: Exec format error", expected_exit=1)
    guest(["/usr/bin/c_rehash", "/etc/ssl/certs"])
    require(digest(bundle.read_bytes()) == old_bundle, "CA bundle changed unexpectedly")
    # Generate scale files, but don't ship time-dependent fontconfig cache.
    # Tested on demand by fc-match and regenerated by real apk triggers on device.
    font = "/usr/share/fonts/wqy-zenhei"
    guest(["/usr/bin/mkfontscale", "-b", "-s", "-l", font])
    guest(["/usr/bin/mkfontscale", font])
    marker = root / "usr/lib/python3.14/EXTERNALLY-MANAGED"
    marker_sha = digest(marker.read_bytes())
    # Host user-mode QEMU cannot spawn the ARM loader. Verify actual musl version
    # by direct emulation before supplying that one packaging tag probe.
    probe = subprocess.run(NS + ["chroot", str(root), "/tmp/mjarvis-build/qemu", "/lib/ld-musl-aarch64.so.1"], env=ENV, capture_output=True, text=True)
    require("Version 1.2.6" in probe.stdout + probe.stderr, "unreviewed musl version")
    adapter = scratch / "pip-probe.py"
    adapter.write_text("from pip._vendor.packaging import _musllinux\n_musllinux._get_musl_version=lambda executable:_musllinux._MuslVersion(1,2)\nfrom pip._internal.cli.main import main\nimport sys\nraise SystemExit(main(sys.argv[1:]))\n")
    paths = []
    for w, data in wheels:
        target = scratch / w["filename"]
        target.write_bytes(data)
        paths.append("/tmp/mjarvis-build/" + target.name)
    guest(["/usr/bin/python3", "-B", "/tmp/mjarvis-build/pip-probe.py", "install", "--no-index", "--no-cache-dir", "--no-deps", "--no-compile", "--break-system-packages", *paths], show=True)
    guest(["/usr/bin/python3", "-B", "/tmp/mjarvis-build/pip-probe.py", "check"], show=True)
    require(digest(marker.read_bytes()) == marker_sha, "system pip marker missing or altered")
    code = "import importlib.metadata as m,json;print(json.dumps({d.metadata['Name'].lower().replace('_','-'): d.version for d in m.distributions()}))"
    actual = json.loads(guest(["/usr/bin/python3", "-B", "-c", code]))
    for w, _ in wheels:
        require(actual.get(w["pkg"].lower().replace("_", "-")) == w["version"], f"wheel metadata missing: {w['pkg']}")
    guest(["/usr/bin/python3", "-B", "-c", "import lxml.etree,cffi,cryptography,docx,openpyxl;d=docx.Document();d.add_paragraph('한글 보고서');d.save('/tmp/mjarvis-build/report.docx');assert docx.Document('/tmp/mjarvis-build/report.docx').paragraphs[0].text=='한글 보고서'"])
    guest(["/usr/bin/node", "--version"], show=True)
    # Verify font selection without retaining cache generated by this host.
    guest(["/usr/bin/fc-match", ":lang=ko"], show=True)
    cache = root / "var/cache/fontconfig"
    if cache.exists():
        for p in cache.iterdir():
            if p.name != "CACHEDIR.TAG":
                require(p.is_file() or p.is_symlink(), f"unexpected font cache entry {p.name}")
                p.unlink()
    shutil.rmtree(scratch)


def archive(root, out, epoch):
    # Stable names, one entry for each path, no host UID/GID/time/PAX attrs.
    # Hardlinks become independent ordinary files just as the Android extractor expects.
    total, count = 0, 0
    with lzma.open(out, "wb", preset=3, check=lzma.CHECK_CRC64) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as t:
            for folder, dirs, files in os.walk(root, followlinks=False):
                dirs.sort()
                for n in sorted(dirs + files):
                    p = Path(folder) / n
                    s = p.lstat()
                    ti = tarfile.TarInfo(p.relative_to(root).as_posix())
                    ti.mode, ti.mtime = stat.S_IMODE(s.st_mode), epoch
                    if stat.S_ISLNK(s.st_mode):
                        ti.type, ti.linkname = tarfile.SYMTYPE, os.readlink(p)
                    elif stat.S_ISDIR(s.st_mode):
                        ti.type = tarfile.DIRTYPE
                    elif stat.S_ISREG(s.st_mode):
                        ti.size = s.st_size
                        total += s.st_size
                        with p.open("rb") as f:
                            t.addfile(ti, f)
                        count += 1
                        continue
                    else:
                        raise RuntimeError(f"unexpected special entry {ti.name}")
                    t.addfile(ti)
                    count += 1
    return total, count


def build(inputs, out, scratch_parent):
    lock = json.loads(LOCK.read_text())
    require(lock["spec"] == "mjarvis.runtime-325/v1", "unknown lock")
    inputs = inputs.resolve()
    paths = {n: pinned(inputs / n, x["sha256"]) for n, x in lock["files"].items()}
    abase = "cache-aarch64-325/alpine-minirootfs-3.25.1-aarch64.tar.gz"
    keys, base_records, world, epoch = base_info(paths[abase])
    xkeys, _, _, _ = base_info(paths["alpine-minirootfs-3.25.1-x86_64.tar.gz"])
    indices = {repo: index(paths[f"cache-aarch64-325/APKINDEX-{repo}.tar.gz"], keys) for repo in ("main", "community")}
    host_main = index(paths["x86-325-index.tar.gz"], xkeys)
    host_community = index(paths["x86-325-community-index.tar.gz"], xkeys)
    pip_lock = json.loads(PIP_LOCK.read_text())
    require(pip_lock["spec"] == "mika.pip-requires/v1" and pip_lock["python"] == "cp314" and pip_lock["arch"] == "aarch64", "wheel lock mismatch")
    wheels = []
    for w in pip_lock["wheels"]:
        legacy.check_wheel_platform(w["filename"])
        abi = legacy.wheel_requires(w["filename"])
        require(abi is None or (abi[0] == 14 if abi[1] else abi[0] <= 14), "wheel Python ABI differs")
        wheels.append((w, pinned(inputs / "wheel-cache-325" / ("pip-" + w["filename"]), w["sha256"])))
    with tempfile.TemporaryDirectory(prefix="mjarvis325-", dir=scratch_parent) as tmp:
        work = Path(tmp)
        root = work / "rootfs"
        root.mkdir()
        apk, qemu = work / "apk.static", work / "qemu"
        host_binary(paths["cache-x86/apk-tools-static-3.0.15-r0.apk"], xkeys, host_main["apk-tools-static", "3.0.15-r0"], "sbin/apk.static", "12541b973ea1912437abea5c992bba52b386902da68c5e9a33e9bff5fe38d865", apk)
        host_binary(paths["cache-x86/qemu-aarch64-11.1.4-r0.apk"], xkeys, host_community["qemu-aarch64", "11.1.4-r0"], "usr/bin/qemu-aarch64", "052051dd51776bfe6a84e5b53e8eedee81a6a7dddf3af49724b534810ea8c0cf", qemu)
        run(["tar", "--no-same-owner", "-xzf", inputs / abase, "-C", root])
        for repo in indices:
            target = work / repo / "aarch64"
            target.mkdir(parents=True)
            (target / "APKINDEX.tar.gz").write_bytes(paths[f"cache-aarch64-325/APKINDEX-{repo}.tar.gz"])
        base_versions = {p["P"]: p["V"] for p in base_records}
        for p in lock["packages"]:
            name = f"{p['name']}-{p['version']}.apk"
            data = pinned(inputs / "verified-325" / name, p["sha256"])
            rec = indices[p["repo"]][p["name"], p["version"]]
            require(rec["C"] == p["checksum"], f"{name}: signed index changed")
            _, scripts, triggers = verify_apk(data, keys, rec, "aarch64")
            require(scripts == p["scripts"] and triggers == p["triggers"], f"{name}: review lifecycle scripts again")
            require((p["name"] in base_versions) == p["base_replacement"], f"{name}: base replacement mismatch")
            (work / p["repo"] / "aarch64" / name).write_bytes(data)
        repo_file = work / "repositories"
        repo_file.write_text(f"{work / 'main'}\n{work / 'community'}\n")
        pins = [f"{p['name']}={p['version']}" for p in lock["installed"]]
        prefix = [apk, "--root", root, "--arch", "aarch64", "--repositories-file", repo_file, "--no-network", "--no-cache", "--no-scripts"]
        run(prefix + ["add", *pins], show=True)
        actual = package_rows(root, lock["installed"])
        guest_setup(root, qemu, wheels, epoch)
        # Restore ordinary top-level world intent; all exact versions were installed.
        (root / "etc/apk/world").write_text("\n".join(sorted(set(world + legacy.WANT))) + "\n")
        (root / "etc/apk/repositories").write_text("https://dl-cdn.alpinelinux.org/alpine/v3.25/main\nhttps://dl-cdn.alpinelinux.org/alpine/v3.25/community\n")
        (root / "etc/hosts").write_text("127.0.0.1 localhost\n::1 localhost\n")
        (root / "etc/pip").mkdir(exist_ok=True)
        (root / "etc/pip/pip.conf").write_text("[global]\nindex-url = https://pypi.org/simple\n")
        for path in (".npmrc", "root/.npmrc"):
            (root / path).write_text("registry=https://registry.npmjs.org/\n")
        (root / "usr/local/bin").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(legacy.CLIENT, root / "usr/local/bin/mika")
        (root / "usr/local/bin/mika").chmod(0o755)
        # No change to apk DB or lifecycle scripts. gzip container header is normalized;
        # actual compressed tar content and script metadata are otherwise retained.
        scripts = root / "lib/apk/db/scripts.tar.gz"
        scripts.write_bytes(gzip.compress(gzip.decompress(scripts.read_bytes()), mtime=0))
        finalize(root, out, epoch, lock, actual, prefix)


def finalize(root, out, epoch, lock, actual, prefix):
    # apk-tools 3 writes a transaction log containing the wall-clock date;
    # this is not a packaged file and must not ship to the phone.
    (root / "var/log/apk.log").unlink(missing_ok=True)
    require(package_rows(root, lock["installed"]) == actual, "post-setup package manifest differs")
    audit = run(prefix[:-1] + ["audit", "--system"], show=True)
    require(not audit.strip(), f"package file audit drift: {audit}")
    out.mkdir(parents=True, exist_ok=True)
    asset = out / FILES[0]
    size, entries = archive(root, asset, epoch)
    raw = asset.read_bytes()
    result = {"alpine": lock["alpine"], "sha256": digest(raw), "bytes": len(raw), "fileBytes": size, "entries": entries, "packages": actual}
    (out / FILES[1]).write_text(legacy.manifest(result))
    (out / FILES[2]).write_text(legacy.kotlin(result))
    print(json.dumps({k: v for k, v in result.items() if k != "packages"}), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inputs", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    require(os.uname().sysname == "Linux" and os.uname().machine == "x86_64", "requires Linux x86_64")
    require(os.geteuid() != 0, "requires unprivileged host user")
    # Build scratch on output volume, not tmpfs or user's device.
    out = a.out_dir.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.check:
        with tempfile.TemporaryDirectory(prefix="mjarvis-check-", dir=out.parent) as tmp:
            new = Path(tmp) / "artifacts"
            build(a.inputs, new, out.parent)
            for name in FILES:
                require((new / name).read_bytes() == (out / name).read_bytes(), f"non-reproducible output: {name}")
        print("All three candidate artifacts matched byte-for-byte.")
    else:
        require(not any((out / n).exists() for n in FILES), "refuse overwrite of candidate outputs")
        build(a.inputs, out, out.parent)


if __name__ == "__main__":
    main()
