import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


class TracerEntryPoint(unittest.TestCase):
    def test_concurrent_unnamed_exports_reserve_distinct_job_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            for label in ("first", "second"):
                (workspace / (label + ".svg")).write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40">'
                    f'<text x="5" y="20">{label}</text></svg>', encoding="utf-8")

            def export(label):
                run = subprocess.run([sys.executable, str(ROOT / "scripts/run_from_svg.py"), "--input-svg",
                                      label + ".svg", "--output-root", "共享 output"], cwd=workspace,
                                     env={**os.environ, "PYTHONIOENCODING": "gbk", "PYTHONUTF8": "0"},
                                     capture_output=True, check=True)
                self.assertNotIn("Traceback", run.stderr.decode("utf-8"))
                file = Path(json.loads(run.stdout.decode("utf-8").splitlines()[-1])["pptx"])
                self.assertEqual(file.parent.parent, workspace / "共享 output")
                with ZipFile(file) as deck:
                    slide = ET.fromstring(deck.read("ppt/slides/slide1.xml"))
                self.assertEqual([t.text for t in slide.findall(".//{*}t")], [label])
                return file.parent.name

            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(set(pool.map(export, ["first", "second"])), {"figure1", "figure2"})

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell required")
    def test_powershell_respects_set_location_and_relative_output(self):
        with tempfile.TemporaryDirectory() as directory:
            run_start = Path(directory)
            work = run_start / "工作 project"
            work.mkdir()
            shutil.copyfile(ROOT / "examples/selftest/figure.png", work / "input.png")
            cmd = ("$ErrorActionPreference='Stop'; Set-Location -LiteralPath $env:SVG_TEST_WORK; "
                   "& $env:SVG_TEST_SCRIPT -InputImage input.png -OutputSvg 'result/figure.svg'; "
                   "if ($LASTEXITCODE) {exit $LASTEXITCODE}")
            proc = subprocess.run([shutil.which("powershell"), "-NoProfile", "-Command", cmd],
                                  cwd=run_start, env={**os.environ, "SVG_TEST_WORK": str(work),
                                  "SVG_TEST_SCRIPT": str(ROOT / "scripts/vectorize-png.ps1")},
                                  capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIsNotNone(ET.parse(work/"result/figure.svg").getroot().find(".//{*}path"))
            self.assertFalse((run_start/"result").exists())

    def test_wrapper_preserves_direct_tracer_settings(self):
        image = ROOT / "examples/selftest/figure.png"
        scripts = ROOT / "scripts"
        settings = ["--canvas", "320x200", "--work-pixels", "18000", "--colors", "6",
                    "--faces", "16", "--separate-fills", "--svg11-doctype", "--keep-entities"]
        python = [sys.executable, "-X", "utf8"]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            direct, wrapped = work / "direct.svg", work / "wrapped.svg"
            subprocess.run([*python, str(scripts / "free-svg.py"), str(image), str(direct), *settings],
                           cwd=work, capture_output=True, check=True)
            subprocess.run([*python, str(scripts / "vectorize_png.py"), "--input-image", str(image),
                            "--output-svg", str(wrapped), *settings], cwd=work, capture_output=True, check=True)
            self.assertEqual(wrapped.read_bytes(), direct.read_bytes())
            self.assertIn(b"<!DOCTYPE svg", direct.read_bytes())
            svg = ET.parse(wrapped).getroot()
            self.assertEqual(tuple(map(float, svg.get("viewBox").split())), (0, 0, 320, 200))
            self.assertFalse(any("data-free-svg-faces" in node.attrib for node in svg.iter()))

    def test_python_wrapper_finds_the_packaged_tracer_from_another_directory(self):
        contract = json.loads((ROOT / "references/platform-contract.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            run = subprocess.run(
                [sys.executable, "-X", "utf8", str(ROOT / "scripts/vectorize_png.py"),
                 "--input-image", str(ROOT / "examples/selftest/figure.png"), "--output-svg", "traced.svg"],
                cwd=directory, capture_output=True, text=True, encoding="utf-8", check=True,
            )
            receipt = json.loads(run.stdout.splitlines()[-1])
            self.assertTrue(receipt["ok"])
            self.assertEqual(Path(receipt["tracer"]), ROOT / "scripts/free-svg.py")
            self.assertEqual(ROOT / contract["tracerPath"], Path(receipt["tracer"]))
            root = ET.parse(Path(directory) / "traced.svg").getroot()
            self.assertEqual(list(map(float, root.attrib["viewBox"].split())), [0, 0, 600, 400])
            self.assertIsNotNone(root.find(".//{*}path"))
            self.assertIsNone(root.find(".//{*}image"))

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell"), "Windows PowerShell required")
    def test_powershell_example_passes_the_selected_python_to_the_tracer(self):
        powershell = shutil.which("powershell")
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "portable skill"
            shutil.copytree(ROOT / "scripts", package / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copyfile(ROOT / "requirements.txt", package / "requirements.txt")
            examples = package / "examples"
            examples.mkdir()
            helper = examples / "vectorize-image.ps1"
            shutil.copyfile(ROOT / "examples" / helper.name, helper)
            output = package / "out"
            # The relocated package has no venv and PATH provides no fallback Python.
            env = dict(os.environ, PATH=str(Path(os.environ["SystemRoot"]) / "System32"))
            subprocess.run(
                [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(helper),
                 "-InputImage", str(ROOT / "examples/selftest/figure.png"), "-OutputRoot", str(output),
                 "-TextManifest", str(ROOT / "examples/selftest/text.json"), "-PythonExe", sys.executable],
                cwd=package, env=env, capture_output=True, check=True,
            )
            report = json.loads((output / "svg-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["counts"]["text"], 2)
            self.assertEqual(report["raster_node_count"], 0)


if __name__ == "__main__":
    unittest.main()
