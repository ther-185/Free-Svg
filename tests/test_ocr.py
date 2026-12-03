import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFont


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0,str(SCRIPTS))
from local_runtime import runtime_directory, shared_directory
from ocr_tool import prepare


class SharedOCR(unittest.TestCase):
    def test_offline_recognition_reuses_models_across_work_directories(self):
        tools = runtime_directory()
        record = json.loads((tools/"tools.json").read_text())
        paths = [tools/"models"/name for name in record["models"]]
        self.assertGreaterEqual(len(paths),3)
        stamps = [p.stat().st_mtime_ns for p in paths]
        receipt = shared_directory()/".free-svg-ready.json"
        ready_time = receipt.stat().st_mtime_ns
        driver = """
import runpy, sys
from pathlib import Path
entry = Path(sys.argv[1])
sys.path.insert(0,str(entry.parent))
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
        raise RuntimeError('Unexpected network request')
sys.addaudithook(offline)
sys.argv = [str(entry),'--input-image','paper.png','--output-dir','result']
runpy.run_path(str(entry),run_name='__main__')
"""
        with tempfile.TemporaryDirectory() as tmp:
            image = Image.new("RGB",(460,110),"white")
            ImageDraw.Draw(image).text((25,15),"Glucose",font=ImageFont.load_default(size=65),fill="black")
            for dirname in ("first project","second project"):
                cwd = Path(tmp)/dirname
                cwd.mkdir()
                image.save(cwd/"paper.png")
                subprocess.run([sys.executable,"-I","-B","-c",driver,str(SCRIPTS/"prepare_ocr.py")],
                               cwd=cwd,capture_output=True,check=True,timeout=120)
                doc=json.loads((cwd/"result/text-manifest.json").read_text(encoding="utf-8"))
                self.assertIn("glucose", [x["content"].lower() for x in doc["text_elements"]])
                self.assertFalse(list(cwd.rglob("*.onnx")))
                self.assertFalse(list(cwd.rglob("pyvenv.cfg")))
            self.assertEqual([p.stat().st_mtime_ns for p in paths],stamps)
            self.assertEqual(receipt.stat().st_mtime_ns,ready_time)

    def test_reviewed_manifest_preserves_edits_and_checks_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); image=Image.new("RGB",(220,70),"white")
            ImageDraw.Draw(image).text((12,8),"CoQ",font=ImageFont.load_default(size=40),fill="black")
            src=root/"original.png";image.save(src)
            doc={"schema_version":"1.0","source_canvas":{"width":220,"height":70},
                 "source_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),
                 "text_elements":[{"id":"label","content":"CoQ","ocr_polygon":[[8,7],[110,7],[110,55],[8,55]],
                                   "ocr_confidence":.9,"x":15,"y":44,"font_size":39,"fill":"#111111"}]}
            manifest=root/"reviewed.json";manifest.write_text(json.dumps(doc))
            cleaned,output,count=prepare(src,root/"out",manifest)
            self.assertEqual(count,1)
            self.assertEqual(json.loads(output.read_text())["text_elements"][0]["x"],15)
            self.assertGreater(np.asarray(Image.open(cleaned)).mean(),np.asarray(image).mean())
            doc["source_sha256"]="another input";manifest.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"different source"):
                prepare(src,root/"out",manifest)
