"""Check the two face representations used by the PNG tracer."""
import importlib
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
trace = importlib.import_module("free-svg")
from edit_groups import parse_outline
from svg_metadata import EDIT_FACE_COUNT


class TracingFaces(unittest.TestCase):
    def test_grouping_keeps_the_original_paths_and_pixels(self):
        root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 104 72")
        ET.SubElement(root, "rect", width="104", height="72", fill="#e6eeea")
        paths = ["M9 13L17 12L19 16L14 18L11 17Z", "M22 14L35 12L38 18L32 22L21 21Z"]
        for path in paths:
            ET.SubElement(root, "path", fill="#84585d", d=path)
        pixels = trace.rendered_rgb(root, 104, 72).astype("uint8")
        drawing = trace.organize_editable_faces(root, pixels, pressure=0)
        group = drawing.find("g")
        self.assertIsNotNone(group)
        self.assertEqual(group.get(EDIT_FACE_COUNT), "2")
        self.assertEqual(group.get("fill"), "#84585d")
        self.assertEqual([node.get("d") for node in group], paths)
        np.testing.assert_array_equal(trace.rendered_rgb(drawing, 104, 72), pixels)

    def test_inset_remains_a_hole_except_in_the_conservative_paint_candidate(self):
        outer = trace.plain_polygon(np.array([[0., 0.], [90., 0.], [90., 60.], [0., 60.]]))
        inset = trace.rounded_box_curve((45., 30.), (1., 0.), 14., 9., 1.)
        edges = [(0, 1, 0, 0, outer, True), (1, 2, 1, 1, inset, True)]
        colors = np.array([[0, 0, 0], [247, 230, 224], [44, 111, 129]])
        for covered in (False, True):
            with self.subTest(covered=covered):
                drawing = trace.draw_partition(90, 60, 2, colors, np.ones(3), edges, False,
                                                solid_insets=True, cover_insets=covered)
                backing, foreground = [n for n in drawing if n.get("fill", "").startswith("#")]
                paint = parse_outline(backing.get("d"))
                self.assertTrue(paint.contains((12, 30)))
                self.assertEqual(paint.contains((45, 30)), covered)
                self.assertEqual(foreground.tag, "rect")


if __name__ == "__main__":
    unittest.main()
