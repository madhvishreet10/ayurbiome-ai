"""Read-only access to reviewed outcomes; no automatic promotion of metadata."""
from study_assessment import assess_studies

def reviewed_study_report(conn, document_ids):
    ids = list(dict.fromkeys(document_ids))
    if not ids:
        return assess_studies([])
    if len(ids) > 50 or any(not isinstance(x, str) or not x or len(x) > 256 for x in ids):
        raise ValueError("Expected up to 50 document identifiers")
    with conn.cursor() as cur:
        cur.execute("""
            SELECT s.document_id AS study_id, s.source_locator, s.reviewer_id,
                   s.review_status, s.design, s.population, s.intervention,
                   s.comparator, s.outcome, s.timepoint, s.direction, s.limitations
            FROM library_reviewed_study_outcome s
            JOIN library_document d ON d.document_id = s.document_id
            WHERE s.document_id = ANY(%s)
              AND s.review_status = 'VERIFIED'
              AND d.rights_status IN ('PUBLIC_DOMAIN','OPEN_ACCESS_REUSE_ALLOWED')
              AND d.processing_status IN ('EXTRACTED','INDEXED')
            ORDER BY s.document_id, s.outcome_id
            LIMIT 501
        """, (ids,))
        columns = [c[0] for c in cur.description]
        records = [dict(zip(columns, row)) for row in cur.fetchall()]
    report = assess_studies(records[:500])
    report["truncated"] = len(records) > 500
    return report
