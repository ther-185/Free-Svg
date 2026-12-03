"""Read text in a PNG and prepare editable labels and a text-free tracing copy."""
import argparse
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageFont

def recognize(rgb):
    from rapidocr import RapidOCR

    # This tool is provisioned alongside the persistent model directory.
    models = Path(__file__).resolve().parents[1] / "models"
    engine = RapidOCR(params={
        "Det.model_path": str(models / "PP-OCRv6_det_small.onnx"),
        "Cls.model_path": str(models / "ch_ppocr_mobile_v2.0_cls_mobile.onnx"),
        "Rec.model_path": str(models / "PP-OCRv6_rec_small.onnx"),
        "Global.model_root_dir": str(models),
        "Global.log_level": "warning",
        "EngineConfig.onnxruntime.intra_op_num_threads": min(4, os.cpu_count() or 1),
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
        "Global.max_side_len": 2600,
        "Det.limit_side_len": 2400, "Det.limit_type": "max",
    })
    scale = min(2.5, 2400 / max(rgb.shape[:2]))
    raster = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    result = engine(cv2.cvtColor(raster, cv2.COLOR_RGB2BGR), text_score=.45, box_thresh=.4)
    if result.boxes is None:
        return []
    return [(box / scale, str(content), float(score))
            for box, content, score in zip(result.boxes, result.txts, result.scores)]


@lru_cache(maxsize=8)
def measurement_font(cjk, bold):
    fontdir = Path(os.environ.get("WINDIR", "/")) / "Fonts"
    names = ([fontdir / ("msyhbd.ttc" if bold else "msyh.ttc"), "NotoSansCJK-Regular.ttc"] if cjk
             else [fontdir / ("arialbd.ttf" if bold else "arial.ttf"),
                   "Arial Bold.ttf" if bold else "Arial.ttf",
                   "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(str(name), 80)
        except OSError:
            continue
    return ImageFont.load_default(size=80)


def label_geometry(rgb, box, content):
    """Estimate glyph ink, baseline and point size in the OCR line's local axes."""
    box = np.asarray(box, dtype=np.float32)
    if box.shape != (4, 2) or not np.isfinite(box).all():
        raise ValueError("An OCR polygon must contain four finite coordinate pairs")
    direction = (box[1] - box[0] + box[2] - box[3]) / 2
    width = float(np.linalg.norm(direction))
    height = float((np.linalg.norm(box[3]-box[0]) + np.linalg.norm(box[2]-box[1])) / 2)
    if min(width, height) < 1:
        raise ValueError("Degenerate OCR polygon")
    angle = math.atan2(direction[1], direction[0])
    if abs(angle) < math.radians(3):
        angle = 0.
    axis = np.array([math.cos(angle), math.sin(angle)])
    down = np.array([-axis[1], axis[0]])
    origin = box.mean(axis=0) - axis*width/2 - down*height/2
    transform = np.column_stack((axis, down, origin))
    patch = cv2.warpAffine(rgb, transform, (max(2,round(width)), max(2,round(height))),
                           flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    gray = cv2.cvtColor(patch, cv2.COLOR_RGB2GRAY)
    size = max(3, int(height*.55) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size,size))
    dark = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
    light = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    border = np.concatenate((gray[0], gray[-1], gray[:,0], gray[:,-1]))
    bg = np.median(border)
    white = np.percentile(gray,92)-bg > bg-np.percentile(gray,8)
    contrast = light if white else dark
    peak = np.percentile(contrast,96)
    mask = (contrast > max(6, .16*peak)).astype("uint8")
    if width > 2*height:
        # Avoid inpainting long rules that touch the top/bottom of an OCR box.
        lines = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((1,max(5,int(1.8*height))),np.uint8))
        mask[lines!=0] = 0
    yy,xx = np.where(mask)
    if len(xx) < 2:
        raise ValueError(f"No visible letter strokes found for {content!r}")
    x,y,X,Y = xx.min(),yy.min(),xx.max()+1,yy.max()+1
    core = (mask!=0) & (contrast >= max(6, peak*.73))
    ink = np.median(patch[core if core.any() else mask!=0],axis=0).round().astype(int)
    cjk = any(0x3400 <= ord(c) <= 0x9fff for c in content)
    density = mask[y:Y,x:X].mean()
    bold = density > .33
    font = measurement_font(cjk, bold)
    l,t,r,b = font.getbbox(content,anchor="ls")
    fontsize = max(1., 80*((X-x)/max(1,r-l))**.80*((Y-y)/max(1,b-t))**.20)
    start = origin + axis*(x-l*fontsize/80) + down*(Y-b*fontsize/80)
    lo,hi = box.min(axis=0),box.max(axis=0)
    label = dict(content=content, coordinate_space="pixels", source_bbox=[*lo.tolist(),*(hi-lo).tolist()],
                 x=round(float(start[0]),3), y=round(float(start[1]),3), font_size=round(fontsize,3),
                 font_size_space="pixels", font_family="Microsoft YaHei" if cjk else "Arial",
                 font_weight="bold" if bold else "normal", fill="#%02x%02x%02x"%tuple(ink),
                 rotation=round(math.degrees(angle),2), paint_order=1000000)
    # Limit reprojection to this line's bounds rather than allocating a full image per word.
    l0,t0 = np.maximum(np.floor(lo).astype(int)-4, 0)
    r0,b0 = np.minimum(np.ceil(hi).astype(int)+5,rgb.shape[1::-1])
    if l0>=r0 or t0>=b0:
        raise ValueError("OCR polygon is outside the canvas")
    transform[:,2] -= (l0,t0)
    radius = max(1,min(4,round(height*.065)))
    expanded = cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,2*radius+1)))
    tile = cv2.warpAffine(expanded,transform,(r0-l0,b0-t0),flags=cv2.INTER_NEAREST)
    return label, (slice(t0,b0),slice(l0,r0)), tile


def prepare(source, output, reviewed=None):
    source,output = Path(source),Path(output)
    with Image.open(source) as im:
        if im.format != "PNG":
            raise ValueError("Expected a PNG for OCR")
        rgba = ImageOps.exif_transpose(im).convert("RGBA")
        background = Image.new("RGB",rgba.size,"white")
        background.paste(rgba,mask=rgba.getchannel("A"))
        rgb = np.asarray(background)
    canvas = {"width":rgba.width,"height":rgba.height}
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if reviewed:
        doc=json.loads(Path(reviewed).read_text(encoding="utf-8-sig"))
        if doc.get("source_canvas")!=canvas or doc.get("source_sha256")!=digest:
            raise ValueError("Reviewed OCR manifest belongs to a different source image")
        records = [(a["ocr_polygon"],a["content"],a["ocr_confidence"],a) for a in doc["text_elements"]]
    else:
        records = [(*row,None) for row in recognize(rgb)]
    mask=np.zeros(rgb.shape[:2],np.uint8)
    labels=[]
    skipped=[]
    for i,(box,content,score,review) in enumerate(records,1):
        if not content.strip():
            continue
        try:
            generated,region,tile = label_geometry(rgb,box,content)
        except ValueError as exc:
            if reviewed:
                raise
            skipped.append(dict(content=content,reason=str(exc),ocr_polygon=np.asarray(box).tolist()))
            continue
        label = dict(review) if review is not None else dict(generated, id=f"ocr-{i:03d}")
        if review is not None and review.get("refit"):
            label.update(generated)
            label.pop("refit",None)
        label.update(ocr_confidence=round(score,4),ocr_polygon=np.asarray(box).round(3).tolist())
        labels.append(label)
        mask[region] |= tile
    cleaned = np.array(rgba)
    if mask.any():
        cleaned[:,:,:3] = cv2.inpaint(cleaned[:,:,:3].copy(),mask,3,cv2.INPAINT_TELEA)
        if cleaned[:,:,3].min()<255:
            cleaned[:,:,3] = cv2.inpaint(cleaned[:,:,3].copy(),mask,3,cv2.INPAINT_TELEA)
    output.mkdir(parents=True,exist_ok=True)
    png,manifest = output/"text-free.png",output/"text-manifest.json"
    if source.resolve() in (png.resolve(),manifest.resolve()):
        raise ValueError("Choose an output directory separate from the source")
    with tempfile.TemporaryDirectory(dir=output) as work:
        work=Path(work)
        output_image = Image.fromarray(cleaned)
        if output_image.getchannel("A").getextrema() == (255,255):
            output_image = output_image.convert("RGB")
        output_image.save(work/png.name)
        doc=dict(schema_version="1.0",source_sha256=digest,source_canvas=canvas,text_elements=labels,
                 skipped_detections=skipped)
        (work/manifest.name).write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
        os.replace(work/png.name,png)
        os.replace(work/manifest.name,manifest)
    return png,manifest,len(labels)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-image",required=True,type=Path)
    p.add_argument("--output-dir",required=True,type=Path)
    p.add_argument("--reviewed-manifest",type=Path)
    args=p.parse_args()
    png,manifest,count=prepare(args.input_image,args.output_dir,args.reviewed_manifest)
    print(json.dumps({"cleaned_png":str(png.resolve()),"text_manifest":str(manifest.resolve()),"labels":count}))
