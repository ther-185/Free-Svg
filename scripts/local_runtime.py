"""Provision and reuse one Free-Svg Python environment per OS user."""
from contextlib import contextmanager
import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
from pathlib import Path


REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"
LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
RECEIPT = ".free-svg-ready.json"
OCR_TOOL = Path(__file__).resolve().with_name("ocr_tool.py")
MIN_PYTHON = (3, 12)
PIN_PATTERN = re.compile(r"([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*([^\s;#*=]+)")
PACKAGE_PROBE = """
import json, sysconfig
from importlib import metadata
sites = {sysconfig.get_path(k) for k in ("purelib", "platlib")}
print(json.dumps([(d.metadata["Name"], d.version) for d in metadata.distributions(path=sorted(sites))]))
"""


def canonical(name):
    """Normalize a distribution name for comparison (PEP 503)."""
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def storage_home():
    """Return the per-user data root.

    ``FREE_SVG_HOME`` may carry the quoting or ``~`` a shell user typed; it must
    resolve to an absolute path because every entry point uses it to find the
    shared environment.
    """
    configured = os.environ.get("FREE_SVG_HOME")
    if not configured:
        return Path.home() / ".codex"
    text = configured.strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        text = text[1:-1].strip()
    if not text:
        return Path.home() / ".codex"
    root = Path(text).expanduser()
    if not root.is_absolute():
        raise SystemExit("FREE_SVG_HOME must be an absolute filesystem path.")
    return root.resolve()


def runtime_directory():
    return storage_home() / "skill-runtimes" / "free-svg"


def shared_directory():
    return storage_home() / "venvs" / "free-svg"


def env_python(directory):
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def process_environment(directory):
    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["VIRTUAL_ENV"] = str(directory)
    env.setdefault("PIP_CACHE_DIR", str(runtime_directory() / "cache" / "pip"))
    scripts = str(env_python(directory).parent)
    if os.path.normcase(env.get("PATH", "").split(os.pathsep)[0]) != os.path.normcase(scripts):
        env["PATH"] = os.pathsep.join([scripts, env.get("PATH", "")])
    return env


@contextmanager
def installation_lock(path):
    # The OS releases this lock on process exit, including an interrupted pip install.
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            while True:
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    time.sleep(0.2)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def models_intact(directory, state):
    try:
        assets = state["ocr_assets"]
        return isinstance(assets, dict) and all(size > 0 and (directory / path).stat().st_size == size
                                                for path, size in assets.items())
    except (OSError, KeyError, TypeError, ValueError):
        return False


def is_ready(directory, digest):
    """Structural check: venv runs, metadata and OCR assets are present."""
    try:
        state = json.loads((directory / RECEIPT).read_text(encoding="utf-8"))
        return (state["requirements_sha256"] == digest
                and bool(state["metadata"])
                and all((directory / path).is_file() for path in state["metadata"])
                and models_intact(directory, state) and usable_interpreter(directory))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def published_tools(directory, digest):
    root = runtime_directory()
    try:
        record = json.loads((root / "tools.json").read_text(encoding="utf-8"))
        state = json.loads((directory / RECEIPT).read_text(encoding="utf-8"))
        expected = {Path(p).name: size for p, size in state["ocr_assets"].items() if p.endswith(".onnx")}
        tool_bytes = OCR_TOOL.read_bytes()
        tool_record = record["tools"]["ocr"]
        if (record["requirements_sha256"] == digest and record["models"] == expected and
                Path(record["python"]) == env_python(directory) and
                tool_record["entry"] == "tools/ocr.py" and
                tool_record["sha256"] == hashlib.sha256(tool_bytes).hexdigest() and
                (root / "tools" / "ocr.py").read_bytes() == tool_bytes and
                all((root / "models" / name).stat().st_size == size
                    for name, size in record["models"].items())):
            return record
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def publish_tools(directory, state):
    root = runtime_directory()
    model_dir = root / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    models = {}
    for path, size in state["ocr_assets"].items():
        source = directory / path
        if source.suffix != ".onnx":
            continue
        dest = model_dir / source.name
        models[dest.name] = size
        if dest.exists() and dest.samefile(source):
            continue
        temp = dest.with_suffix(".tmp")
        temp.unlink(missing_ok=True)
        try:
            os.link(source, temp)
        except OSError:
            shutil.copyfile(source, temp)
        os.replace(temp, dest)
    tool = root / "tools" / "ocr.py"
    tool.parent.mkdir(exist_ok=True)
    data = OCR_TOOL.read_bytes()
    if not tool.is_file() or tool.read_bytes() != data:
        temp = tool.with_suffix(".tmp")
        temp.write_bytes(data)
        os.replace(temp, tool)
    record = {"requirements_sha256": state["requirements_sha256"], "python": str(env_python(directory)),
              "ocr_engine": "rapidocr", "models": models,
              "tools": {"ocr": {"entry": "tools/ocr.py", "sha256": hashlib.sha256(data).hexdigest()}}}
    stage = root / "tools.json.tmp"
    stage.write_text(json.dumps(record, indent=2), encoding="utf-8")
    os.replace(stage, root / "tools.json")


def usable_interpreter(directory):
    python = env_python(directory)
    if not python.is_file() or not (directory / "pyvenv.cfg").is_file():
        return False
    check = (f"import os, sys; sys.exit(not (sys.version_info >= {MIN_PYTHON!r} and "
             "sys.prefix != sys.base_prefix and os.path.samefile(sys.prefix, sys.argv[1])))")
    try:
        return subprocess.run([str(python), "-I", "-B", "-c", check, str(directory)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def requirements_digest():
    return hashlib.sha256(REQUIREMENTS.read_text(encoding="utf-8-sig").encode("utf-8")).hexdigest()


def lock_digest():
    try:
        return hashlib.sha256(LOCK.read_bytes()).hexdigest()
    except OSError:
        return None


def requirement_parser():
    """Use a PEP 508 parser even before Free-Svg's dependencies are installed."""
    try:
        from packaging.requirements import Requirement
    except ImportError:
        try:
            from pip._vendor.packaging.requirements import Requirement
        except ImportError:
            # Stock CPython ships pip as an ensurepip wheel. A pip-less distro
            # venv may instead be managed by the base interpreter's system pip.
            wheel_dir = Path(sysconfig.get_path("stdlib")) / "ensurepip" / "_bundled"
            wheels = sorted(wheel_dir.glob("pip-*.whl"))
            if wheels:
                pip_source = str(wheels[-1])
            else:
                base = subprocess.run([sys._base_executable, "-I", "-B", "-c",
                    "from pathlib import Path; import pip; print(Path(pip.__file__).resolve().parents[1])"],
                    capture_output=True, text=True)
                if base.returncode:
                    raise SystemExit("Lock validation requires packaging, pip or ensurepip.") from None
                pip_source = base.stdout.strip()
            sys.path.insert(0, pip_source)
            try:
                from pip._vendor.packaging.requirements import Requirement
            finally:
                sys.path.pop(0)
    return Requirement


def declared_requirements():
    parse = requirement_parser()
    declared = {}
    for line in REQUIREMENTS.read_text(encoding="utf-8-sig").splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        try:
            req = parse(line)
        except ValueError:
            raise SystemExit(f"Unsupported direct requirement: {line!r}") from None
        name = canonical(req.name)
        if req.marker or req.url or name in declared:
            raise SystemExit(f"Expected one unconditional index requirement per distribution: {line!r}")
        declared[name] = req
    return declared


def validate_versions(declared, versions):
    for name, req in declared.items():
        if name not in versions:
            raise SystemExit(f"Missing distribution: {name}")
        try:
            valid = req.specifier.contains(versions[name], prereleases=True)
        except ValueError:
            valid = False
        if not valid:
            raise SystemExit(f"{name}=={versions[name]} does not satisfy {req} in requirements.txt")


def parse_lock(text):
    pins = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = PIN_PATTERN.fullmatch(line)
        if not match or canonical(match[1]) in pins:
            raise SystemExit(f"requirements.lock has an unsupported line: {line!r}")
        pins[canonical(match.group(1))] = match.group(2)
    return pins


def lock_pins():
    """Pinned versions from requirements.lock, or None when there is no lock."""
    if not LOCK.is_file():
        return None
    pins = parse_lock(LOCK.read_text(encoding="utf-8-sig"))
    declared = declared_requirements()
    if declared.keys() != pins.keys():
        raise SystemExit("requirements.lock is out of date. Check these direct dependencies: " +
                         ", ".join(sorted(declared.keys() ^ pins.keys())))
    validate_versions(declared, pins)
    return pins


def installed_packages(directory):
    """Resolved distributions in the shared venv, read without writing anything."""
    python = env_python(directory)
    if not python.is_file():
        return None
    try:
        probe = subprocess.run([str(python), "-I", "-B", "-c", PACKAGE_PROBE],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if probe.returncode != 0:
            return None
        packages = {}
        for name, version in json.loads(probe.stdout):
            if not name or not version:
                raise SystemExit(f"Invalid distribution metadata in {directory}. Repair this venv before continuing.")
            key = canonical(name)
            if key in packages:
                raise SystemExit(f"Ambiguous installed distribution {key}: duplicate metadata "
                                 f"({packages[key]}, {version}) in {directory}. Repair this venv before continuing.")
            packages[key] = version
        return packages
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return None


def packages_match(packages, pins):
    if not pins:
        return True
    if not packages:
        return False
    return all(packages.get(name) == version for name, version in pins.items())


def runtime_status():
    """Inspect the selected runtime without acquiring a lock, writing files or running pip."""
    directory = shared_directory()
    root = runtime_directory()
    digest = requirements_digest()
    lock_error = None
    try:
        pins = lock_pins()
    except SystemExit as error:
        # Report a stale lock instead of crashing the read-only inspection.
        pins = None
        lock_error = str(error)
    env_ok = is_ready(directory, digest)
    packages = None
    package_error = None
    if env_ok or usable_interpreter(directory):
        try:
            packages = installed_packages(directory)
            if packages is None:
                package_error = "Could not inspect the shared venv's installed distributions."
        except SystemExit as error:
            package_error = str(error)
    matched = packages_match(packages, pins) and not (lock_error or package_error)
    tools = published_tools(directory, digest) if env_ok else None
    models = sorted(str(root / "models" / name) for name in tools["models"]) if tools else []
    return {"storage_home": str(storage_home()), "runtime": str(root), "venv": str(directory),
            "python": str(env_python(directory)), "ocr_tool": str(root / "tools" / "ocr.py"),
            "ocr_models": models, "environment_ready": env_ok, "tools_ready": bool(tools),
            "lock": str(LOCK) if LOCK.is_file() else None,
            "lock_error": lock_error,
            "pinned_packages": len(pins) if pins else 0,
            "packages_source": "probe" if packages is not None else None, "packages": packages or {},
            "package_error": package_error,
            "pins_match": bool(matched) if LOCK.is_file() else None,
            "ready": bool(tools and matched and packages is not None)}


def ensure_environment():
    directory = shared_directory()
    python = env_python(directory)
    digest = requirements_digest()
    pins = lock_pins()
    no_setup = os.environ.get("FREE_SVG_NO_SETUP", "").lower()
    if no_setup not in ("", "0", "1", "false", "true"):
        raise SystemExit("Set FREE_SVG_NO_SETUP to 1 (require a prepared runtime) or 0 (allow setup).")

    if is_ready(directory, digest):
        packages = installed_packages(directory)
        if packages is not None and packages_match(packages, pins):
            if published_tools(directory, digest):
                return python
            if no_setup in ("1", "true"):
                raise SystemExit(f"Free-Svg at {storage_home()} has an incomplete tool inventory. "
                                 "FREE_SVG_NO_SETUP is enabled. Run setup before starting this job.")

    if no_setup in ("1", "true"):
        raise SystemExit(f"Free-Svg at {storage_home()} needs setup or repair. FREE_SVG_NO_SETUP is enabled. "
                         "Inspect it with local_runtime.py --status or run setup before starting this job.")
    if sys.version_info < MIN_PYTHON and not usable_interpreter(directory):
        raise SystemExit("Free-Svg needs Python 3.12 or newer to create its environment.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with installation_lock(directory.parent / ".free-svg-install.lock"):
        digest = requirements_digest()
        pins = lock_pins()
        packages = installed_packages(directory) if usable_interpreter(directory) else None
        if packages is not None and packages_match(packages, pins) and is_ready(directory, digest):
            if not published_tools(directory, digest):
                publish_tools(directory, json.loads((directory / RECEIPT).read_text(encoding="utf-8")))
            return python
        marker = directory / RECEIPT
        marker.unlink(missing_ok=True)
        env = process_environment(directory)
        # Retain the user's package source, proxy and offline wheel settings. Install
        # into this venv even when the invoking shell normally redirects pip elsewhere.
        for key in ("PIP_TARGET", "PIP_PREFIX", "PIP_USER"):
            env.pop(key, None)

        def setup(command):
            subprocess.run([command[0], "-X", "utf8", *command[1:]], check=True, stdout=sys.stderr, env=env)

        if not usable_interpreter(directory):
            print(f"Creating Free-Svg environment at {directory}", file=sys.stderr, flush=True)
            setup([sys.executable, "-I", "-m", "venv", "--without-pip", str(directory)])
            if not usable_interpreter(directory):
                raise SystemExit(f"Could not start the Free-Svg interpreter at {python}.")

        pip = [str(python), "-I", "-m", "pip"]
        def works(command):
            return subprocess.run(command, env=env, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode == 0

        if not works([*pip, "--version"]):
            if works([str(python), "-I", "-c", "import ensurepip"]):
                setup([str(python), "-I", "-m", "ensurepip", "--upgrade"])
            else:
                # Some Linux distributions ship venv and pip separately from ensurepip.
                # A host pip with --python operates on the target venv's site-packages.
                for seed in dict.fromkeys((sys.executable, sys._base_executable)):
                    pip = [seed, "-I", "-m", "pip", "--python", str(python)]
                    if works([*pip, "--version"]):
                        break
                else:
                    raise SystemExit("Free-Svg needs ensurepip or a bootstrap pip with --python support. "
                                     "Install the venv package for your Python and rerun this command.")
        pip += ["--disable-pip-version-check", "--require-virtualenv"]
        install = [*pip, "install", "--no-input", "--no-user", "--prefix", str(directory)]
        wheel_cache = runtime_directory() / "cache" / "wheels"
        if wheel_cache.is_dir():
            install.extend(["--find-links", wheel_cache.as_uri()])
        constraints = ["-c", str(LOCK)] if pins is not None else []
        print(f"Installing Free-Svg dependencies in {directory}"
              f"{' from requirements.lock' if pins is not None else ''}", file=sys.stderr, flush=True)
        setup([*install, "-r", str(REQUIREMENTS), *constraints])
        setup([*pip, "check"])

        inventory = """
import csv
import io
import json
import sys
import sysconfig
from importlib import metadata as packages
from pathlib import Path

sites = {Path(sysconfig.get_path(k)) for k in ("purelib", "platlib")}
metadata = sorted(str(p.relative_to(sys.prefix)) for site in sites for p in site.glob("*.dist-info/METADATA"))
assets = {}
try:
    dist = packages.distribution("rapidocr")
except packages.PackageNotFoundError:
    pass
else:
    # Distribution.files may omit deleted files; RECORD is the installed wheel's inventory.
    for item, _, expected_size in csv.reader(io.StringIO(dist.read_text("RECORD") or "")):
        if item.endswith(".onnx") or item in ("rapidocr/config.yaml", "rapidocr/default_models.yaml"):
            path = Path(dist.locate_file(item))
            if not path.is_file() or not expected_size or path.stat().st_size != int(expected_size):
                print(f"Incomplete OCR asset: {path}", file=sys.stderr)
                sys.exit(65)
            assets[str(path.relative_to(sys.prefix))] = int(expected_size)
    if not any(p.endswith(".onnx") for p in assets):
        raise RuntimeError("The installed RapidOCR distribution has no bundled models")
print(json.dumps({"base_python": sys._base_executable, "metadata": metadata, "ocr_assets": assets}))
"""
        inspect = [str(python), "-I", "-c", inventory]
        probe = subprocess.run(inspect, stdout=subprocess.PIPE, env=env)
        if probe.returncode == 65:
            version = (installed_packages(directory) or {}).get("rapidocr")
            if not version:
                raise SystemExit("Cannot determine the installed RapidOCR version for repair.")
            setup([*install, "--force-reinstall", "--no-deps", *constraints, f"rapidocr=={version}"])
            probe = subprocess.run(inspect, stdout=subprocess.PIPE, env=env)
        probe.check_returncode()
        state = json.loads(probe.stdout)
        state["packages"] = installed_packages(directory)
        if state["packages"] is None:
            raise SystemExit("Could not inspect the installed packages after setup.")
        if pins is not None and not packages_match(state["packages"], pins):
            drifted = {name: (pins[name], state["packages"].get(name))
                       for name in pins if state["packages"].get(name) != pins[name]}
            raise SystemExit("Installed packages do not satisfy requirements.lock: " +
                             ", ".join(f"{name} (want {want}, got {got})"
                                       for name, (want, got) in sorted(drifted.items())))
        state["requirements_sha256"] = digest
        state["lock_sha256"] = lock_digest()
        temp = marker.with_suffix(".tmp")
        temp.write_text(json.dumps(state), encoding="utf-8")
        os.replace(temp, marker)
        publish_tools(directory, state)
    return python


def require_python():
    # Agent runners usually capture pipes. Use one encoding throughout the
    # nested CLI calls even if the launching shell uses a Windows code page.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    try:
        return ensure_environment()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Free-Svg setup failed at {shared_directory()}: {exc}\n"
                         "Fix the setup error and rerun the same command.") from None


def enter_local_environment():
    python = require_python()
    directory = shared_directory()
    env = process_environment(directory)
    if Path(sys.prefix).resolve() == directory.resolve() and not (
            os.environ.get("PYTHONHOME") or os.environ.get("PYTHONPATH")):
        os.environ.update({key: env[key] for key in ("VIRTUAL_ENV", "PATH", "PYTHONIOENCODING")})
        return
    args = getattr(sys, "orig_argv", [sys.executable, *sys.argv])[1:]
    raise SystemExit(subprocess.run([str(python), *args], env=env).returncode)


def lock_text():
    directory = shared_directory()
    if not usable_interpreter(directory):
        raise SystemExit("Prepare a Python 3.12+ Free-Svg venv before generating a dependency lock.")
    packages = installed_packages(directory)
    if not packages:
        raise SystemExit("Prepare the Free-Svg environment before writing requirements.lock.")
    lines = ["# Pinned runtime for Free-Svg: direct dependencies from requirements.txt.",
             "# Regenerate with `python scripts/local_runtime.py --lock-write`."]
    declared = declared_requirements()
    validate_versions(declared, packages)
    for name in declared:
        lines.append(f"{name}=={packages[name]}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments == ["--status"]:
        print(json.dumps(runtime_status()))
        raise SystemExit(0)
    if arguments in (["--lock"], ["--lock-write"]):
        text = lock_text()
        if arguments == ["--lock"]:
            print(text, end="")
            raise SystemExit(0)
        with tempfile.NamedTemporaryFile(dir=LOCK.parent, prefix=".requirements-", suffix=".tmp",
                                         delete=False) as handle:
            stage = Path(handle.name)
        try:
            stage.write_bytes(text.encode("utf-8"))
            os.replace(stage, LOCK)
        finally:
            stage.unlink(missing_ok=True)
        print(json.dumps({"ok": True, "lock": str(LOCK), "packages": len(parse_lock(text))}))
        raise SystemExit(0)
    usage = "Usage: python local_runtime.py [--status | --lock | --lock-write | -- PYTHON_ARGUMENTS...]"
    if arguments in (["-h"], ["--help"]):
        print(f"{usage}\nWith no arguments, prepare the user runtime."
              " --status only inspects it; --lock prints pins; --lock-write refreshes requirements.lock.")
        raise SystemExit(0)
    if arguments and (arguments[0] != "--" or len(arguments) < 2):
        raise SystemExit(usage)
    interpreter = require_python()
    if arguments:
        raise SystemExit(subprocess.run([str(interpreter), *arguments[1:]],
                                        env=process_environment(shared_directory())).returncode)
    print(json.dumps(runtime_status()))
