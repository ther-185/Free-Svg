import io
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image
import resvg_py

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import native_fill
import prepare_geometry_cache as geometry

NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}
SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def wrap(children, **attrs):
    root = ET.fromstring(f'<svg xmlns="{SVG}" viewBox="0 0 64 64">{children}</svg>')
    root.attrib.update(attrs)
    return root


def masked_scene():
    return wrap('<defs><mask id="fade" maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">'
                '<rect width="64" height="64" fill="#808080"/><rect x="12" y="12" width="40" height="40" fill="#404040"/>'
                '<rect x="24" y="24" width="16" height="16" fill="#d0d0d0"/></mask></defs>'
                '<rect width="64" height="64" fill="#ff0000"/><rect x="18" width="40" height="64" fill="#0000ff"/>',
                mask="url(#fade)")


def render(root):
    data = resvg_py.svg_to_bytes(svg_string=ET.tostring(root, encoding="unicode"), zoom=2)
    return np.array(Image.open(io.BytesIO(data)).convert("RGBA"))


def slide_xml(root):
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        src = work/"in.svg"
        ET.ElementTree(root).write(src, encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPTS/"run_from_svg.py"), "--input-svg", str(src),
                        "--output-root", str(work), "--job-name", "figure1"], check=True, capture_output=True)
        with ZipFile(work/"figure1/figure1.pptx") as deck:
            assert not any(n.startswith("ppt/media/") for n in deck.namelist())
            return ET.fromstring(deck.read("ppt/slides/slide1.xml"))


class NativeFill(unittest.TestCase):
    def test_nested_mask_and_uniform_opacity(self):
        for tree in [masked_scene(), wrap('<rect width="52" height="50" fill="red"/>'
                                         '<rect x="18" width="40" height="50" fill="blue"/>',opacity=".5")]:
            original = render(tree)
            groups = native_fill.native_groups(tree, geometry.parse_canvas(tree), geometry)
            for node, (_, alpha) in groups.items():
                node.set("opacity", str(alpha))
            np.testing.assert_array_equal(render(tree), original)
        slide = slide_xml(masked_scene())
        self.assertEqual({int(n.get("amt")) for n in slide.findall(".//a:alphaModFix", NS)},
                         {round(v/255*100000) for v in (64,128,208)})
        self.assertFalse(slide.findall(".//p:pic", NS))

    def test_legacy_ring_with_stroke_is_one_native_object(self):
        elem = slide_xml(wrap('<path d="M4 4H60V60H4Z M16 16H48V48H16Z" fill="#486888" '
                              'stroke="red" stroke-linejoin="round" fill-rule="evenodd"/>'))
        self.assertEqual(len(elem.findall(".//a:custGeom", NS)), 1)
        paths = elem.findall(".//a:custGeom/a:pathLst/a:path", NS)
        self.assertEqual([len(p.findall("a:close", NS)) for p in paths], [2, 2])
        self.assertEqual(paths[0].get("stroke"), "0")
        self.assertEqual(paths[1].get("fill"), "none")
        self.assertIsNotNone(elem.find(".//a:ln/a:round", NS))

    def test_transformed_canvas_clip_and_unclipped_neighbor(self):
        tree = wrap('<defs><clipPath id="frame"><rect width="32" height="32"/></clipPath></defs>'
                    '<g transform="scale(2)" clip-path="url(#frame)" fill="none">'
                    '<path d="M-4 10H12" stroke="red" stroke-width="4" stroke-linecap="round"/></g>'
                    '<path d="M-8 45H25" fill="none" stroke="blue" stroke-linecap="round"/>')
        before = render(tree)
        native_fill.native_groups(tree, geometry.parse_canvas(tree), geometry)
        after = render(tree)
        # resvg samples a native round cap and its quadratic outline differently
        # on edge pixels. Compare painted interiors, transparent margins, and coverage.
        np.testing.assert_array_equal(after[:, :48], before[:, :48])
        np.testing.assert_array_equal(after[:, 57:], before[:, 57:])
        np.testing.assert_array_equal(after[40, 53], [255, 0, 0, 255])
        # In source units the visible red area is a 24 x 8 strip plus half a radius-4 disc.
        for picture in (before, after):
            area = picture[:64, :, 3].sum() / (255 * 2**2)
            self.assertAlmostEqual(area, 24*8 + math.pi*4**2/2, delta=1)
        self.assertEqual(tree[-1].get("d"), "M-8 45H25")
        self.assertEqual(tree[1][0].get("fill"), "red")
        elem = slide_xml(tree)
        self.assertIsNotNone(elem.find('.//a:ln[@cap="rnd"]',NS))


if __name__ == "__main__":
    unittest.main()
