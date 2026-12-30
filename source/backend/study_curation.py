"""Curator-only workflow. Verification records a human decision, not AI validation."""
import uuid
from study_assessment import DESIGNS, DIRECTIONS

FIELDS = ("document_id", "source_locator", "reviewer_id", "design", "population",
          "intervention", "comparator", "outcome", "timepoint", "direction", "limitations")

def create_draft(conn, payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected object")
    values = []
    for field in FIELDS:
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 2000:
            raise ValueError("Invalid field: " + field)
        values.append(value.strip())
    if values[3] not in DESIGNS or values[9] not in DIRECTIONS:
        raise ValueError("Invalid design or direction")
    outcome_id = str(uuid.uuid4())
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM library_document WHERE document_id=%s AND document_type='JOURNAL_ARTICLE' AND rights_status IN ('PUBLIC_DOMAIN','OPEN_ACCESS_REUSE_ALLOWED') AND processing_status IN ('EXTRACTED','INDEXED')", (values[0],))
        if not cur.fetchone():
            raise ValueError("Eligible extracted research article required")
        cur.execute("""INSERT INTO library_reviewed_study_outcome
            (outcome_id,document_id,source_locator,reviewer_id,design,population,intervention,comparator,outcome,timepoint,direction,limitations)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", [outcome_id]+values)
    return {"outcome_id": outcome_id, "review_status": "DRAFT"}

def review_draft(conn, outcome_id, reviewer_id, decision, attestation):
    if decision not in ("VERIFIED", "REJECTED") or attestation is not True:
        raise ValueError("Explicit review decision and attestation required")
    if not all(isinstance(x,str) and x.strip() and len(x)<=256 for x in (outcome_id, reviewer_id)):
        raise ValueError("Invalid review identifiers")
    with conn.cursor() as cur:
        cur.execute("""UPDATE library_reviewed_study_outcome s
            SET review_status=%s, reviewer_id=%s, reviewed_at=now()
            FROM library_document d WHERE s.document_id=d.document_id
            AND s.outcome_id=%s AND s.review_status='DRAFT'
            AND d.document_type='JOURNAL_ARTICLE'
            AND d.rights_status IN ('PUBLIC_DOMAIN','OPEN_ACCESS_REUSE_ALLOWED')
            AND d.processing_status IN ('EXTRACTED','INDEXED')
            RETURNING s.outcome_id""", (decision, reviewer_id, outcome_id))
        if not cur.fetchone():
            raise ValueError("Eligible draft not found")
    return {"outcome_id":outcome_id,"review_status":decision}
