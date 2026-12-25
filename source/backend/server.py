#!/usr/bin/env python3
"""
AyurBiom Labs — Zero-Dependency Local Server (Python 3 stdlib + SQLite3)
Serves the AyurBiom Advisor web application (index.html) and full-corpus SQLite REST API.

Usage:
  1. python3 backend/build_imppat_db.py          # Build SQLite DB from the 7 IMPPAT 3.0 TSVs
  2. python3 backend/export_advisor_corpus.py    # Rebuild index.html from SQLite DB
  3. python3 backend/server.py                   # Start server at http://localhost:8000
"""

import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("IMPPAT_DB_PATH", os.path.join(ROOT_DIR, "backend", "imppat_botanical_science.sqlite"))
INDEX_PATH = os.path.join(ROOT_DIR, "index.html")
PORT = int(os.environ.get("PORT", "8000"))

def query_db(sql, params=()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()

class AyurBiomHandler(BaseHTTPRequestHandler):
    def send_json(self, payload, code=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            if not os.path.exists(INDEX_PATH):
                self.send_json({"error": "index.html not found"}, 404)
                return
            data = open(INDEX_PATH, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if not os.path.exists(DB_PATH):
            self.send_json({"error": "SQLite DB not found. Run backend/build_imppat_db.py first."}, 503)
            return

        if path == "/api/stats":
            self.send_json({"qc_metrics": query_db("SELECT check_category, check_name, metric_value, status FROM qc_audit_metric")})
        elif path == "/api/plants":
            q = (qs.get("q", [""])[0]).strip()
            limit = min(int(qs.get("limit", ["50"])[0]), 250)
            rows = query_db(
                "SELECT plant_id, scientific_name, has_imppat_plant_id, taxonomy_status FROM plant WHERE scientific_name LIKE ? OR plant_id LIKE ? ORDER BY scientific_name LIMIT ?",
                (f"%{q}%", f"%{q}%", limit)
            )
            self.send_json({"count": len(rows), "plants": rows})
        elif path == "/api/phytochemicals":
            q = (qs.get("q", [""])[0]).strip()
            limit = min(int(qs.get("limit", ["50"])[0]), 250)
            rows = query_db(
                """SELECT ce.inchikey, ce.standardised_name, ce.molecular_formula, ce.approx_mw_da,
                          ipa.imppat_phyid, ipa.pubchem_cid, ipa.chembl_id
                   FROM chemical_entity ce
                   JOIN imppat_phytochemical_alias ipa ON ipa.inchikey = ce.inchikey
                   WHERE ce.standardised_name LIKE ? OR ce.inchikey LIKE ? OR ipa.imppat_phyid LIKE ?
                   GROUP BY ce.inchikey LIMIT ?""",
                (f"%{q}%", f"%{q}%", f"%{q}%", limit)
            )
            self.send_json({"count": len(rows), "phytochemicals": rows})
        elif path == "/api/photoaging":
            gene = (qs.get("gene", [""])[0]).strip().upper()
            org = (qs.get("organism", [""])[0]).strip()
            clauses = ["mt.hgnc_symbol IN ('MMP1','MMP2','MMP9','ELANE','NFE2L2')"]
            params = []
            if gene:
                clauses.append("mt.hgnc_symbol = ?")
                params.append(gene)
            if org:
                clauses.append("br.target_organism_norm = ?")
                params.append(org)
            rows = query_db(f"""
                SELECT mt.hgnc_symbol, ce.standardised_name, ce.inchikey, ce.approx_mw_da,
                       br.target_organism_norm, br.uniprot_id_raw, br.source_raw,
                       bm.endpoint_type, bm.raw_value_string, bm.is_censored, bm.is_molar_unit, bm.value_nm_standardized
                FROM bioactivity_measurement bm
                JOIN bioactivity_record br ON br.bio_record_id = bm.bio_record_id
                JOIN molecular_target mt ON mt.target_id = br.mapped_target_id
                JOIN chemical_entity ce ON ce.inchikey = br.inchikey
                WHERE {' AND '.join(clauses)}
                ORDER BY (bm.value_nm_standardized IS NULL), bm.value_nm_standardized ASC
            """, tuple(params))
            self.send_json({"count": len(rows), "measurements": rows})
        else:
            self.send_json({"error": "Endpoint not found"}, 404)

if __name__ == "__main__":
    print(f"AyurBiom Advisor running at http://localhost:{PORT}")
    HTTPServer(("0.0.0.0", PORT), AyurBiomHandler).serve_forever()
