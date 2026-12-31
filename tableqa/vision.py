"""Optional local rasterization, PDF text and optical recognition."""

import cv2 as cv
import numpy as np
import pymupdf as pdf
from PIL import Image, ImageOps

from .archive import require, write
from .workbooks import sha256_file


def render(f, rotate=False):
    if f.suffix == ".pdf":
        with pdf.open(f) as doc:
            for page in doc:
                pix = page.get_pixmap(matrix=pdf.Matrix(2.5, 2.5), colorspace=pdf.csRGB)
                im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                words = []
                for *box, t, block, line, n in page.get_text("words", sort=True):
                    rect = pdf.Rect(*box) * page.rotation_matrix * pdf.Matrix(2.5, 2.5)
                    if rotate:
                        rect = pdf.Rect(
                            im.height - rect.y1, rect.x0, im.height - rect.y0, rect.x1
                        )
                    words.append([*map(round, rect), t, 1.0])
                if rotate:
                    im = im.transpose(Image.Transpose.ROTATE_270)
                yield im, words
    else:
        with Image.open(f) as src:
            a = ImageOps.exif_transpose(src).convert("RGBA")
            im = Image.new("RGB", a.size, "white")
            im.paste(a, mask=a.getchannel("A"))
            yield im, []


def geometry(im):
    gray = cv.cvtColor(im, cv.COLOR_RGB2GRAY)
    bw = cv.adaptiveThreshold(
        gray, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY_INV, 21, 9
    )
    lines = []
    for axis, length in enumerate(im.shape[1::-1]):
        k = max(18, length // 18)
        kernel = cv.getStructuringElement(cv.MORPH_RECT, (k, 1) if not axis else (1, k))
        mask = cv.morphologyEx(bw, cv.MORPH_OPEN, kernel)
        lines.append(
            [
                list(map(int, r[:4]))
                for r in cv.connectedComponentsWithStats(mask)[2][1:]
                if r[3 - axis] < k
            ]
        )
    return lines


def scan(raw, out, ocr=False):
    """Rasterize original files. OCR is opt-in and uses the local model."""
    out.mkdir(parents=True, exist_ok=True)
    require((raw / "files").is_dir(), "缺少原始 files 目录")
    cv.setNumThreads(2)
    model = None
    if ocr:
        from rapidocr_onnxruntime import RapidOCR

        model = RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)
    manifest = {}
    for f in sorted((raw / "files").iterdir()):
        if not f.is_file() or f.suffix.lower() not in (
            ".pdf",
            ".jpg",
            ".png",
            ".jpeg",
            ".webp",
        ):
            continue
        digest = sha256_file(f)
        # Presentation orientation only, never used to predict an answer.
        rotated = f.name in ("063.pdf", "071.pdf", "072.pdf", "073.pdf")
        for no, (image, words) in enumerate(render(f, rotated), 1):
            key = f"{f.name}-{no}"
            path = out / (key + ".png")
            image.save(path)
            rgb = np.array(image)
            tokens = []
            if model is not None:
                scale = min(1.8, 1800 / max(image.size))
                result, _ = model(
                    cv.resize(
                        rgb[:, :, ::-1],
                        None,
                        fx=scale,
                        fy=scale,
                        interpolation=cv.INTER_CUBIC,
                    ),
                    text_score=0.35,
                )
                for box, text, prob in result or []:
                    pts = np.array(box) / scale
                    tokens.append(
                        [
                            *map(round, pts.min(0)),
                            *map(round, pts.max(0)),
                            text,
                            float(prob),
                        ]
                    )
            meta = dict(
                source=f.name,
                page=no,
                source_hash=digest,
                png_hash=sha256_file(path),
                size=image.size,
                pdf=words,
                ocr=tokens,
                lines=geometry(rgb),
                rotate=rotated,
            )
            write(out / (key + ".json"), meta)
            manifest[key] = meta["png_hash"]
    require(manifest, "没有可处理的图片或 PDF")
    write(out / "index.json", manifest)
    return len(manifest)
