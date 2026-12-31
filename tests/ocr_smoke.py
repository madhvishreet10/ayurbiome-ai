"""Render synthetic image-only PDFs and check the local OCR binaries and models."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"source/backend"))
from multilingual_ocr import pdf_page

parser = argparse.ArgumentParser()
parser.add_argument("models", type=Path)
args = parser.parse_args()
with TemporaryDirectory() as temp:
    path = Path(temp)/"scan.pdf"
    for code, sample in [("sa","आयुर्वेदः शरीरस्य विज्ञानम्"), ("hi","मानव शरीर और स्वास्थ्य"),
                         ("en","Anatomy and physiology")]:
        image = Image.new("RGB", (1300,300), "white")
        font = ImageFont.truetype("DejaVuSans.ttf" if code == "en" else "NotoSansDevanagari-Regular.ttf",72)
        ImageDraw.Draw(image).text((40,60),sample,fill="black",font=font)
        image.save(path,resolution=150)
        page = pdf_page(path,1,code,args.models)
        assert page["status"] == "OCR_REVIEW" and page["page"] == 1
        assert page["text"].rstrip("\u200c") == sample, page
        print(code, page["confidence"], repr(page["text"]))
