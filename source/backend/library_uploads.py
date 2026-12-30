"""Private PDF upload service for AyurBiome.

Files are uploaded directly from the browser to a private S3-compatible bucket
using short-lived presigned PUT URLs. PostgreSQL stores the upload manifest.
"""
import hashlib
import hmac
import json
import os
import re
import uuid
import threading

_INGEST_LOCK = threading.Lock()
from urllib.parse import urlparse

MAX_UPLOAD_BYTES = 100 * 1024 * 1024
ALLOWED_TYPES = {"application/pdf"}

def _json(handler, payload, status=200):
    handler.send_json(payload, status)

def _config():
    required = [
        "LIBRARY_ADMIN_TOKEN", "LIBRARY_DATABASE_URL", "LIBRARY_S3_BUCKET",
        "LIBRARY_S3_ACCESS_KEY_ID", "LIBRARY_S3_SECRET_ACCESS_KEY",
    ]
    missing = [key for key in required if not os.environ.get(key)]
    if not os.environ.get("LIBRARY_S3_ENDPOINT_URL"):
        missing.append("LIBRARY_S3_ENDPOINT_URL")
    if missing:
        raise RuntimeError("Private library is not configured. Missing: " + ", ".join(missing))
    return True

def _authorized(handler):
    expected = os.environ.get("LIBRARY_ADMIN_TOKEN", "")
    supplied = handler.headers.get("Authorization", "")
    if not expected or not supplied.startswith("Bearer "):
        return False
    return hmac.compare_digest(supplied[7:].strip(), expected)

def _db():
    import psycopg
    conn = psycopg.connect(os.environ["LIBRARY_DATABASE_URL"], connect_timeout=8)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS library_upload (
          upload_id UUID PRIMARY KEY,
          original_filename TEXT NOT NULL,
          title TEXT NOT NULL,
          document_type TEXT NOT NULL CHECK (document_type IN (
            'CLASSICAL_TEXT','COMMENTARY','TEXTBOOK','THESIS','DISSERTATION',
            'JOURNAL_ARTICLE','REVIEW','CLINICAL_TRIAL','PHARMACOPOEIA',
            'FORMULARY','MONOGRAPH','GOVERNMENT_REPORT','DATASET','OTHER'
          )),
          language_code TEXT NOT NULL DEFAULT 'und',
          content_type TEXT NOT NULL CHECK (content_type = 'application/pdf'),
          file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 104857600),
          sha256 CHAR(64) NOT NULL UNIQUE,
          object_key TEXT NOT NULL UNIQUE,
          status TEXT NOT NULL DEFAULT 'AWAITING_UPLOAD'
            CHECK (status IN ('AWAITING_UPLOAD','STORED_PRIVATE','FAILED')),
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          stored_at TIMESTAMPTZ
        )
    """)
    conn.commit()
    return conn

def _s3():
    import boto3
    from botocore.config import Config
    return boto3.client(
        "s3",
        endpoint_url=os.environ["LIBRARY_S3_ENDPOINT_URL"],
        aws_access_key_id=os.environ["LIBRARY_S3_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["LIBRARY_S3_SECRET_ACCESS_KEY"],
        region_name=os.environ.get("LIBRARY_S3_REGION", "auto"),
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, request_checksum_calculation="when_required", response_checksum_validation="when_required"),
    )

def dispatch(handler, method, path):
    """Handle /api/library/*; return True when the path belongs to this module."""
    if not path.startswith("/api/library/"):
        return False
    if method == "OPTIONS":
        return True
    if not _authorized(handler):
        _json(handler, {"error": "Administrator authentication required."}, 401)
        return True
    try:
        _config()
        if method == "POST" and path in ("/api/library/study-draft", "/api/library/study-review"):
            from study_curation import create_draft, review_draft
            try:
                length = int(handler.headers.get("Content-Length", "0"))
                if not 0 < length <= 32768:
                    raise ValueError("Invalid body size")
                body = json.loads(handler.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("Expected object")
                with _db() as conn:
                    if path.endswith("study-draft"):
                        result = create_draft(conn, body)
                    else:
                        result = review_draft(conn, body.get("outcome_id"), body.get("reviewer_id"),
                                              body.get("decision"), body.get("attestation"))
                _json(handler, result)
            except (ValueError, TypeError):
                _json(handler, {"error": "Invalid curation request or ineligible source."}, 400)
            return True
        if method == "GET" and path == "/api/library/verify-publication":
            from urllib.parse import urlparse, parse_qs
            from publication_verification import verify_publication
            params = parse_qs(urlparse(handler.path).query)
            doi = params.get("doi", [""])[0]
            pmid = params.get("pmid", [""])[0]
            if len(doi) > 512 or len(pmid) > 16:
                _json(handler, {"error": "Invalid identifier length"}, 400)
                return True
            _json(handler, verify_publication(doi, pmid))
            return True
        if method == "GET" and path == "/api/library/reviewed-studies":
            from urllib.parse import urlparse, parse_qs
            from reviewed_study_store import reviewed_study_report
            ids = parse_qs(urlparse(handler.path).query).get("document_id", [])
            try:
                with _db() as conn:
                    report = reviewed_study_report(conn, ids)
                _json(handler, report)
            except ValueError:
                _json(handler, {"error": "Invalid document identifiers."}, 400)
            return True
        if method == "POST" and path == "/api/library/import-europe-pmc":
            from import_europe_pmc_metadata import ingest
            if not _INGEST_LOCK.acquire(blocking=False):
                _json(handler, {"error":"Another ingestion is running."},409)
                return True
            try:
                _json(handler,ingest())
            except Exception as exc:
                print("Europe PMC import failed:",type(exc).__name__,flush=True)
                _json(handler,{"error":"Research import failed: "+type(exc).__name__},503)
            finally:
                _INGEST_LOCK.release()
            return True
        if method == "POST" and path == "/api/library/import-ayurvedadipika":
            _json(handler,{"error":"Edition on hold pending licence clarification."},409)
            return True
        if method == "POST" and path in ("/api/library/import-sangraha","/api/library/import-bhela","/api/library/import-chakradatta","/api/library/import-rasarnava","/api/library/import-rasayana","/api/library/import-rasaratna","/api/library/import-rasahridaya","/api/library/import-ayurvedadipika"):
            from import_sarit_catalog import ingest
            if not _INGEST_LOCK.acquire(blocking=False):
                _json(handler, {"error":"Another ingestion is running."},409)
                return True
            try:
                try:
                    _json(handler,ingest(path.rsplit("-",1)[1]))
                except Exception as exc:
                    print("Classical import failed:",path,type(exc).__name__,flush=True)
                    _json(handler,{"error":"Classical import failed: "+type(exc).__name__},503)
            finally:
                _INGEST_LOCK.release()
            return True
        if method == "POST" and path in ("/api/library/import-charaka","/api/library/import-sushruta","/api/library/import-hridaya"):
            if path.endswith("hridaya"):
                from import_sarit_hridaya import ingest
            elif path.endswith("sushruta"):
                from import_sarit_sushruta import ingest
            else:
                from import_sarit_charaka import ingest
            if not _INGEST_LOCK.acquire(blocking=False):
                _json(handler, {"error":"Another ingestion is running."},409)
                return True
            try:
                result = ingest()
                _json(handler,result)
            finally:
                _INGEST_LOCK.release()
            return True
        if method == "GET" and path == "/api/library/status":
            with _db() as conn:
                row = conn.execute(
                    "SELECT COUNT(*) FILTER (WHERE status='STORED_PRIVATE'), "
                    "COUNT(*) FILTER (WHERE status='AWAITING_UPLOAD'), "
                    "COUNT(*) FILTER (WHERE status='FAILED') FROM library_upload"
                ).fetchone()
            _json(handler, {"ok": True, "stored": row[0], "awaiting_upload": row[1], "failed": row[2]})
            return True
        if method == "GET" and path == "/api/library/documents":
            with _db() as conn:
                rows = conn.execute(
                    "SELECT upload_id, original_filename, title, document_type, language_code, "
                    "file_size_bytes, sha256, status, created_at "
                    "FROM library_upload ORDER BY created_at DESC LIMIT 200"
                ).fetchall()
            _json(handler, {"documents": [
                {"upload_id": str(r[0]), "filename": r[1], "title": r[2], "document_type": r[3],
                 "language": r[4], "size_bytes": r[5], "sha256": r[6], "status": r[7],
                 "created_at": r[8].isoformat() if r[8] else None} for r in rows
            ]})
            return True
        if method == "GET" and path == "/api/library/ingestion-status":
            with _db() as conn:
                rows = conn.execute(
                    "SELECT u.upload_id,u.title,d.processing_status,"
                    "(SELECT count(*) FROM library_passage p WHERE p.document_id=d.document_id) "
                    "FROM library_upload u LEFT JOIN library_document d ON d.document_id=u.upload_id::text "
                    "WHERE u.status='STORED_PRIVATE' ORDER BY u.created_at DESC LIMIT 200"
                ).fetchall()
            _json(handler, {"documents":[{"upload_id":str(r[0]),"title":r[1],
                "status":r[2] or "NOT_PROCESSED","passages":r[3]} for r in rows]})
            return True
        if method == "POST" and path == "/api/library/process":
            import threading
            from library_ingestion import ingest, ALLOWED_RIGHTS
            length = int(handler.headers.get("Content-Length", "0"))
            if not 0 < length <= 10000:
                _json(handler, {"error":"Invalid request size."},400); return True
            body = json.loads(handler.rfile.read(length))
            upload_id = str(uuid.UUID(str(body.get("upload_id",""))))
            rights = body.get("rights")
            notes = str(body.get("rights_notes","")).strip()
            if rights not in ALLOWED_RIGHTS or not notes or len(notes)>4000:
                _json(handler, {"error":"Documented reuse rights are required."},400); return True
            with _db() as conn:
                row = conn.execute("SELECT status FROM library_upload WHERE upload_id=%s",(upload_id,)).fetchone()
            if not row or row[0] != "STORED_PRIVATE":
                _json(handler, {"error":"Verified upload required."},409); return True
            if not _INGEST_LOCK.acquire(blocking=False):
                _json(handler, {"error":"Another extraction is running. Try again later."},409); return True
            def run():
                try:
                    ingest(upload_id,rights,notes)
                except Exception as exc:
                    print("Library extraction failed:",type(exc).__name__,flush=True)
                finally:
                    _INGEST_LOCK.release()
            try:
                threading.Thread(target=run,daemon=True).start()
            except Exception:
                _INGEST_LOCK.release()
                raise
            _json(handler, {"accepted":True,"message":"Extraction started; refresh status to check results."},202)
            return True
        if method == "POST" and path == "/api/library/upload-url":
            length = int(handler.headers.get("Content-Length", "0"))
            if length < 1 or length > 20000:
                _json(handler, {"error": "Invalid request size."}, 400); return True
            body = json.loads(handler.rfile.read(length).decode("utf-8"))
            filename = str(body.get("filename", "")).strip()
            title = str(body.get("title", "")).strip()[:500]
            doc_type = str(body.get("document_type", "OTHER")).upper()
            language = str(body.get("language_code", "und")).strip()[:20]
            content_type = str(body.get("content_type", "")).lower()
            size = int(body.get("size_bytes", 0))
            sha256 = str(body.get("sha256", "")).lower()
            allowed_types = {"CLASSICAL_TEXT","COMMENTARY","TEXTBOOK","THESIS","DISSERTATION",
                "JOURNAL_ARTICLE","REVIEW","CLINICAL_TRIAL","PHARMACOPOEIA","FORMULARY",
                "MONOGRAPH","GOVERNMENT_REPORT","DATASET","OTHER"}
            if not filename.lower().endswith(".pdf") or content_type not in ALLOWED_TYPES:
                _json(handler, {"error": "Only PDF files are accepted."}, 400); return True
            if not title or doc_type not in allowed_types or size < 1 or size > MAX_UPLOAD_BYTES:
                _json(handler, {"error": "Provide a title, valid document type and PDF up to 100 MB."}, 400); return True
            if not re.fullmatch(r"[a-f0-9]{64}", sha256):
                _json(handler, {"error": "A valid SHA-256 checksum is required."}, 400); return True
            upload_id = str(uuid.uuid4())
            object_key = "private/library/" + upload_id + ".pdf"
            with _db() as conn:
                inserted = conn.execute(
                    "INSERT INTO library_upload "
                    "(upload_id, original_filename, title, document_type, language_code, "
                    "content_type, file_size_bytes, sha256, object_key, status) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'AWAITING_UPLOAD') "
                    "ON CONFLICT (sha256) DO NOTHING RETURNING upload_id",
                    (upload_id, filename[:500], title, doc_type, language, content_type,
                     size, sha256, object_key)
                ).fetchone()
                if not inserted:
                    existing = conn.execute(
                        "SELECT upload_id, object_key, status, file_size_bytes FROM library_upload WHERE sha256=%s",
                        (sha256,)
                    ).fetchone()
                    if not existing or existing[2] == "STORED_PRIVATE" or existing[3] != size:
                        _json(handler, {"error": "PDF already stored or registration conflicts."}, 409)
                        return True
                    upload_id, object_key = str(existing[0]), existing[1]
                    conn.execute(
                        "UPDATE library_upload SET status='AWAITING_UPLOAD' WHERE upload_id=%s AND status!='STORED_PRIVATE'",
                        (upload_id,)
                    )
            url = _s3().generate_presigned_url(
                "put_object",
                Params={"Bucket": os.environ["LIBRARY_S3_BUCKET"], "Key": object_key,
                        "ContentType": content_type, "Metadata": {"sha256": sha256}},
                ExpiresIn=900,
                HttpMethod="PUT",
            )
            _json(handler, {"upload_id": upload_id, "upload_url": url,
                "required_headers": {"Content-Type": content_type, "x-amz-meta-sha256": sha256},
                "expires_in_seconds": 900})
            return True
        if method == "POST" and path == "/api/library/complete":
            length = int(handler.headers.get("Content-Length", "0"))
            if length < 1 or length > 5000:
                _json(handler, {"error": "Invalid request."}, 400); return True
            body = json.loads(handler.rfile.read(length).decode("utf-8"))
            upload_id = str(body.get("upload_id", ""))
            with _db() as conn:
                row = conn.execute(
                    "SELECT object_key, file_size_bytes, sha256 FROM library_upload WHERE upload_id=%s",
                    (upload_id,)
                ).fetchone()
                if not row:
                    _json(handler, {"error": "Upload record not found."}, 404); return True
                head = _s3().head_object(Bucket=os.environ["LIBRARY_S3_BUCKET"], Key=row[0])
                metadata = head.get("Metadata", {})
                if int(head.get("ContentLength", -1)) != row[1] or metadata.get("sha256") != row[2]:
                    conn.execute("UPDATE library_upload SET status='FAILED' WHERE upload_id=%s", (upload_id,))
                    _json(handler, {"error": "Uploaded file size or checksum metadata did not match."}, 422); return True
                # Verify the actual object bytes, not only client-supplied metadata.
                response = _s3().get_object(Bucket=os.environ["LIBRARY_S3_BUCKET"], Key=row[0])
                digest = hashlib.sha256()
                for chunk in iter(lambda: response["Body"].read(1024 * 1024), b""):
                    digest.update(chunk)
                if digest.hexdigest() != row[2]:
                    conn.execute("UPDATE library_upload SET status='FAILED' WHERE upload_id=%s", (upload_id,))
                    _json(handler, {"error": "The stored PDF checksum does not match the original file."}, 422); return True
                conn.execute(
                    "UPDATE library_upload SET status='STORED_PRIVATE', stored_at=NOW() WHERE upload_id=%s",
                    (upload_id,)
                )
            _json(handler, {"ok": True, "upload_id": upload_id, "status": "STORED_PRIVATE",
                "message": "PDF verified in private object storage. Text extraction is the next pipeline stage."})
            return True
        _json(handler, {"error": "Unknown library endpoint."}, 404)
        return True
    except Exception as exc:
        message = str(exc)
        if "NoSuchKey" in message or "404" in message:
            _json(handler, {"error": "The PDF has not reached private storage yet. Upload it, then retry verification."}, 409)
        else:
            _json(handler, {"error": "Library request failed.", "detail": message[:500]}, 503)
        return True
