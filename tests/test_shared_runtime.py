"""Exercise real venv and pip creation offline with an isolated user and a tiny wheel."""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile


RUNTIME = Path(__file__).resolve().parents[1] / "scripts" / "local_runtime.py"
PROBE = """from local_runtime import enter_local_environment
enter_local_environment()
import json, os, sys, free_svg_test_dep
print(json.dumps([sys.executable, sys.prefix, os.environ['VIRTUAL_ENV'],
                  os.getcwd(), free_svg_test_dep.VERSION]))
"""


class SharedRuntime(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "test profile"
        self.venv = self.home / ".codex" / "venvs" / "free-svg"
        self.marker = self.venv / ".free-svg-ready.json"
        self.wheels = self.root / "wheels"
        self.wheels.mkdir()
        self.env = {**os.environ, "USERPROFILE": str(self.home), "HOME": str(self.home),
                    "VIRTUAL_ENV": str(self.root / "different project"), "PIP_NO_INDEX": "1",
                    "PIP_FIND_LINKS": self.wheels.as_uri(), "PIP_CONFIG_FILE": os.devnull,
                    "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        for name in ("FREE_SVG_HOME", "FREE_SVG_NO_SETUP"):
            self.env.pop(name, None)

    def wheel(self, version):
        info = f"free_svg_test_dep-{version}.dist-info"
        files = {"free_svg_test_dep.py": f"VERSION = {version!r}\n",
                 f"{info}/METADATA": f"Metadata-Version: 2.1\nName: free-svg-test-dep\nVersion: {version}\n",
                 f"{info}/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
        files[f"{info}/RECORD"] = "".join(f"{p},,\n" for p in [*files, f"{info}/RECORD"])
        with ZipFile(self.wheels / f"free_svg_test_dep-{version}-py3-none-any.whl", "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)

    def entry(self, name):
        skill = self.root / name
        scripts = skill / "scripts"
        scripts.mkdir(parents=True)
        shutil.copyfile(RUNTIME, scripts / RUNTIME.name)
        shutil.copyfile(RUNTIME.with_name("ocr_tool.py"), scripts / "ocr_tool.py")
        (skill / "requirements.txt").write_text("free-svg-test-dep==1.0\n", encoding="utf-8")
        entry = scripts / "probe.py"
        entry.write_text(PROBE, encoding="utf-8")
        return entry

    def call(self, entry, cwd, *extra):
        return subprocess.run([sys.executable, "-X", "utf8", str(entry), *extra], cwd=cwd, env=self.env,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)

    def pip(self, *args):
        python = self.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        installer = [str(python), "-I", "-B", "-m", "pip"]
        if subprocess.run([*installer, "--version"], env=self.env, capture_output=True).returncode:
            installer = [sys._base_executable, "-I", "-B", "-m", "pip", "--python", str(python)]
        subprocess.run([*installer, *args], cwd=self.root, env=self.env, capture_output=True, check=True)

    def assert_worker(self, proc, cwd, version):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        exe, prefix, active, actual_cwd, installed = json.loads(proc.stdout)
        self.assertEqual(Path(prefix), self.venv)
        self.assertEqual(Path(active), self.venv)
        self.assertTrue(Path(exe).is_relative_to(self.venv))
        self.assertEqual(Path(actual_cwd), cwd)
        self.assertEqual(installed, version)
        return exe

    def test_concurrent_cold_start_and_warm_reuse_across_projects_and_copies(self):
        self.wheel("1.0")
        entries = [self.entry("first skill"), self.entry("second skill")]
        # A different checkout's newline convention must not force a reinstall.
        (entries[1].parents[1] / "requirements.txt").write_bytes(b"free-svg-test-dep==1.0\r\n")
        dirs = [self.root / "work A", self.root / "work B"]
        for path in dirs:
            path.mkdir()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.call, entries, dirs))
        interpreters = [self.assert_worker(p, d, "1.0") for p, d in zip(results, dirs)]
        self.assertEqual(interpreters[0], interpreters[1])
        self.assertEqual(sum(p.stderr.count("Installing Free-Svg dependencies") for p in results), 1)
        timestamp = self.marker.stat().st_mtime_ns
        self.assert_worker(self.call(entries[1], dirs[0]), dirs[0], "1.0")
        self.assertEqual(self.marker.stat().st_mtime_ns, timestamp)
        self.assertEqual(list(self.root.rglob("pyvenv.cfg")), [self.venv / "pyvenv.cfg"])

    def test_retry_missing_wheel_and_refresh_changed_requirements_in_place(self):
        entry = self.entry("skill")
        failure = self.call(entry, self.root)
        self.assertNotEqual(failure.returncode, 0)
        self.assertFalse(self.marker.exists())
        self.wheel("1.0")
        python = self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        config_time = (self.venv / "pyvenv.cfg").stat().st_mtime_ns
        self.wheel("2.0")
        (entry.parents[1] / "requirements.txt").write_text("free-svg-test-dep==2.0\n", encoding="utf-8")
        self.assertEqual(self.assert_worker(self.call(entry, self.root), self.root, "2.0"), python)
        self.pip("uninstall", "-y", "free-svg-test-dep")
        self.assert_worker(self.call(entry, self.root), self.root, "2.0")
        self.assertEqual((self.venv / "pyvenv.cfg").stat().st_mtime_ns, config_time)

    def test_status_and_no_setup_do_not_create_files_or_fall_back(self):
        entry = self.entry("installed skill")
        bootstrap = entry.with_name("local_runtime.py")
        custom = self.root / "explicit storage"
        self.env.update(FREE_SVG_HOME=str(custom), FREE_SVG_NO_SETUP="1")
        query = self.call(bootstrap, self.root, "--status")
        self.assertEqual(query.returncode, 0, query.stderr)
        status = json.loads(query.stdout)
        self.assertFalse(status["ready"])
        self.assertEqual(Path(status["venv"]), custom / "venvs/free-svg")
        self.assertEqual(Path(status["runtime"]), custom / "skill-runtimes/free-svg")
        refused = self.call(entry, self.root)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("FREE_SVG_NO_SETUP", refused.stderr)
        self.env["FREE_SVG_HOME"] = "relative-storage"
        invalid = self.call(bootstrap, self.root, "--status")
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("absolute", invalid.stderr)
        self.assertFalse(custom.exists())
        self.assertFalse((self.root / "relative-storage").exists())
        self.assertFalse(self.home.exists())

    def test_agents_share_override_despite_unavailable_default_home(self):
        self.wheel("1.0")
        entries = [self.entry("first host"), self.entry("second host")]
        custom = self.root / "公共 data"
        self.home.write_text("The default storage cannot be created below this file.")
        self.env["FREE_SVG_HOME"] = str(custom)
        self.venv = custom / "venvs/free-svg"
        self.marker = self.venv / ".free-svg-ready.json"
        dirs = [self.root / "工作 A", self.root / "work B"]
        for directory in dirs:
            directory.mkdir()
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = list(pool.map(self.call, entries, dirs))
        for proc, cwd in zip(jobs, dirs):
            self.assert_worker(proc, cwd, "1.0")
        self.assertEqual(sum(p.stderr.count("Installing Free-Svg dependencies") for p in jobs), 1)
        bootstrap = entries[0].with_name("local_runtime.py")
        state = json.loads(self.marker.read_text())
        # The historic receipt can outlive the launcher it recorded. A working
        # target interpreter can still be used without an installation or a write.
        state["base_python"] = str(self.root / "gone-launcher")
        self.marker.write_text(json.dumps(state), encoding="utf-8")
        stamps = [self.marker, custom / "skill-runtimes/free-svg/tools.json"]
        before = [p.stat().st_mtime_ns for p in stamps]
        self.env.update(FREE_SVG_NO_SETUP="1", PIP_FIND_LINKS=(self.root / "absent wheels").as_uri())
        self.env["FREE_SVG_HOME"] = str(custom / ".." / custom.name)
        self.assertTrue(json.loads(self.call(bootstrap, dirs[0], "--status").stdout)["ready"])
        self.assert_worker(self.call(entries[1], dirs[0]), dirs[0], "1.0")
        if os.name == "nt" and shutil.which("powershell"):
            resolver = bootstrap.with_name("resolve-python.ps1")
            shutil.copyfile(RUNTIME.with_name(resolver.name), resolver)
            run = subprocess.run(
                [shutil.which("powershell"), "-NoProfile", "-Command",
                 "[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false); "
                 "& $env:SVG_TEST_RESOLVER"], cwd=dirs[1], capture_output=True, encoding="utf-8",
                env={**self.env, "SVG_TEST_RESOLVER": str(resolver),
                     "PATH": str(Path(os.environ["SystemRoot"]) / "System32")})
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(Path(run.stdout.strip()), self.venv / "Scripts/python.exe")
        self.assertEqual([p.stat().st_mtime_ns for p in stamps], before)
        self.assertEqual(list(self.root.rglob("pyvenv.cfg")), [self.venv / "pyvenv.cfg"])
        # Once the tool is missing, report the partial state without repairing it.
        tool = custom / "skill-runtimes/free-svg/tools/ocr.py"
        tool.unlink()
        status = json.loads(self.call(bootstrap, dirs[0], "--status").stdout)
        self.assertTrue(status["environment_ready"])
        self.assertFalse(status["tools_ready"])
        self.assertNotEqual(self.call(entries[1], dirs[1]).returncode, 0)
        self.assertFalse(tool.exists())
        worker = Path(status["python"])
        worker.rename(worker.with_name("missing-worker.fixture"))
        self.assertFalse(json.loads(self.call(bootstrap, dirs[0], "--status").stdout)["environment_ready"])

    @unittest.skipUnless(os.name == "posix" and getattr(os, "geteuid", lambda: 0)() != 0,
                         "requires POSIX read-only permissions and a non-root user")
    def test_frozen_runtime_and_skill_work_with_read_only_home(self):
        self.wheel("1.0")
        entry = self.entry("read only skill")
        custom = self.root / "prepared runtime"
        self.env["FREE_SVG_HOME"] = str(custom)
        self.venv = custom / "venvs/free-svg"
        self.marker = self.venv / ".free-svg-ready.json"
        self.home.mkdir()
        self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        paths = [self.home]
        for root in (entry.parents[1], custom):
            paths.extend([root, *(p for p in root.rglob("*") if not p.is_symlink())])
        modes = [(p, p.stat().st_mode & 0o777) for p in paths]
        try:
            for p, mode in reversed(modes):
                p.chmod(mode & ~0o222)
            for root in (self.home, custom, entry.parent):
                with self.assertRaises(PermissionError):
                    (root / "write-probe").touch()
            self.env.update(FREE_SVG_NO_SETUP="1", PIP_FIND_LINKS=(self.root/"absent wheels").as_uri())
            self.env.pop("PYTHONDONTWRITEBYTECODE", None)
            self.assertTrue(json.loads(self.call(entry.with_name("local_runtime.py"), self.root, "--status").stdout)["ready"])
            self.assert_worker(self.call(entry, self.root), self.root, "1.0")
            self.assertFalse(list(self.home.iterdir()))
        finally:
            for p, mode in modes:
                p.chmod(mode)

    def test_tools_are_published_once_and_missing_model_is_repaired_without_new_venv(self):
        entry = self.entry("portable copy")
        self.wheel("1.0")
        name = "rapidocr-1.0.dist-info"
        files = {"rapidocr/models/test.onnx": "offline model fixture",
                 f"{name}/METADATA": "Metadata-Version: 2.1\nName: rapidocr\nVersion: 1.0\n",
                 f"{name}/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
        files[f"{name}/RECORD"] = "".join(f"{n},,{len(v)}\n" for n,v in files.items()) + f"{name}/RECORD,,\n"
        with ZipFile(self.wheels / "rapidocr-1.0-py3-none-any.whl", "w") as wheel:
            for n,v in files.items():
                wheel.writestr(n,v)
        (entry.parents[1] / "requirements.txt").write_text("free-svg-test-dep==1.0\nrapidocr==1.0\n")
        self.assert_worker(self.call(entry,self.root),self.root,"1.0")
        tools = self.home / ".codex/skill-runtimes/free-svg"
        model = tools / "models/test.onnx"
        self.assertEqual(model.read_text(), files["rapidocr/models/test.onnx"])
        (model.parent / "unrelated.onnx").touch()
        status = json.loads(self.call(entry.with_name("local_runtime.py"), self.root, "--status").stdout)
        self.assertEqual(status["ocr_models"], [str(model)])
        marker_time = self.marker.stat().st_mtime_ns
        cfg_time = (self.venv / "pyvenv.cfg").stat().st_mtime_ns
        model.unlink()
        warm = self.call(entry,self.root)
        self.assert_worker(warm,self.root,"1.0")
        self.assertNotIn("Installing Free-Svg dependencies",warm.stderr)
        self.assertEqual(marker_time,self.marker.stat().st_mtime_ns)
        self.assertTrue(model.is_file())
        tool = tools / "tools/ocr.py"
        self.assertEqual(tool.read_bytes(), RUNTIME.with_name("ocr_tool.py").read_bytes())
        tool.unlink()
        self.assert_worker(self.call(entry,self.root),self.root,"1.0")
        self.assertEqual(marker_time,self.marker.stat().st_mtime_ns)
        self.assertTrue(tool.is_file())
        next(self.venv.rglob("test.onnx")).unlink()
        self.assert_worker(self.call(entry,self.root),self.root,"1.0")
        self.assertEqual(model.read_text(), files["rapidocr/models/test.onnx"])
        self.assertEqual(cfg_time,(self.venv / "pyvenv.cfg").stat().st_mtime_ns)
        self.assertEqual(list(self.root.rglob("pyvenv.cfg")), [self.venv / "pyvenv.cfg"])


    def test_home_override_accepts_quoting_and_home_shorthand(self):
        bootstrap = self.entry("normalized root").with_name("local_runtime.py")
        quoted = self.root / "quoted root"
        self.env["FREE_SVG_HOME"] = f'  "{quoted}"  '
        self.assertEqual(Path(json.loads(self.call(bootstrap, self.root, "--status").stdout)["storage_home"]),
                         quoted)
        self.assertFalse(quoted.exists())
        self.env["FREE_SVG_HOME"] = "~/shorthand root"
        self.assertEqual(Path(json.loads(self.call(bootstrap, self.root, "--status").stdout)["storage_home"]),
                         self.home / "shorthand root")
        self.assertFalse((self.home / "shorthand root").exists())
        self.env["FREE_SVG_HOME"] = "'" + str(self.root / "single quoted") + "'"
        self.assertEqual(Path(json.loads(self.call(bootstrap, self.root, "--status").stdout)["storage_home"]),
                         self.root / "single quoted")
        self.env["FREE_SVG_HOME"] = "not/absolute"
        refused = self.call(bootstrap, self.root, "--status")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("absolute", refused.stderr)

    def test_lock_pins_drive_install_and_receipt_records_resolved_versions(self):
        entry = self.entry("locked skill")
        (entry.parents[1] / "requirements.txt").write_text("free-svg-test-dep>=1,<3\n")
        lock = entry.parents[1] / "requirements.lock"
        self.wheel("1.0")
        lock.write_text("# pinned test runtime\nfree-svg-test-dep==1.0\n", encoding="utf-8")
        self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        receipt = json.loads(self.marker.read_text(encoding="utf-8"))
        self.assertEqual(receipt["packages"]["free-svg-test-dep"], "1.0")
        self.assertEqual(receipt["lock_sha256"], hashlib.sha256(lock.read_bytes()).hexdigest())
        status = json.loads(self.call(entry.with_name("local_runtime.py"), self.root, "--status").stdout)
        self.assertTrue(status["ready"])
        self.assertTrue(status["pins_match"])
        self.assertEqual(status["pinned_packages"], 1)
        # A changed pin reinstalls just that distribution and refreshes the receipt.
        self.wheel("2.0")
        lock.write_text("free-svg-test-dep==2.0\n", encoding="utf-8")
        self.assert_worker(self.call(entry, self.root), self.root, "2.0")
        self.assertEqual(json.loads(self.marker.read_text(encoding="utf-8"))["packages"]["free-svg-test-dep"],
                         "2.0")

    def test_stale_lock_is_reported_before_any_install(self):
        entry = self.entry("stale lock")
        (entry.parents[1] / "requirements.lock").write_text("numpy==1.0\n", encoding="utf-8")
        self.wheel("1.0")
        refused = self.call(entry, self.root)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("out of date", refused.stderr)
        self.assertFalse(self.marker.exists())
        status = json.loads(self.call(entry.with_name("local_runtime.py"), self.root, "--status").stdout)
        self.assertFalse(status["ready"])
        self.assertIn("out of date", status["lock_error"])

    def test_out_of_range_pin_is_rejected_before_setup_and_by_status(self):
        entry = self.entry("mismatched range")
        root = entry.parents[1]
        (root / "requirements.txt").write_text("Free_Svg_Test_Dep>=2.0,<3\n")
        (root / "requirements.lock").write_text("free-svg-test-dep==1.0\n")
        proc = self.call(entry, self.root)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("does not satisfy", proc.stderr)
        status = json.loads(self.call(entry.with_name(RUNTIME.name), self.root, "--status").stdout)
        self.assertFalse(status["ready"])
        self.assertFalse(status["pins_match"])
        self.assertIn("free-svg-test-dep==1.0", status["lock_error"])
        self.assertFalse(self.venv.exists())

    def test_regenerating_lock_observes_the_prepared_environment_without_downgrade(self):
        entry = self.entry("maintenance")
        root = entry.parents[1]
        bootstrap = entry.with_name(RUNTIME.name)
        lock = root / "requirements.lock"
        (root / "requirements.txt").write_text("free-svg-test-dep>=1,<3\n")
        lock.write_text("free-svg-test-dep==1.0\n")
        self.wheel("1.0")
        self.wheel("2.0")
        self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        receipt = self.marker.read_bytes()
        self.pip("install", "--no-index", "--find-links", str(self.wheels), "free-svg-test-dep==2.0")
        preview = self.call(bootstrap, self.root, "--lock")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("free-svg-test-dep==2.0", preview.stdout)
        self.assertEqual(lock.read_text(), "free-svg-test-dep==1.0\n")
        status = json.loads(self.call(bootstrap, self.root, "--status").stdout)
        self.assertFalse(status["pins_match"])
        self.assertEqual(status["packages"]["free-svg-test-dep"], "2.0")
        lock.write_text("new-stale-pin==1\n")
        written = self.call(bootstrap, self.root, "--lock-write")
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertEqual(lock.read_text(), preview.stdout)
        self.assertEqual(self.marker.read_bytes(), receipt)
        self.assert_worker(self.call(entry, self.root), self.root, "2.0")
        # Missing or incompatible dependencies must not replace the last valid lock.
        for requirement in ("missing-package", "free-svg-test-dep>=3"):
            (root / "requirements.txt").write_text(requirement + "\n")
            refused = self.call(bootstrap, self.root, "--lock-write")
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(lock.read_text(), preview.stdout)

    def test_live_metadata_and_duplicates_override_an_old_receipt(self):
        entry = self.entry("drift")
        bootstrap = entry.with_name(RUNTIME.name)
        (entry.parents[1] / "requirements.lock").write_text("free-svg-test-dep==1.0\n")
        self.wheel("1.0")
        self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        self.env["FREE_SVG_NO_SETUP"] = "1"
        metadata = next(self.venv.rglob("free_svg_test_dep-1.0.dist-info")) / "METADATA"
        data = metadata.read_text()
        metadata.write_text(data.replace("Version: 1.0", "Version: 2.0"))
        status = json.loads(self.call(bootstrap, self.root, "--status").stdout)
        self.assertEqual(status["packages_source"], "probe")
        self.assertEqual(status["packages"]["free-svg-test-dep"], "2.0")
        self.assertFalse(status["pins_match"])
        self.assertFalse(status["ready"])
        self.assertNotEqual(self.call(entry, self.root).returncode, 0)
        self.wheel("2.0")
        metadata.write_text(data)
        self.pip("install", "--target", str(metadata.parent.parent), "--upgrade", "free-svg-test-dep==2.0")
        status = json.loads(self.call(bootstrap, self.root, "--status").stdout)
        self.assertFalse(status["ready"])
        self.assertIn("duplicate metadata", status["package_error"])
        for no_setup in ("0", "1"):
            self.env["FREE_SVG_NO_SETUP"] = no_setup
            proc = self.call(entry, self.root)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("duplicate metadata", proc.stderr)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell required")
    def test_powershell_and_python_use_default_home_for_normalized_empty_override(self):
        entry = self.entry("empty override")
        self.wheel("1.0")
        expected = self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        resolver = entry.with_name("resolve-python.ps1")
        shutil.copyfile(RUNTIME.with_name(resolver.name), resolver)
        for raw in ('   ', '  ""  ', "  ''  "):
            self.env["FREE_SVG_HOME"] = raw
            status = json.loads(self.call(entry.with_name(RUNTIME.name), self.root, "--status").stdout)
            self.assertEqual(Path(status["python"]), Path(expected))
            proc = subprocess.run([shutil.which("powershell"), "-NoProfile", "-File", str(resolver)],
                                  cwd=self.root, env=self.env, capture_output=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(Path(proc.stdout.strip()), Path(expected))

    @unittest.skipUnless(os.name == "nt" and shutil.which("icacls"), "Windows ACL read-only check")
    def test_frozen_runtime_and_skill_work_with_read_only_directories_on_windows(self):
        self.wheel("1.0")
        entry = self.entry("read only skill")
        custom = self.root / "prepared runtime"
        self.env["FREE_SVG_HOME"] = str(custom)
        self.venv = custom / "venvs/free-svg"
        self.marker = self.venv / ".free-svg-ready.json"
        self.home.mkdir()
        self.assert_worker(self.call(entry, self.root), self.root, "1.0")
        identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
        sid = next(csv.reader([identity.decode("ascii", errors="replace").strip()]))[1]
        targets = [self.home, entry.parents[1], custom]

        def acl(path, *arguments):
            subprocess.run(["icacls", str(path), *arguments], capture_output=True, check=True)

        protected = []
        try:
            for target in targets:
                acl(target, "/deny", "*" + sid + ":(OI)(CI)(WD,AD,WEA,WA,DE,DC)")
                protected.append(target)
            tools = custom / "skill-runtimes/free-svg"
            for target in [*targets, entry.parent, self.venv, self.venv/"Lib/site-packages",
                           tools, tools/"tools", tools/"models"]:
                with self.assertRaises(PermissionError):
                    (target / "write-probe").touch()
            for target in (entry, self.marker, tools/"tools.json", tools/"tools/ocr.py"):
                with self.assertRaises(PermissionError):
                    with target.open("r+b"):
                        pass
            self.env.update(FREE_SVG_NO_SETUP="1", PIP_FIND_LINKS=(self.root / "absent wheels").as_uri())
            self.env.pop("PYTHONDONTWRITEBYTECODE", None)
            status = json.loads(self.call(entry.with_name("local_runtime.py"), self.root, "--status").stdout)
            self.assertTrue(status["ready"])
            self.assert_worker(self.call(entry, self.root), self.root, "1.0")
            self.assertFalse(list(self.home.iterdir()))
        finally:
            for target in reversed(protected):
                acl(target, "/remove:d", "*" + sid)


if __name__ == "__main__":
    unittest.main()
