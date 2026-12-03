"""Editable geometry for Free-Svg texture masks, canvas clips and SVG fill rules."""
from collections import defaultdict
import math
import re
import xml.etree.ElementTree as ET

import pathops
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.svgLib.path import parse_path


def tag(node):
    return node.tag.rsplit("}", 1)[-1]


def path_text(path):
    pen = SVGPathPen(None, ntos=lambda x: format(x, ".6f").rstrip("0").rstrip(".") or "0")
    path.draw(pen)
    return pen.getCommands()


def boolean(left, right, operation):
    try:
        return pathops.op(left, right, operation)
    except pathops.PathOpsError:
        # A common offset can exhaust Skia's single-precision intersection solver.
        l, t, r, b = left.bounds
        u, v, w, h = right.bounds
        x = (max(l, u) + min(r, w)) / 2
        y = (max(t, v) + min(b, h)) / 2
        a = left.transform(1, 0, 0, 1, -x, -y)
        b = right.transform(1, 0, 0, 1, -x, -y)
        try:
            result = pathops.op(a, b, operation)
        except pathops.PathOpsError:
            result = pathops.op(pathops.simplify(a), pathops.simplify(b), operation)
        return result.transform(1, 0, 0, 1, x, y)


def union(paths):
    if len(paths) == 1:
        return paths[0]
    builder = pathops.OpBuilder()
    for path in paths:
        builder.add(path, pathops.PathOp.UNION)
    return builder.resolve()


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class PatchIndex:
    """Bucket mask patches spatially; preserve their painter's order in queries."""
    def __init__(self, patches, canvas):
        self.patches = patches
        self.cells = defaultdict(list)
        self.step = max(8., max(canvas[2:]) / 32)
        for index, (path, _) in enumerate(patches):
            for cell in self.buckets(path.bounds):
                self.cells[cell].append(index)

    def buckets(self, box):
        l, t, r, b = [math.floor(v / self.step) for v in box]
        for y in range(t, b + 1):
            for x in range(l, r + 1):
                yield x, y

    def query(self, box):
        hits = {i for cell in self.buckets(box) for i in self.cells.get(cell, ())}
        return [i for i in sorted(hits) if overlaps(self.patches[i][0].bounds, box)]


def source_path(node, api):
    p = pathops.Path()
    parse_path(api.element_path_data(node), p.getPen())
    if node.get("fill-rule") == "evenodd":
        p.fillType = pathops.FillType.EVEN_ODD
    return p


def stroke_outline(path, style, transform):
    non_scaling = style.get("vector-effect") == "non-scaling-stroke"
    p = path.transform(*transform) if non_scaling else pathops.Path(path)
    dash = style.get("stroke-dasharray", "none")
    dash = [] if dash == "none" else [float(v) for v in re.split(r"[\s,]+", dash.strip())]
    if len(dash) % 2:
        dash *= 2
    caps = {"round": pathops.LineCap.ROUND_CAP, "square": pathops.LineCap.SQUARE_CAP, "butt": pathops.LineCap.BUTT_CAP}
    joins = {"round": pathops.LineJoin.ROUND_JOIN, "bevel": pathops.LineJoin.BEVEL_JOIN, "miter": pathops.LineJoin.MITER_JOIN}
    p.stroke(float(style.get("stroke-width", 1)), caps[style.get("stroke-linecap", "butt")],
             joins[style.get("stroke-linejoin", "miter")], float(style.get("stroke-miterlimit", 4)),
             dash or None, float(style.get("stroke-dashoffset", 0)))
    p.convertConicsToQuads(.005)
    return p if non_scaling else p.transform(*transform)


def solid_path(node, geometry, color, opacity=1):
    result = ET.Element(node.tag.rsplit("}", 1)[0] + "}path" if "}" in node.tag else "path",
                        d=path_text(geometry), fill=color, stroke="none")
    if opacity != 1:
        result.set("fill-opacity", str(opacity))
    return result


def full_canvas(box, canvas):
    x, y, w, h = canvas
    return all(abs(a-b) <= max(1e-5, abs(b)*1e-8) for a, b in zip(box, (x, y, x+w, y+h)))


def expand_canvas_clips(root, canvas, api):
    """Apply rectangular user-space clips in the clipped element's coordinate system."""
    parents = {n: p for p in root.iter() for n in p}
    clips = {}
    for clip in [n for n in root.iter() if tag(n) == "clipPath"]:
        if (len(clip) != 1 or clip.get("clipPathUnits", "userSpaceOnUse") != "userSpaceOnUse"
                or tag(clip[0]) not in ("path", "rect")):
            raise ValueError("Unsupported clip geometry")
        p = source_path(clip[0], api)
        tm = api.parse_transform(clip.get("transform")).transform(api.parse_transform(clip[0].get("transform")))
        p = p.transform(*tm)
        x, y, r, b = p.bounds
        if (not p.isConvex or abs(p.area - (r-x)*(b-y)) > max(1e-6, p.area*1e-9)):
            raise ValueError("Expected a rectangular canvas clip")
        clips["url(#" + clip.get("id", "") + ")"] = p
        parents[clip].remove(clip)
    if not clips:
        return

    def visit(parent, world, inherited, active):
        result = []
        for node in parent:
            name = tag(node)
            tm = world.transform(api.parse_transform(node.get("transform")))
            local = api.local_presentation(node)
            style = dict(inherited)
            style.update({k: v for k, v in local.items() if k in api.INHERITED_PRESENTATION and v != "inherit"})
            bounds_clip = active
            reference = node.attrib.pop("clip-path", None)
            if reference:
                if reference not in clips:
                    raise ValueError("Unresolved clip-path")
                own = clips[reference].transform(*tm)
                if (not full_canvas(own.bounds, canvas) or not own.isConvex
                        or abs(own.area-canvas[2]*canvas[3]) > max(.001, own.area*1e-8)):
                    raise ValueError("Only a rectangular full-canvas clip is supported")
                bounds_clip = own if active is None else boolean(own, active, pathops.PathOp.INTERSECTION)
            if name in api.CONTAINERS:
                visit(node, tm, style, bounds_clip)
            elif bounds_clip is not None and name in api.ALLOWED_ATOMS:
                if name == "text":
                    raise ValueError("Clipped live text requires explicit preparation")
                p = source_path(node, api)
                p.fillType = pathops.FillType.EVEN_ODD if style.get("fill-rule") == "evenodd" else pathops.FillType.WINDING
                fills = []
                if style.get("fill", "black") != "none":
                    fills.append((p.transform(*tm), style.get("fill", "black"), "fill-opacity"))
                if style.get("stroke", "none") != "none":
                    fills.append((stroke_outline(p, style, tm), style["stroke"], "stroke-opacity"))
                l, t, r, b = bounds_clip.bounds
                if any(not (l <= g.bounds[0] and t <= g.bounds[1] and r >= g.bounds[2] and b >= g.bounds[3])
                       for g, _, _ in fills):
                    if len(fills) > 1 and api.opacity_value(local.get("opacity")) < 1:
                        raise ValueError("Clipped fill plus stroke with element opacity needs isolated compositing")
                    source_id = node.get("id")
                    for g, color, alpha_key in fills:
                        piece = boolean(g, bounds_clip, pathops.PathOp.INTERSECTION)
                        if len(piece):
                            # The replacement is inserted under the same parent, which may itself be transformed.
                            leaf = solid_path(node, piece.transform(*world.inverse()), color,
                                              api.opacity_value(style.get(alpha_key))*api.opacity_value(local.get("opacity")))
                            leaf.set("fill-rule", "nonzero")
                            if local.get("display") == "none" or style.get("visibility") in ("hidden", "collapse"):
                                leaf.set("display", "none")
                            if source_id:
                                leaf.set("id", source_id)
                                source_id = None
                            result.append(leaf)
                    continue
            result.append(node)
        parent[:] = result

    visit(root, api.parse_transform(root.get("transform")),
          {**api.DEFAULT_PRESENTATION, **api.local_presentation(root)}, None)


def expand_texture_mask(root, canvas, api):
    """Partition a flat drawing by opaque grayscale mask paints. Each band remains an isolated group."""
    ref = root.get("mask")
    if not ref:
        return {}
    masks = [m for m in root.iter() if tag(m) == "mask" and ref == "url(#" + m.get("id", "") + ")"]
    if len(masks) != 1:
        raise ValueError("Unresolved root mask")
    mask = masks[0]
    if (not len(mask) or tag(mask[0]) != "rect" or mask.get("maskUnits") != "userSpaceOnUse"
            or mask.get("maskContentUnits", "userSpaceOnUse") != "userSpaceOnUse"
            or set(mask.attrib) - {"id", "x", "y", "width", "height", "maskUnits","maskContentUnits"}
            or root.get("transform") or not full_canvas(
                (float(mask.get("x", 0)), float(mask.get("y", 0)),
                 float(mask.get("x", 0))+float(mask.get("width", 0)), float(mask.get("y", 0))+float(mask.get("height", 0))), canvas)):
        raise ValueError("Unsupported mask; expected full-canvas solid grayscale paints")
    patches = []
    for n in mask:
        if (tag(n) not in ("rect", "path") or set(n.attrib) - {"x","y","width","height","d","fill","fill-rule","transform","id"}
                or not re.fullmatch(r"#([0-9a-fA-F]{2})\1\1", n.get("fill", ""))):
            raise ValueError("Mask needs solid grayscale vector paints")
        patches.append((source_path(n, api).transform(*api.parse_transform(n.get("transform"))), int(n.get("fill")[1:3],16)))
    base, base_shade = patches.pop(0)
    if not full_canvas(base.bounds, canvas) or abs(base.area-canvas[2]*canvas[3]) > max(.001, base.area*1e-7):
        raise ValueError("Mask background must cover the canvas")
    # Later mask paints replace earlier ones. Disjoint bands preserve nested overrides
    # and let all source paints in a given band composite before that band's opacity.
    index = PatchIndex(patches, canvas)
    visible = []
    for i, (p, shade) in enumerate(patches):
        if shade == base_shade:
            continue
        above = [patches[j][0] for j in index.query(p.bounds) if j > i]
        if above:
            p = boolean(p, union(above), pathops.PathOp.DIFFERENCE)
        if len(p):
            visible.append((p, shade))
    index = PatchIndex(visible, canvas)
    bands = {base_shade: []}
    for n in list(root):
        if tag(n) in ("defs", "desc", "title", "metadata"):
            continue
        if (tag(n) not in {"path","rect","ellipse","circle","line","polygon","polyline"}
                or set(n.attrib) - {"d","x","y","width","height","rx","ry","cx","cy","r","x1","x2","y1","y2","points",
                                     "fill","stroke","stroke-width","stroke-linecap","stroke-linejoin","stroke-miterlimit",
                                     "opacity","fill-opacity","stroke-opacity","fill-rule","vector-effect","id","transform"}):
            raise ValueError("This masked artwork needs explicit vector preparation")
        style = {**api.DEFAULT_PRESENTATION, **api.local_presentation(root), **n.attrib}
        paints = [key for key in ("fill","stroke") if style.get(key,"none") != "none"]
        if len(paints)!=1 or not re.fullmatch(r"#[0-9A-Fa-f]{6}",style[paints[0]]):
            raise ValueError("Masked artwork needs one solid paint per shape")
        ink = paints[0]
        path = source_path(n, api)
        tm = api.parse_transform(n.get("transform"))
        geometry = stroke_outline(path, style, tm) if ink == "stroke" else path.transform(*tm)
        l, t, r, b = geometry.bounds
        x, y, width, height = canvas
        crosses_canvas = not (x <= l and y <= t and r <= x+width and b <= y+height)
        if crosses_canvas:
            geometry = boolean(geometry, base, pathops.PathOp.INTERSECTION)
            if not len(geometry):
                continue
        alpha = api.opacity_value(n.get("opacity")) * api.opacity_value(style.get(ink+"-opacity"))
        hits = defaultdict(list)
        for i in index.query(geometry.bounds):
            patch, shade = visible[i]
            hit = boolean(geometry, patch, pathops.PathOp.INTERSECTION)
            if len(hit):
                hits[shade].append(hit)
        if not hits:
            bands[base_shade].append(solid_path(n, geometry, style[ink], alpha) if crosses_canvas else n)
            continue
        grouped = {shade:union(pieces) for shade,pieces in hits.items()}
        rest = boolean(geometry, union(list(grouped.values())), pathops.PathOp.DIFFERENCE)
        if len(rest):
            grouped[base_shade] = rest
        for shade, piece in grouped.items():
            if shade:
                bands.setdefault(shade, []).append(solid_path(n, piece, style[ink], alpha))
    for parent in root.iter():
        if mask in list(parent):
            parent.remove(mask)
            break
    retained = [n for n in root if tag(n) in ("defs","desc","title","metadata")]
    root[:] = retained
    root.attrib.pop("mask")
    opacity = api.opacity_value(root.attrib.pop("opacity", None))
    groups = {}
    for shade,nodes in bands.items():
        if not nodes or not shade:
            continue
        group = ET.SubElement(root, "g")
        group.extend(nodes)
        groups[group] = [len(groups), opacity*shade/255]
    return groups


def native_groups(root, canvas, api):
    expand_canvas_clips(root, canvas, api)
    if root.get("mask"):
        return expand_texture_mask(root, canvas, api)
    opacity = api.opacity_value(root.get("opacity"))
    if 0 < opacity < 1:
        root.attrib.pop("opacity", None)
        return {root: [0, opacity]}
    return {}
