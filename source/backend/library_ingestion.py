"""Rights-gated, page-level ingestion of verified private PDF uploads.

Run in a trusted backend environment with existing library credentials.
Opt-in OCR candidates remain in OCR_REQUIRED documents for manual review.
"""
import argparse
import hashlib
import json
import tempfile
import uuid

from library_uploads import _db, _s3, _config
import os

ALLOWED_RIGHTS = ("PUBLIC_DOMAIN", "OPEN_ACCESS_REUSE_ALLOWED")


def ingest(upload_id, rights, rights_notes, ocr_models=None):
    from pypdf import PdfReader
    if rights not in ALLOWED_RIGHTS or not rights_notes.strip():
        raise ValueError("Documented reuse rights are required before extraction.")
    _config()
    job_id = str(uuid.uuid4())
    with _db() as conn:
        row = conn.execute(
            "SELECT title, document_type, language_code, object_key, sha256, file_size_bytes "
            "FROM library_upload WHERE upload_id=%s AND status='STORED_PRIVATE'",
            (upload_id,)
        ).fetchone()
        if not row:
            raise ValueError("Verified upload not found.")
        conn.execute(
            "INSERT INTO library_ingestion_job(job_id,job_type,status,query_json,started_at) "
            "VALUES (%s,'EXTRACT_TEXT','RUNNING',%s,NOW()::text)",
            (job_id, json.dumps({"upload_id": upload_id}))
        )
    title, kind, lang, key, sha, size = row
    doc_id = str(upload_id)
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            response = _s3().get_object(Bucket=os.environ["LIBRARY_S3_BUCKET"], Key=key)
            digest = hashlib.sha256()
            total = 0
            try:
                for chunk in iter(lambda: response["Body"].read(1024 * 1024), b""):
                    total += len(chunk)
                    if total > size:
                        raise ValueError("Object exceeds registered size.")
                    digest.update(chunk)
                    f.write(chunk)
            finally:
                response["Body"].close()
            if total != size or digest.hexdigest() != sha:
                raise ValueError("Object checksum mismatch.")
            f.flush()
            f.seek(0)
            reader = PdfReader(f)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDF requires manual review.")
            if len(reader.pages) > 3000:
                raise ValueError("PDF exceeds initial worker page limit.")
            with _db() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (doc_id,))
                existing = conn.execute(
                    "SELECT document_id FROM library_document WHERE canonical_sha256=%s", (sha,)
                ).fetchone()
                if existing:
                    raise ValueError("Document already ingested; use a reviewed reprocessing workflow.")
                conn.execute(
                    "INSERT INTO library_document(document_id,title,document_type,language_codes,"
                    "rights_status,rights_notes,processing_status,canonical_sha256) "
                    "VALUES (%s,%s,%s,%s,%s,%s,'QUEUED',%s)",
                    (doc_id,title,kind,lang,rights,rights_notes,sha)
                )
                conn.execute(
                    "INSERT INTO library_asset(asset_id,document_id,asset_role,object_store_key,"
                    "media_type,file_size_bytes,sha256,page_count) VALUES (%s,%s,'ORIGINAL',%s,"
                    "'application/pdf',%s,%s,%s)",
                    (str(uuid.uuid4()),doc_id,key,size,sha,len(reader.pages))
                )
                count = 0
                ocr_pages = []
                for page_no, page in enumerate(reader.pages, 1):
                    txt = (page.extract_text() or "").replace(chr(0), "").strip()
                    if len(txt) < 40:
                        ocr_pages.append(page_no)
                    section_id = str(uuid.uuid4())
                    conn.execute(
                        "INSERT INTO library_section(section_id,document_id,section_type,sequence_number,"
                        "page_start,page_end,source_locator,language_code) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (section_id,doc_id,"OCR_REVIEW" if len(txt)<40 else "PAGE",page_no,page_no,page_no,
                         "PDF page "+str(page_no),lang)
                    )
                    method, confidence = "TEXT_LAYER", None
                    if len(txt) < 40:
                        if not ocr_models:
                            continue
                        from multilingual_ocr import pdf_page, LANGS
                        code = (lang or "").split("-")[0]
                        candidate = pdf_page(f.name, page_no, code if code in LANGS else "auto", ocr_models)
                        txt, confidence = candidate["text"], candidate["confidence"]
                        method = "OCR_REVIEW"
                        if not txt:
                            continue
                    for offset in range(0,len(txt),2000):
                        passage = txt[offset:offset+2000]
                        count += 1
                        conn.execute(
                            "INSERT INTO library_passage(passage_id,document_id,section_id,passage_number,"
                            "page_number,text_content,language_code,extraction_method,extraction_confidence,content_sha256) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                            (str(uuid.uuid4()),doc_id,section_id,count,page_no,passage,lang,method,confidence,
                             hashlib.sha256(passage.encode()).hexdigest())
                        )
                status = "OCR_REQUIRED" if ocr_pages else "EXTRACTED"
                conn.execute("UPDATE library_document SET processing_status=%s,updated_at=NOW() WHERE document_id=%s",
                             (status,doc_id))
                conn.execute(
                    "UPDATE library_ingestion_job SET status=%s,processed_count=%s,skipped_count=%s,"
                    "discovered_count=%s,finished_at=NOW()::text WHERE job_id=%s",
                    ("PARTIAL" if ocr_pages else "SUCCEEDED",len(reader.pages)-len(ocr_pages),
                     len(ocr_pages),len(reader.pages),job_id)
                )
                return {"document_id":doc_id,"status":status,"passages":count,"ocr_review_pages":ocr_pages}
    except Exception as exc:
        with _db() as conn:
            conn.execute("UPDATE library_ingestion_job SET status='FAILED',error_summary=%s,"
                         "finished_at=NOW()::text WHERE job_id=%s",(type(exc).__name__,job_id))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upload_id", type=lambda x: str(uuid.UUID(x)))
    parser.add_argument("--rights", required=True, choices=ALLOWED_RIGHTS)
    parser.add_argument("--rights-notes", required=True)
    parser.add_argument("--ocr-models", help="Local Tesseract model directory for scan review")
    args = parser.parse_args()
    print(json.dumps(ingest(args.upload_id,args.rights,args.rights_notes,args.ocr_models)))
