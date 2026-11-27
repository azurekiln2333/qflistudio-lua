"""Create installer packages from inspected application bundles and read them back."""

import hashlib
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import time
from types import SimpleNamespace
import zipfile


INSTALLER_PLATFORMS = ("windows", "linux", "macos", "ios")
PRODUCT = "QFLIScript"
PACKAGE = "qfliscript"
APPLICATION_ID = "com.azurekiln.qfli.script"
PUBLISHER = "AzureKiln"
HOMEPAGE = "https://github.com/azurekiln2333/qflistudio-lua"
LICENSE_ID = "GPL-3.0-only"
# Both lines restate the Purpose section of README.md.
SUMMARY = "Offline Script development environment"
DESCRIPTION = "QFLIScript runs Lua, JavaScript, TypeScript and Shell code."


def app_version(pubspec):
    """Return the version that Flutter stamps into the application packages."""
    text = Path(pubspec).read_text(encoding="utf-8")
    match = re.search(r"(?m)^version:[ \t]*(\d+\.\d+\.\d+)(?:\+(\d+))?[ \t]*$", text)
    if not match:
        raise RuntimeError(f"{Path(pubspec).name} does not declare a usable application version")
    return {"name": match.group(1), "build": match.group(2) or "1"}


def stream_digest(stream):
    value = hashlib.sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        value.update(block)
    return value.hexdigest()


def digest(path):
    with Path(path).open("rb") as stream:
        return stream_digest(stream)


def walk(root, directory=None):
    """Yield (name, path, kind) below root in a stable order without following links."""
    root = Path(root)
    for path in sorted((directory or root).iterdir()):
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            yield name, path, "symlink"
        elif path.is_dir():
            yield name, path, "directory"
            yield from walk(root, path)
        elif path.is_file():
            yield name, path, "file"
        else:
            raise RuntimeError(f"Unsupported payload entry: {name}")


def tree_inventory(root):
    """Describe files and links for an exact comparison with an installer payload."""
    entries = {}
    for name, path, kind in walk(root):
        if kind == "symlink":
            entries[name] = {"type": "symlink", "target": os.readlink(path).replace("\\", "/")}
        elif kind == "file":
            entries[name] = {"type": "file", "sha256": digest(path),
                             "executable": bool(path.stat().st_mode & 0o111)}
    return entries


def prefixed(inventory, prefix):
    return {prefix + name: entry for name, entry in inventory.items()}


def require_same_tree(expected, actual, *, modes=True, label="Installer payload"):
    """Reject an installer whose payload differs from the inspected bundle."""
    differences = []
    for name in sorted(set(expected) | set(actual)):
        want, have = expected.get(name), actual.get(name)
        if want is None:
            differences.append(f"unexpected {name}")
        elif have is None:
            differences.append(f"missing {name}")
        elif want["type"] != have["type"]:
            differences.append(f"type differs: {name}")
        elif want["type"] == "symlink":
            if want["target"] != have["target"]:
                differences.append(f"link target differs: {name}")
        elif want["sha256"] != have["sha256"]:
            differences.append(f"content differs: {name}")
        elif modes and want["executable"] != have["executable"]:
            differences.append(f"executable bit differs: {name}")
    if differences:
        shown = "; ".join(differences[:20])
        raise RuntimeError(f"{label} differs from the inspected bundle ({len(differences)}): {shown}")


def create_ipa(bundle, destination):
    """Store Payload/<app> with Unix modes and links, the layout signing tools expect."""
    bundle = Path(bundle)
    stamp = time.localtime()[:6]

    def entry(name, mode, compression=zipfile.ZIP_STORED):
        info = zipfile.ZipInfo(name, date_time=stamp)
        info.create_system = 3
        info.external_attr = mode << 16
        info.compress_type = compression
        return info

    root = f"Payload/{bundle.name}/"
    with zipfile.ZipFile(destination, "w") as archive:
        archive.writestr(entry("Payload/", stat.S_IFDIR | 0o755), b"")
        archive.writestr(entry(root, stat.S_IFDIR | 0o755), b"")
        for name, path, kind in walk(bundle):
            if kind == "directory":
                archive.writestr(entry(root + name + "/", stat.S_IFDIR | 0o755), b"")
            elif kind == "symlink":
                target = os.readlink(path).replace("\\", "/")
                archive.writestr(entry(root + name, stat.S_IFLNK | 0o755), target.encode("utf-8"))
            else:
                mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
                info = entry(root + name, stat.S_IFREG | mode, zipfile.ZIP_DEFLATED)
                info.file_size = path.stat().st_size
                with path.open("rb") as source, archive.open(info, "w") as target:
                    shutil.copyfileobj(source, target, 1 << 20)


def ipa_inventory(path):
    entries = {}
    with zipfile.ZipFile(path) as archive:
        damaged = archive.testzip()
        if damaged:
            raise RuntimeError(f"IPA entry failed its integrity check: {damaged}")
        for info in archive.infolist():
            mode = info.external_attr >> 16
            if info.create_system != 3:
                raise RuntimeError(f"IPA entry lacks Unix attributes: {info.filename}")
            if info.is_dir():
                continue
            if stat.S_ISLNK(mode):
                entries[info.filename] = {"type": "symlink", "target": archive.read(info).decode("utf-8")}
            else:
                with archive.open(info) as stream:
                    entries[info.filename] = {"type": "file", "sha256": stream_digest(stream),
                                              "executable": bool(mode & 0o111)}
    return entries


def build_ios(job):
    with (job.bundle / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    destination = job.staging / f"{PACKAGE}-ios-{job.arch}-unsigned.ipa"
    create_ipa(job.bundle, destination)
    expected = prefixed(tree_inventory(job.bundle), f"Payload/{job.bundle.name}/")
    require_same_tree(expected, ipa_inventory(destination), label="IPA payload")
    return [{"file": destination.name, "format": "ipa",
             "verification": "archive_read_back_and_payload_matched",
             "signing": "unsigned_requires_signing_before_device_installation",
             "installation": "not_run", "entries": len(expected),
             "bundle_identifier": info.get("CFBundleIdentifier"),
             "bundle_version": info.get("CFBundleShortVersionString"),
             "minimum_os": info.get("MinimumOSVersion")}]


def create_dmg(job, root, destination, *, attempts=4, pause=time.sleep):
    """Retry image creation: hosted macOS runners intermittently report "Resource busy"."""
    for attempt in range(1, attempts + 1):
        destination.unlink(missing_ok=True)
        try:
            job.run(["hdiutil", "create", "-volname", PRODUCT, "-srcfolder", root, "-fs", "HFS+",
                     "-format", "UDZO", "-ov", destination],
                    job.reports / f"dmg-create-{attempt}.log", timeout=900)
            return attempt
        except RuntimeError:
            if attempt == attempts:
                raise
            pause(5 * attempt)


def detach_dmg(job, mount, *, pause=time.sleep):
    for attempt, force in enumerate(([], [], ["-force"]), 1):
        try:
            job.run(["hdiutil", "detach", mount, *force],
                    job.reports / f"dmg-detach-{attempt}.log", timeout=300)
            return
        except RuntimeError:
            if force:
                raise
            pause(3)


def build_macos(job):
    root = job.work / "dmg-root"
    root.mkdir()
    # ditto keeps the links, modes and extended attributes that the signature covers.
    job.run(["ditto", job.bundle, root / job.bundle.name], job.reports / "dmg-ditto.log")
    os.symlink("/Applications", root / "Applications")
    destination = job.staging / f"{PACKAGE}-macos-{job.arch}.dmg"
    attempts = create_dmg(job, root, destination)
    job.run(["hdiutil", "verify", destination], job.reports / "dmg-verify.log", timeout=900)
    mount = job.work / "dmg-mount"
    mount.mkdir()
    job.run(["hdiutil", "attach", destination, "-readonly", "-nobrowse", "-noautoopen",
             "-mountpoint", mount], job.reports / "dmg-attach.log", timeout=300)
    try:
        mounted = mount / job.bundle.name
        expected = tree_inventory(job.bundle)
        require_same_tree(expected, tree_inventory(mounted), label="DMG payload")
        link = mount / "Applications"
        if not link.is_symlink() or os.readlink(link) != "/Applications":
            raise RuntimeError("DMG lacks the Applications link")
        job.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", mounted],
                job.reports / "dmg-codesign-verify.log")
    finally:
        detach_dmg(job, mount)
    return [{"file": destination.name, "format": "dmg",
             "verification": "image_verified_mounted_payload_matched_and_signature_checked",
             "signing": "app_ad_hoc_dmg_unsigned_not_notarized",
             "installation": "not_run", "entries": len(expected),
             "create_attempts": attempts}]


ICON_SIZES = (16, 32, 64, 128, 256, 512)


def png_size(path):
    data = Path(path).read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise RuntimeError(f"{Path(path).name} is not a PNG image")
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def symbol_floor(directory, prefix):
    """Return the highest <prefix>_x.y symbol version that the ELF files reference."""
    pattern = re.compile(rb"(?<![A-Za-z0-9_])" + prefix.encode("ascii")
                         + rb"_(\d+)\.(\d+)(?:\.(\d+))?(?![\d.])")
    highest = None
    for _, path, kind in walk(directory):
        if kind != "file":
            continue
        data = path.read_bytes()
        if data[:4] != b"\x7fELF":
            continue
        for match in pattern.finditer(data):
            value = tuple(int(part or 0) for part in match.groups())
            highest = value if highest is None else max(highest, value)
    if highest is None:
        return None
    return ".".join(str(part) for part in (highest if highest[2] else highest[:2]))


def desktop_entry():
    return "\n".join(["[Desktop Entry]", "Type=Application", f"Name={PRODUCT}", f"Comment={SUMMARY}",
                      f"Exec=/usr/bin/{PACKAGE}", f"Icon={APPLICATION_ID}", "Terminal=false",
                      "Categories=Development;IDE;", f"StartupWMClass={APPLICATION_ID}", ""])


def write_unix_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def linux_payload(job):
    """Lay files out as installed: the bundle in /opt, desktop integration in /usr."""
    payload = job.work / "linux-root"
    shutil.copytree(job.bundle, payload / "opt" / PACKAGE, symlinks=True)
    launcher = payload / "usr/bin" / PACKAGE
    write_unix_text(launcher, f'#!/bin/sh\nexec /opt/{PACKAGE}/qfli_lua "$@"\n')
    launcher.chmod(0o755)
    write_unix_text(payload / "usr/share/applications" / f"{APPLICATION_ID}.desktop", desktop_entry())
    for size in ICON_SIZES:
        source = job.root / f"macos/Runner/Assets.xcassets/AppIcon.appiconset/app_icon_{size}.png"
        if png_size(source) != (size, size):
            raise RuntimeError(f"{source.name} is not a {size}x{size} image")
        icon = payload / f"usr/share/icons/hicolor/{size}x{size}/apps/{APPLICATION_ID}.png"
        icon.parent.mkdir(parents=True)
        shutil.copyfile(source, icon)
    write_unix_text(payload / "usr/share/doc" / PACKAGE / "copyright",
                    f"{PRODUCT}\nSource: {HOMEPAGE}\nLicense: {LICENSE_ID}\n\n"
                    + (job.root / "LICENSE").read_text(encoding="utf-8"))
    for _, path, kind in walk(payload):
        if kind == "directory":
            path.chmod(0o755)
        elif kind == "file":
            path.chmod(0o755 if path.stat().st_mode & 0o111 else 0o644)
    return payload


def linux_expected(job, payload):
    """Bind the package payload to the inspected bundle before any packaging tool runs."""
    expected = tree_inventory(payload)
    prefix = f"opt/{PACKAGE}/"
    inside = {name: entry for name, entry in expected.items() if name.startswith(prefix)}
    require_same_tree(prefixed(tree_inventory(job.bundle), prefix), inside, label="Linux package payload")
    return expected


# The link target is empty for a regular file. Keep it away from the end of the line.
RPM_FILES = ("[%{FILENAMES}\\t%{FILEDIGESTS}\\t%{FILELINKTOS}\\t%{FILEMODES:octal}"
             "\\t%{FILEUSERNAME}\\t%{FILEGROUPNAME}\\n]")


def rpm_requires(floor):
    return ["libgtk-3.so.0()(64bit)", "libstdc++.so.6()(64bit)", f"libc.so.6(GLIBC_{floor})(64bit)"]


def rpm_spec(version, floor, files):
    # The payload is already final. Keep rpmbuild from stripping or rewriting any file.
    return "\n".join([
        "%define _build_id_links none", "%define __spec_install_post %{nil}",
        "%define __os_install_post %{nil}", "%define debug_package %{nil}",
        "%define _binary_payload w6.xzdio",
        "%define _binary_filedigest_algorithm 8",
        f"Name: {PACKAGE}", f"Version: {version['name']}", f"Release: {version['build']}",
        f"Summary: {SUMMARY}", f"License: {LICENSE_ID}", f"URL: {HOMEPAGE}", f"Vendor: {PUBLISHER}",
        "AutoReqProv: no", *(f"Requires: {name}" for name in rpm_requires(floor)), "",
        "%description", DESCRIPTION, "",
        "%install", 'mkdir -p "%{buildroot}"', 'cp -a "%{qfli_payload}/." "%{buildroot}/"', "",
        "%files", "%defattr(-,root,root,-)", *files, ""])


def rpm_inventory(output):
    entries, owners = {}, set()
    for line in output.split("\n"):
        fields = line.split("\t")
        if len(fields) != 6 or not fields[0].startswith("/"):
            continue
        name, value, target, mode, user, group = fields
        mode = int(mode, 8)
        owners.add(f"{user}/{group.strip()}")
        if stat.S_ISLNK(mode):
            entries[name[1:]] = {"type": "symlink", "target": target}
        elif stat.S_ISREG(mode):
            entries[name[1:]] = {"type": "file", "sha256": value, "executable": bool(mode & 0o111)}
    return entries, owners


def build_rpm(job, payload, expected, floor):
    top = job.work / "rpmbuild"
    for name in ("BUILD", "RPMS", "SOURCES", "SPECS", "SRPMS"):
        (top / name).mkdir(parents=True)
    doc = f"usr/share/doc/{PACKAGE}"
    files = [f"/opt/{PACKAGE}", "/" + doc]
    files += ["/" + name for name in sorted(expected)
              if name.startswith("usr/") and not name.startswith(doc + "/")]
    spec = job.reports / "linux-installer.spec"
    write_unix_text(spec, rpm_spec(job.version, floor, files))
    out = job.work / "rpm-out"
    out.mkdir()
    job.run(["rpmbuild", "-bb", "--target", "x86_64", "--define", f"_topdir {top}",
             "--define", f"_rpmdir {out}", "--define", "_rpmfilename package.rpm",
             "--define", f"qfli_payload {payload}", "--buildroot", job.work / "rpm-buildroot", spec],
            job.reports / "rpm-build.log", timeout=1800)
    destination = job.staging / f"{PACKAGE}-linux-{job.arch}.rpm"
    shutil.move(str(out / "package.rpm"), destination)
    header = job.run(["rpm", "-qp", "--queryformat", "%{NAME}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\n",
                      destination], job.reports / "rpm-header.log")
    if f"{PACKAGE}\t{job.version['name']}\t{job.version['build']}\tx86_64" not in header.split("\n"):
        raise RuntimeError("RPM header differs from the application identity")
    listed = job.run(["rpm", "-qp", "--requires", destination], job.reports / "rpm-requires.log")
    listed = {line.strip() for line in listed.split("\n")}
    missing = [name for name in rpm_requires(floor) if name not in listed]
    if missing:
        raise RuntimeError("RPM lacks runtime requirements: " + ", ".join(missing))
    entries, owners = rpm_inventory(job.run(["rpm", "-qp", "--queryformat", RPM_FILES, destination],
                                            job.reports / "rpm-files.log"))
    if owners != {"root/root"}:
        raise RuntimeError("RPM files are not owned by root")
    require_same_tree(expected, entries, label="RPM payload")
    extracted = job.work / "rpm-extract"
    extracted.mkdir()
    # Header digests alone do not establish the compressed payload's bytes.
    job.run(["bash", "-e", "-o", "pipefail", "-c",
             'rpm2cpio "$1" | cpio --extract --make-directories --no-absolute-filenames --quiet',
             "qfli-rpm-extract", destination.resolve()], job.reports / "rpm-extract.log", cwd=extracted)
    require_same_tree(expected, tree_inventory(extracted), label="RPM extracted payload")
    return {"file": destination.name, "format": "rpm",
            "verification": "package_queried_extracted_and_payload_matched",
            "signing": "unsigned_package", "installation": "not_run",
            "requires": rpm_requires(floor)}


def deb_depends(floor):
    # Ubuntu 24.04 renamed the GTK3 package for the 64-bit time_t transition.
    return f"libgtk-3-0t64 | libgtk-3-0, libstdc++6, libc6 (>= {floor})"


def deb_control(version, floor, installed_kib):
    return "\n".join([
        f"Package: {PACKAGE}", f"Version: {version['name']}-{version['build']}", "Architecture: amd64",
        f"Maintainer: {PUBLISHER}", f"Installed-Size: {installed_kib}", "Section: devel",
        "Priority: optional", f"Homepage: {HOMEPAGE}", f"Depends: {deb_depends(floor)}",
        f"Description: {SUMMARY}", f" {DESCRIPTION}", ""])


def deb_install_test(job, destination, expected):
    """Install through apt on the hosted runner so the declared dependencies must resolve."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return "not_run_outside_github_actions"
    apt = ["sudo", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get"]
    job.run([*apt, "install", "-y", "--no-install-recommends", destination.resolve()],
            job.reports / "deb-install.log", timeout=1200)
    try:
        status = job.run(["dpkg-query", "-W", "-f=${Status}", PACKAGE], job.reports / "deb-status.log")
        if "install ok installed" not in status:
            raise RuntimeError("dpkg did not record the package as installed")
        prefix = f"opt/{PACKAGE}/"
        wanted = {name: entry for name, entry in expected.items() if name.startswith(prefix)}
        installed = prefixed(tree_inventory(Path("/opt") / PACKAGE), prefix)
        require_same_tree(wanted, installed, label="Installed DEB payload")
        if not os.access(f"/usr/bin/{PACKAGE}", os.X_OK):
            raise RuntimeError("The installed launcher is not executable")
    finally:
        job.run([*apt, "remove", "-y", PACKAGE], job.reports / "deb-remove.log", timeout=1200)
    if (Path("/opt") / PACKAGE).exists():
        raise RuntimeError(f"Removing the DEB left /opt/{PACKAGE} behind")
    return "installed_payload_matched_and_removed"


def build_deb(job, payload, expected, floor):
    size = sum(path.lstat().st_size for _, path, kind in walk(payload) if kind != "directory")
    control = payload / "DEBIAN"
    control.mkdir()
    control.chmod(0o755)
    write_unix_text(control / "control", deb_control(job.version, floor, -(-size // 1024)))
    (control / "control").chmod(0o644)
    shutil.copyfile(control / "control", job.reports / "linux-installer.control")
    destination = job.staging / f"{PACKAGE}-linux-{job.arch}.deb"
    job.run(["dpkg-deb", "--build", "--root-owner-group", "-Zxz", payload, destination],
            job.reports / "deb-build.log", timeout=1800)
    fields = job.run(["dpkg-deb", "--field", destination, "Package", "Version", "Architecture"],
                     job.reports / "deb-fields.log").split("\n")
    for line in (f"Package: {PACKAGE}", f"Version: {job.version['name']}-{job.version['build']}",
                 "Architecture: amd64"):
        if line not in fields:
            raise RuntimeError(f"DEB control data lacks {line!r}")
    listing = job.run(["dpkg-deb", "--contents", destination], job.reports / "deb-contents.log")
    if {line.split()[1] for line in listing.split("\n") if line.strip()} != {"root/root"}:
        raise RuntimeError("DEB files are not owned by root")
    extracted = job.work / "deb-extract"
    job.run(["dpkg-deb", "--extract", destination, extracted], job.reports / "deb-extract.log")
    require_same_tree(expected, tree_inventory(extracted), label="DEB payload")
    return {"file": destination.name, "format": "deb",
            "verification": "package_extracted_and_payload_matched",
            "signing": "unsigned_package", "depends": deb_depends(floor),
            "installation": deb_install_test(job, destination, expected)}


def build_linux(job):
    if job.arch != "x86_64":
        raise RuntimeError(f"Linux installer packages support x86_64 only, not {job.arch}")
    payload = linux_payload(job)
    expected = linux_expected(job, payload)
    floor = symbol_floor(job.bundle, "GLIBC")
    if floor is None:
        raise RuntimeError("The Linux bundle references no versioned glibc symbol")
    details = {"glibc_floor": floor, "glibcxx_floor": symbol_floor(job.bundle, "GLIBCXX"),
               "entries": len(expected)}
    # Build the RPM first: its payload root must not contain the DEB control directory.
    return [{**build_rpm(job, payload, expected, floor), **details},
            {**build_deb(job, payload, expected, floor), **details}]


VC_RUNTIME = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")
# Stable across versions, so that a newer setup upgrades the same installation.
INNO_APP_ID = "8C1D6B4E-2F7A-4E53-9B0C-5A6D3E9F7B21"


def program_files(environ):
    """List the Program Files directories. A POSIX shell can hide the "(x86)" variable name."""
    roots = [environ.get("ProgramFiles(x86)"), environ.get("ProgramFiles")]
    if environ.get("SystemDrive"):
        roots += [environ["SystemDrive"] + "\\Program Files (x86)",
                  environ["SystemDrive"] + "\\Program Files"]
    return [Path(root) for root in dict.fromkeys(roots) if root]


def find_iscc(environ=None, which=shutil.which):
    environ = os.environ if environ is None else environ
    for root in program_files(environ):
        candidate = root / "Inno Setup 6" / "ISCC.exe"
        if candidate.is_file():
            return candidate
    found = which("ISCC")
    if found:
        return Path(found)
    raise RuntimeError("Inno Setup 6 (ISCC.exe) is unavailable on this runner")


def find_vc_runtime(environ=None):
    """Select the newest Visual C++ x64 runtime that Visual Studio redistributes."""
    environ = os.environ if environ is None else environ
    found = [path for root in program_files(environ)
             for path in (root / "Microsoft Visual Studio").glob("*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT")
             if all((path / name).is_file() for name in VC_RUNTIME)]
    if found:
        return max(found, key=lambda path: tuple(int(part) for part in path.parents[1].name.split(".")
                                                 if part.isdigit()))
    # The installed redistributable holds the same files when Visual Studio lacks the component.
    if environ.get("SystemRoot"):
        system = Path(environ["SystemRoot"]) / "System32"
        if all((system / name).is_file() for name in VC_RUNTIME):
            return system
    raise RuntimeError("The Visual C++ x64 runtime redistributable is unavailable on this runner")


def inno_path(path):
    text = str(path)
    if any(mark in text for mark in '{"\r\n'):
        raise RuntimeError(f"Unsupported character in an installer path: {text}")
    return text


def inno_script(job, runtime, compiler_dir, output_name):
    build = job.version["build"] if int(job.version["build"]) <= 65535 else "0"
    setup = {
        "AppId": "{{" + INNO_APP_ID + "}", "AppName": PRODUCT, "AppVersion": job.version["name"],
        "AppPublisher": PUBLISHER, "AppPublisherURL": HOMEPAGE, "AppSupportURL": HOMEPAGE,
        "VersionInfoVersion": f"{job.version['name']}.{build}",
        "DefaultDirName": "{autopf}\\" + PRODUCT, "DisableProgramGroupPage": "yes",
        "PrivilegesRequired": "lowest", "PrivilegesRequiredOverridesAllowed": "dialog",
        "ArchitecturesAllowed": "x64compatible", "ArchitecturesInstallIn64BitMode": "x64compatible",
        "LicenseFile": inno_path(job.root / "LICENSE"),
        "SetupIconFile": inno_path(job.root / "windows/runner/resources/app_icon.ico"),
        "UninstallDisplayIcon": "{app}\\qfli_lua.exe", "UninstallDisplayName": PRODUCT,
        "OutputDir": inno_path(job.staging), "OutputBaseFilename": output_name,
        "Compression": "lzma2", "SolidCompression": "yes", "WizardStyle": "modern",
    }
    lines = ["[Setup]", *(f"{key}={value}" for key, value in setup.items()), "", "[Languages]",
             'Name: "english"; MessagesFile: "compiler:Default.isl"']
    if (Path(compiler_dir) / "Languages" / "ChineseSimplified.isl").is_file():
        lines.append('Name: "chinesesimplified"; MessagesFile: "compiler:Languages\\ChineseSimplified.isl"')
    lines += [
        "", "[Tasks]",
        'Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; '
        'GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked',
        "", "[Files]",
        f'Source: "{inno_path(job.bundle)}\\*"; DestDir: "{{app}}"; '
        "Flags: ignoreversion recursesubdirs createallsubdirs",
        *(f'Source: "{inno_path(path)}"; DestDir: "{{app}}"; Flags: ignoreversion' for path in runtime),
        "", "[Icons]",
        f'Name: "{{autoprograms}}\\{PRODUCT}"; Filename: "{{app}}\\qfli_lua.exe"',
        f'Name: "{{autodesktop}}\\{PRODUCT}"; Filename: "{{app}}\\qfli_lua.exe"; Tasks: desktopicon',
        "", "[Run]",
        f'Filename: "{{app}}\\qfli_lua.exe"; Description: "{{cm:LaunchProgram,{PRODUCT}}}"; '
        "Flags: nowait postinstall skipifsilent", ""]
    return "\r\n".join(lines)


UNINSTALLER = re.compile(r"unins\d{3}\.(?:exe|dat|msg)")
SILENT = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART")


def remaining_files(directory):
    return [os.path.join(base, name) for base, _, names in os.walk(directory) for name in names]


def wait_until_removed(directory, *, seconds=120, pause=time.sleep):
    """The uninstaller returns before its second phase has deleted the files."""
    for attempt in range(seconds + 1):
        left = remaining_files(directory)
        if not left:
            return
        if attempt < seconds:
            pause(1)
    raise RuntimeError("The uninstaller left files behind: " + ", ".join(left[:10]))


def windows_names(inventory):
    # Windows file names are case-insensitive. The setup program can change their case.
    return {name.lower(): entry for name, entry in inventory.items()}


def build_windows(job):
    if job.arch != "x86_64":
        raise RuntimeError(f"The Windows installer supports x86_64 only, not {job.arch}")
    compiler = find_iscc()
    source = find_vc_runtime()
    # The Flutter runner links the dynamic C++ runtime, and the bundle does not carry it.
    runtime = [source / name for name in VC_RUNTIME if not (job.bundle / name).exists()]
    base = f"{PACKAGE}-windows-{job.arch}-setup"
    script = job.reports / "windows-installer.iss"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(inno_script(job, runtime, compiler.parent, base), encoding="utf-8-sig", newline="")
    output = job.run([compiler, script], job.reports / "windows-installer-compile.log", timeout=1800)
    destination = job.staging / (base + ".exe")
    if not destination.is_file():
        raise RuntimeError("Inno Setup did not produce the setup program")
    expected = tree_inventory(job.bundle)
    expected.update({path.name: {"type": "file", "sha256": digest(path), "executable": False}
                     for path in runtime})
    installed = job.work / "installed"
    job.run([destination, *SILENT, "/SP-", "/CURRENTUSER", f"/DIR={installed}",
             f"/LOG={job.reports / 'windows-installer-install.log'}"],
            job.reports / "windows-installer-run.log", timeout=900)
    actual = {name: entry for name, entry in tree_inventory(installed).items()
              if not UNINSTALLER.fullmatch(name)}
    require_same_tree(windows_names(expected), windows_names(actual), modes=False,
                      label="Installed Windows payload")
    uninstaller = installed / "unins000.exe"
    if not uninstaller.is_file():
        raise RuntimeError("The installation lacks its uninstaller")
    job.run([uninstaller, *SILENT, f"/LOG={job.reports / 'windows-installer-uninstall.log'}"],
            job.reports / "windows-uninstaller-run.log", timeout=900)
    wait_until_removed(installed)
    # The banner names only the major version. The engine line names the exact release.
    engine = re.search(r"Inno Setup \d+(?:\.\d+)+", output)
    return [{"file": destination.name, "format": "exe",
             "verification": "silent_install_payload_matched_and_uninstalled",
             "signing": "unsigned_installer",
             "installation": "installed_payload_matched_and_uninstalled",
             "entries": len(expected), "compiler": engine.group(0) if engine else "Inno Setup 6",
             "runtime_source": str(source),
             "bundled_runtime": [{"file": path.name, "sha256": digest(path)} for path in runtime]}]


BUILDERS = {"windows": build_windows, "linux": build_linux, "macos": build_macos, "ios": build_ios}


def create(*, platform, arch, bundle, staging, reports, work, version, run, root):
    """Build and verify every installer for one platform. Return one report for each file."""
    builder = BUILDERS.get(platform)
    if builder is None:
        return []
    job = SimpleNamespace(platform=platform, arch=arch, bundle=Path(bundle), staging=Path(staging),
                          reports=Path(reports), work=Path(work), version=version, run=run,
                          root=Path(root))
    results = builder(job)
    for result in results:
        path = job.staging / result["file"]
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f"The installer step did not produce {result['file']}")
    return results
