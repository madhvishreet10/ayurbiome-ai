"""Offline OCR for rights-cleared scans. Candidates always require page review."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile

LANGS = {"sa": "san", "hi": "hin", "en": "eng", "auto": "san+hin+eng"}


def recognize(image, language="auto", models=None):
    args = ["tesseract", str(Path(image).resolve()), "stdout"]
    if models:
        args += ["--tessdata-dir", str(models)]
    args += ["-l", LANGS[language], "--psm", "6", "-c", "tessedit_create_tsv=1"]
    raw = subprocess.run(args, check=True, capture_output=True, timeout=90).stdout
    lines, scores = {}, []
    for word in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t", quoting=csv.QUOTE_NONE):
        if word["level"] != "5" or not word["text"].strip():
            continue
        line = tuple(word[k] for k in ("block_num", "par_num", "line_num"))
        lines.setdefault(line, []).append(word["text"])
        scores.append(float(word["conf"]))
    return dict(text="\n".join(" ".join(line) for line in lines.values()),
                confidence=round(sum(scores) / (100 * len(scores)), 4) if scores else 0,
                models=LANGS[language], status="OCR_REVIEW")


def pdf_page(path, number, language, models=None):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)/"page"
        subprocess.run(["pdftoppm", "-f", str(number), "-l", str(number), "-singlefile",
                        "-scale-to", "3200", "-png", str(Path(path).resolve()), str(base)],
                       check=True, capture_output=True, timeout=60)
        return dict(page=number, **recognize(base.with_suffix(".png"), language, models))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--language", choices=LANGS, default="auto")
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    if args.path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(args.path)
        if reader.is_encrypted or len(reader.pages) > 3000:
            parser.error("Encrypted or oversized PDF")
        for i in range(1, len(reader.pages)+1):
            print(json.dumps(pdf_page(args.path, i, args.language, args.models), ensure_ascii=False))
    else:
        print(json.dumps(recognize(args.path, args.language, args.models), ensure_ascii=False))
