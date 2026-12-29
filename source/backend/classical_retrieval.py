"""Initial curated-source lexical retrieval, not semantic or clinical validation."""
import os
import re
import unicodedata

ALIASES = {
 "vata": ["vāta","वात","vayu","vāyu"], "pitta":["pitta","पित्त"],
 "kapha":["kapha","कफ","śleṣman"], "agni":["agni","अग्नि","digestion","पाचन"],
 "dosha":["doṣa","दोष","dosha"], "jvara":["jvara","ज्वर","fever","बुखार"],
 "nidra":["nidrā","निद्रा","sleep","नींद"], "ahara":["āhāra","आहार","food","diet"],
 "rasayana":["rasāyana","रसायन","rejuvenation"], "ayurveda":["āyurveda","आयुर्वेद"],
 "dhatu":["dhātu","धातु"], "prameha":["prameha","प्रमेह"], "ojas":["ojas","ओज"],
}
STOP=set("what is the of in and explain tell me about how does are a an charaka samhita according to ka ki ke kya hai batao mein se".split())
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.lower()) if not unicodedata.combining(c)) if s.isascii() or not re.search(r"[\u0900-\u097f]",s) else s.lower()
def retrieve(question,limit=12):
    import psycopg
    q=question.lower()
    terms=[]
    for key, variants in ALIASES.items():
        if any(v in q or fold(v) in fold(q) for v in [key]+variants):
            terms.extend([key]+[v for v in variants if not re.search(r"[\u0900-\u097f]",v)])
    terms.extend(t for t in re.findall(r"[^\W_]+",q) if len(t)>=4 and t not in STOP)
    terms=list(dict.fromkeys(terms))[:20]
    locs=re.findall(r"\b(?:ca|su|ah)\.\d+\.\d+\.\d+[a-z]*",q)
    if not terms and not locs:return []
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"],connect_timeout=5) as conn:
        conn.execute("SET LOCAL statement_timeout='5s'")
        rows=conn.execute("""SELECT p.text_content,s.source_locator,d.title,d.source_url,d.licence_name,d.licence_url,d.rights_notes
        FROM library_passage p JOIN library_document d ON d.document_id=p.document_id
        JOIN library_section s ON s.section_id=p.section_id
        WHERE (d.document_id LIKE 'sarit-charaka-%%' OR d.document_id LIKE 'sarit-sushruta-%%' OR d.document_id LIKE 'sarit-hridaya-%%') AND d.processing_status='EXTRACTED'
        AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'""").fetchall()
    ranked=[]
    for t,loc,title,url,lic,licurl,credit in rows:
        norm=fold(t)
        score=sum(1 for term in set(map(fold,terms)) if term in norm)
        if any(loc.lower().startswith(x) for x in locs):score+=100
        if score:ranked.append((score,loc,t,title,url,lic,licurl,credit))
    ranked.sort(key=lambda r:-r[0])
    return [{"text":t,"source_identifier":loc,"source_file":title,"source_url":url,"licence":lic,"licence_url":licurl,"attribution":credit,"evidence_type":"CLASSICAL_STATEMENT","retrieval":"lexical"} for score,loc,t,title,url,lic,licurl,credit in ranked[:limit]]
