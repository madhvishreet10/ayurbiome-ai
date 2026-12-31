"""Concept-expanded lexical retrieval; not embedding-based semantic search."""
import os
import re
import unicodedata
import math
from collections import Counter

ALIASES = {
 "vata": ["vāta","वात","vayu","vāyu","anila","अनिल","\u0027nila","pavana","पवन","वायु"], "pitta":["pitta","पित्त"],
 "kapha":["kapha","कफ","śleṣman"], "agni":["agni","अग्नि","digestion","पाचन"],
 "dosha":["doṣa","दोष","dosha"], "jvara":["jvara","ज्वर","fever","बुखार"],
 "nidra":["nidrā","निद्रा","sleep","नींद"], "ahara":["āhāra","आहार","food","diet"],
 "rasayana":["rasāyana","रसायन","rejuvenation"], "ayurveda":["āyurveda","आयुर्वेद"],
 "guna":["guṇa","गुण","properties","qualities"], "sthana":["sthāna","स्थान","location"], "karma":["karma","कर्म","functions"], "vriddhi":["vṛddhi","वृद्धि","increase"], "kshaya":["kṣaya","क्षय","depletion"],
 "mala":["malas","मल"], "dhatu":["dhātu","dhatus","धातु"], "prameha":["prameha","प्रमेह"], "ojas":["ojas","ओज"],
}
ALIASES.update({
 "prakriti":["prakṛti","प्रकृति","constitution","body type"],
 "vikriti":["vikṛti","विकृति","imbalance"],
 "ama":["āma","आम"], "srotas":["srotas","स्रोतस","channels"],
 "bala":["bala","बल","strength"], "vyadhi":["vyādhi","व्याधि","disease"],
 "nidana":["nidāna","निदान","etiology","causes"],
 "lakshana":["lakṣaṇa","लक्षण","symptoms","signs"],
 "chikitsa":["cikitsā","चिकित्सा","treatment","management"],
 "rasa":["rasa","रस","taste"], "virya":["vīrya","वीर्य","potency"],
 "vipaka":["vipāka","विपाक"], "panchakarma":["pañcakarma","पंचकर्म","पञ्चकर्म"],
 "basti":["basti","vasti","बस्ति","वस्ति"], "shotha":["śotha","शोथ","swelling"],
 "tvak":["tvak","tvac","त्वक्","skin","त्वचा"],
 "rakta":["rakta","रक्त","blood"], "medas":["medas","meda","मेद"],
 "anulomana":["anulomana","अनुलोमन"], "prana":["prāṇa","प्राण"],
 "udana":["udāna","उदान"], "samana":["samāna","समान"],
 "vyana":["vyāna","व्यान"], "apana":["apāna","अपान"],
})
STOP=set("what is the of in and explain tell me about how does are a an charaka samhita according to ka ki ke kya hai batao mein se".split())
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD",s.lower()) if not unicodedata.combining(c)) if s.isascii() or not re.search(r"[\u0900-\u097f]",s) else s.lower()
def concept_groups(question):
    q = fold(question)
    groups = []
    for key, variants in ALIASES.items():
        forms = {fold(v) for v in [key]+variants}
        if any((v in q if re.search(r"[\u0900-\u097f]",v) else re.search(r"(?<!\w)"+re.escape(v)+r"(?!\w)",q)) for v in forms):
            groups.append(forms)
    for word in re.findall(r"[^\W_]+",q):
        if len(word)>=4 and word not in STOP and not any(word in g for g in groups):
            groups.append({word})
    return groups[:16]

def _retrieve(question,limit=12):
    if not os.environ.get("LIBRARY_DATABASE_URL"):
        return []
    import psycopg
    q=question.lower()
    groups=concept_groups(question)
    locs=re.findall(r"\b(?:ca|su|ah)\.\d+\.\d+\.\d+[a-z]*",q)
    if not groups and not locs:return []
    patterns = sorted({"%"+v+"%" for g in groups for v in g if len(v)>=3})[:100]
    if any("guna" in g for g in groups):
        for concept, locator in (("vata","ah.1.1.011a"),("pitta","ah.1.1.011c"),("kapha","ah.1.1.012a")):
            if any(concept in g for g in groups):
                locs.append(locator)
    locator_patterns = [v+"%" for v in locs]
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"],connect_timeout=5) as conn:
        conn.execute("SET LOCAL statement_timeout='20s'")
        rows=conn.execute("""SELECT p.text_content,s.source_locator,d.title,d.source_url,d.licence_name,d.licence_url,d.rights_notes
        FROM library_passage p JOIN library_document d ON d.document_id=p.document_id
        JOIN library_section s ON s.section_id=p.section_id
        WHERE (d.document_id LIKE 'sarit-charaka-%%' OR d.document_id LIKE 'sarit-sushruta-%%' OR d.document_id LIKE 'sarit-hridaya-%%' OR d.document_id LIKE 'sarit-sangraha-%%' OR d.document_id LIKE 'sarit-bhela-%%' OR d.document_id LIKE 'sarit-chakradatta-%%') AND d.processing_status='EXTRACTED'
        AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'
        AND (lower(translate(p.text_content,'āīūṛṝḷṅñṭḍṇśṣḥṃṁ','aiurrlnntdnsshmm')) LIKE ANY(%s) OR lower(s.source_locator) LIKE ANY(%s))
        ORDER BY (lower(s.source_locator) LIKE ANY(%s)) DESC, s.source_locator LIMIT 2500""", (patterns,locator_patterns,locator_patterns)).fetchall()
    ranked=[]
    candidates=[]
    frequencies=Counter()
    for t,loc,title,url,lic,licurl,credit in rows:
        norm=fold(t)
        matched=[i for i,g in enumerate(groups) if any(v in norm for v in g)]
        frequencies.update(matched)
        exact=any((loc or "").lower().startswith(x) for x in locs)
        if matched or exact:
            candidates.append((matched,exact,loc or "",t,title,url,lic,licurl,credit))
    for matched,exact,loc,t,title,url,lic,licurl,credit in candidates:
        score=sum(1+math.log((len(rows)+1)/(frequencies[i]+1)) for i in matched)
        score*=1+len(matched)/max(1,len(groups))
        if exact:score+=1000
        ranked.append((score,loc,t,title,url,lic,licurl,credit))
    ranked.sort(key=lambda r:(-r[0],r[1]))
    comparative=any(x in q for x in ("compare","comparison","comparative","difference","तुलना","अंतर","acharya","आचार्य","brihat trayi","बृहत्"))
    if comparative:
        groups={}
        for row in ranked:
            groups.setdefault(row[3],[]).append(row)
        balanced=[]
        while len(balanced)<limit and any(groups.values()):
            for group in groups.values():
                if group and len(balanced)<limit:balanced.append(group.pop(0))
        ranked=balanced
    else:
        requested=[]
        for prefix,names in (("Ca.",("charaka","caraka","चरक")),("Su.",("sushruta","susruta","सुश्रुत")),("Ah.",("hridaya","hrdaya","हृदय","vagbhata","वाग्भट"))):
            if any(name in q for name in names):requested.append(prefix)
        if requested:ranked=[row for row in ranked if any(row[1].startswith(prefix) for prefix in requested)]
    return [{"text":t,"source_identifier":loc,"source_file":title,"source_url":url,"licence":lic,"licence_url":licurl,"attribution":credit,"evidence_type":"CLASSICAL_STATEMENT","retrieval":"concept_expanded_lexical"} for score,loc,t,title,url,lic,licurl,credit in ranked[:limit]]

def retrieve(question, limit=12):
    """Diversify results across requested academic facets in a single retrieval."""
    limit=max(1,min(int(limit),24))
    pool=_retrieve(question, min(24,limit*2))
    groups=concept_groups(question)
    if len(groups)<2 or not pool:
        return pool[:limit]
    # Preserve explicit locator and comparative ranking.
    q=question.lower()
    if re.search(r"\b(?:ca|su|ah)\.\d+",q) or any(x in q for x in ("compare","comparison","difference","तुलना","अंतर","acharya","आचार्य","brihat trayi","बृहत्")):
        return pool[:limit]
    selected=[]
    covered=set()
    remaining=list(enumerate(pool))
    if pool:
        selected.append(pool[0])
        covered.update(i for i,g in enumerate(groups) if any(v in fold(pool[0]["text"]) for v in g))
        remaining=remaining[1:]
    while remaining and len(selected)<limit:
        def priority(pair):
            rank,record=pair
            norm=fold(record["text"])
            matches={i for i,g in enumerate(groups) if any(v in norm for v in g)}
            return (len(matches-covered), -rank)
        best=max(remaining,key=priority)
        remaining.remove(best)
        record=best[1]
        norm=fold(record["text"])
        covered.update(i for i,g in enumerate(groups) if any(v in norm for v in g))
        selected.append(record)
    return selected
