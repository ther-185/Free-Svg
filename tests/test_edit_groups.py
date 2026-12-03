import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import prepare_geometry_cache as geometry
from cull_hidden_geometry import signature

NS = {"p":"http://schemas.openxmlformats.org/presentationml/2006/main",
      "a":"http://schemas.openxmlformats.org/drawingml/2006/main"}
RECT = '<path d="M3 5H12V15H3Z"/>'
SCENE = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 50">'
         '<rect width="80" height="50" fill="white"/>'
         '<g fill="#824650" data-free-svg-faces="2">'+RECT+
         '<g fill="#22777a" data-free-svg-faces="2" transform="translate(15 0)">'+RECT+
         '<path d="M13 5H17V15H13Z"/></g></g>'
         '<g fill="#824650" data-free-svg-faces="2" transform="translate(35 0)">'+RECT+
         '<path d="M13 5H17V15H13Z"/></g>'
         '<path data-free-svg-faces="2" fill="#657398" d="M1 32h6v4h-6Z M14 30h5v3h-5Z"/></svg>')


class EditGroups(unittest.TestCase):
    def test_ordered_native_tree_and_editable_freeforms_survive_normal_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);src=work/"named.svg";src.write_text(SCENE,encoding="utf8")
            subprocess.run([sys.executable,str(SCRIPTS/"run_from_svg.py"),"--input-svg",str(src),
                            "--output-root",str(work),"--job-name","figure1"],check=True,capture_output=True)
            with ZipFile(work/"figure1/figure1.pptx") as z:
                tree=ET.fromstring(z.read("ppt/slides/slide1.xml")).find(".//p:spTree",NS)
                self.assertFalse(any(n.startswith("ppt/media/") for n in z.namelist()))
            shapes=[x.tag.split("}")[-1] for x in tree if x.tag.split("}")[-1] in ("sp","grpSp")]
            self.assertEqual(shapes,["sp","grpSp","grpSp","sp"])
            groups=tree.findall("p:grpSp",NS)
            self.assertEqual(len(groups[0].findall("p:sp",NS)),1)
            self.assertEqual(len(groups[0].findall("p:grpSp/p:sp",NS)),2)
            self.assertEqual(len(groups[1].findall("p:sp",NS)),2)
            for g in tree.findall(".//p:grpSp",NS):
                x=g.find("p:grpSpPr/a:xfrm",NS)
                self.assertEqual(x.find("a:off",NS).attrib,x.find("a:chOff",NS).attrib)
                self.assertEqual(x.find("a:ext",NS).attrib,x.find("a:chExt",NS).attrib)
            ids=[x.get("id") for x in tree.findall(".//p:cNvPr",NS)]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertEqual([x.get("val") for x in groups[0].findall(".//p:grpSpPr/a:solidFill/a:srgbClr",NS)],
                             ["824650","22777A"])
            self.assertEqual(len(groups[0].findall(".//p:spPr/a:grpFill",NS)),3)

    def test_same_count_is_not_group_identity_for_duplicate_culling(self):
        r=ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">'
                        + ('<g data-free-svg-faces="2" fill="#232949">'+RECT+'</g>')*2 + '</svg>')
        a,b=geometry.collect_atoms(r)
        self.assertNotEqual(signature(a),signature(b))

    def test_unused_old_cache_must_be_reconstructed(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);src=work/"in.svg";src.write_text(SCENE,encoding="utf8")
            out=work/"cache";args=src,out,"fixture",20,50,320,2200
            cache,state=geometry.prepare(*args)
            for atom in cache["atoms"]:atom.pop("edit_groups",None)
            cache.pop("edit_groups",None);cache["schema_version"]=3;cache["native_fill_revision"]=2
            geometry.write_json_atomic(out/"geometry-cache.json",cache)
            state["schema_version"]=3;state["cache_sha256"]=geometry.sha256_file(out/"geometry-cache.json")
            geometry.write_json_atomic(out/"drawing-state.json",state)
            updated,_=geometry.prepare(*args)
            self.assertTrue(any(a.get("edit_groups") for a in updated["atoms"]))

    def test_opacity_belongs_to_group_once_and_children_keep_their_ink(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);src=work/"opacity.svg"
            src.write_text(SCENE.replace('fill="#824650" data-free-svg-faces','opacity=".5" fill="#824650" data-free-svg-faces',1))
            subprocess.run([sys.executable,str(SCRIPTS/"run_from_svg.py"),"--input-svg",str(src),"--output-root",temp,
                            "--job-name","figure1"],check=True,capture_output=True)
            with ZipFile(work/"figure1/figure1.pptx") as deck:
                first=ET.fromstring(deck.read("ppt/slides/slide1.xml")).find(".//p:spTree/p:grpSp",NS)
            self.assertIsNotNone(first.find("p:grpSpPr/a:effectDag/a:alphaModFix[@amt='50000']",NS))
            self.assertFalse(first.findall(".//p:spPr/a:solidFill/a:srgbClr/a:alpha",NS))

    def test_drawingml_represents_group_fill_and_explicit_child_override(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);src=work/"ink.svg"
            src.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 60">'
                '<g data-free-svg-faces="2" fill="#22775a">'+RECT+
                '<path fill="#881133" d="M20 4h8v5h-8Z"/></g></svg>',encoding="utf8")
            subprocess.run([sys.executable,str(SCRIPTS/"run_from_svg.py"),"--input-svg",str(src),
                            "--output-root",temp,"--job-name","figure1"],check=True,capture_output=True)
            with ZipFile(work/"figure1/figure1.pptx") as z:
                g=ET.fromstring(z.read("ppt/slides/slide1.xml")).find(".//p:spTree/p:grpSp",NS)
            self.assertIsNotNone(g.find("p:grpSpPr/a:solidFill/a:srgbClr[@val='22775A']",NS))
            first,second=g.findall("p:sp",NS)
            self.assertIsNotNone(first.find("p:spPr/a:grpFill",NS))
            self.assertIsNotNone(second.find("p:spPr/a:solidFill/a:srgbClr[@val='881133']",NS))

if __name__ == "__main__":
    unittest.main()
