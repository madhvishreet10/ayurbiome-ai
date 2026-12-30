"""Bounded hybrid search for reviewed classical editions."""

import os
import re
import unicodedata
import math
from collections import Counter

ALIASES = {
    "vata": [
        "vāta",
        "वात",
        "vayu",
        "vāyu",
        "anila",
        "अनिल",
        "\u0027nila",
        "pavana",
        "पवन",
        "वायु",
    ],
    "pitta": ["pitta", "पित्त"],
    "kapha": ["kapha", "कफ", "śleṣman"],
    "agni": ["agni", "अग्नि", "digestion", "पाचन"],
    "dosha": ["doṣa", "दोष", "dosha"],
    "jvara": ["jvara", "ज्वर", "fever", "बुखार"],
    "nidra": ["nidrā", "निद्रा", "sleep", "नींद"],
    "ahara": ["āhāra", "आहार", "food", "diet"],
    "rasayana": ["rasāyana", "रसायन", "rejuvenation"],
    "ayurveda": ["āyurveda", "आयुर्वेद"],
    "guna": ["guṇa", "गुण", "properties", "qualities"],
    "sthana": ["sthāna", "स्थान", "location"],
    "karma": ["karma", "कर्म", "functions"],
    "vriddhi": ["vṛddhi", "वृद्धि", "increase"],
    "kshaya": ["kṣaya", "क्षय", "depletion"],
    "dhatu": ["dhātu", "धातु"],
    "prameha": ["prameha", "प्रमेह"],
    "ojas": ["ojas", "ओज"],
}
ALIASES.update(
    {
        "prakriti": ["prakṛti", "प्रकृति", "constitution", "body type"],
        "vikriti": ["vikṛti", "विकृति", "imbalance"],
        "ama": ["āma", "आम"],
        "srotas": ["srotas", "स्रोतस", "channels"],
        "bala": ["bala", "बल", "strength"],
        "vyadhi": ["vyādhi", "व्याधि", "disease"],
        "nidana": ["nidāna", "निदान", "etiology", "causes"],
        "lakshana": ["lakṣaṇa", "लक्षण", "symptoms", "signs"],
        "chikitsa": ["cikitsā", "चिकित्सा", "treatment", "management"],
        "rasa": ["rasa", "रस", "taste"],
        "virya": ["vīrya", "वीर्य", "potency"],
        "vipaka": ["vipāka", "विपाक"],
        "panchakarma": ["pañcakarma", "पंचकर्म", "पञ्चकर्म"],
        "basti": ["basti", "vasti", "बस्ति", "वस्ति"],
        "shotha": ["śotha", "शोथ", "swelling"],
        "tvak": ["tvak", "tvac", "त्वक्", "skin", "त्वचा"],
        "rakta": ["rakta", "रक्त", "blood"],
        "medas": ["medas", "meda", "मेद"],
        "anulomana": ["anulomana", "अनुलोमन"],
        "prana": ["prāṇa", "प्राण"],
        "udana": ["udāna", "उदान"],
        "samana": ["samāna", "समान"],
        "vyana": ["vyāna", "व्यान"],
        "apana": ["apāna", "अपान"],
    }
)
ALIASES.update(
    {
        "mala": ["mala", "malas", "मल", "wastes", "excreta"],
        "mutra": ["urine", "मूत्र"],
        "sveda": ["sweat", "स्वेद"],
        "asthi": ["bone", "bones", "अस्थि"],
        "mamsa": ["muscle", "मांस"],
        "ruksha": ["ruksa", "dry", "dryness", "रूक्ष"],
        "shita": ["sita", "cold", "शीत"],
        "laghu": ["lightness", "लघु"],
    }
)
ALIASES["dhatu"] += ["dhatus", "dhatav", "tissues"]
ALIASES["guna"] += ["gun", "gunas", "gunah", "gunaah", "attributes", "characteristics"]
ALIASES["kapha"] += ["shleshma", "slesma", "श्लेष्म"]
ALIASES["vata"] += ["vat", "vatah", "vaat"]
ALIASES["pitta"] += ["pitt", "pittam"]
ALIASES["kapha"] += ["kaph", "kaphah"]
ALIASES["dosha"] += ["doshas", "dosah", "doshaah"]
ALIASES["vipaka"] += ["vipak", "vipako"]
ALIASES["virya"] += ["veerya"]
ALIASES.update(
    {
        "manas": ["mind", "mental", "मन", "manaso"],
        "abhyanga": ["abhyaṅga", "abhyang", "massage", "अभ्यंग", "अभ्यङ्ग"],
        "nitya": ["daily", "every day", "प्रतिदिन", "रोज"],
        "dvividha": ["two", "dual", "द्विविध", "dvi-dha", "dvidha", "dvau"],
        "trividha": [
            "three",
            "teen",
            "तीन",
            "त्रिविध",
            "tri-dha",
            "tridha",
            "trayo",
            "trayah",
        ],
        "pariksha": ["pariksa", "examination", "परीक्षा", "examine"],
        "rogin": ["rogi", "patient", "रोगी"],
        "shodhana": ["sodhana", "purification", "शोधन"],
        "shamana": ["śamana", "palliation", "शमन"],
        "brahma": ["brahme", "ब्रह्म", "ब्राह्म"],
        "muhurta": ["muhurt", "मुहूर्त"],
    }
)
# Nominative sandhi in connected Sanskrit verse (e.g. prāṇo, vyāno).
for wind in ("prana", "udana", "samana", "vyana", "apana"):
    ALIASES[wind].append(wind[:-1] + "o")
ALIASES["agni"] += ["'gni", "’gni"]
ALIASES["medas"] += ["medo"]
ALIASES["vyadhi"] += ["roga", "रोग", "rogah", "illness"]
ALIASES["vikriti"] += ["vaisamya", "vaishamya", "वैषम्य"]
ALIASES["kapha"] += ["slesmano"]
ALIASES.update(
    {
        "vyayama": ["exercise", "व्यायाम", "vyayam"],
        "ati": ["excess", "excessive", "अति", "ati-"],
        "vishesha": ["special", "principal", "विशेष", "visesa", "visesata"],
        "tikta": ["bitter", "तिक्त"],
        "nasha": ["loss", "नाश", "nasa-"],
        "shiras": ["head", "शिर", "sirah", "siro-"],
        "gaurava": ["heaviness", "गौरव"],
        "hrid": ["heart", "hrdi", "हृदयम्"],
        "gati": ["movement", "motion", "गति"],
        "bheda": [
            "classification",
            "classify",
            "classifies",
            "distinguish",
            "types",
            "bhed",
            "भेद",
            "प्रकार",
            "vidha",
            "vidho",
        ],
    }
)
FACETS = {
    "guna",
    "bheda",
    "karma",
    "sthana",
    "lakshana",
    "nidana",
    "chikitsa",
    "vriddhi",
    "kshaya",
}
RELATED = {
    "mala": {"mutra", "sveda"},
    "dhatu": {"rakta", "asthi", "mamsa", "medas"},
    "dosha": {"vata", "pitta", "kapha"},
    "guna": {"ruksha", "shita", "laghu"},
}
STOP = set(
    "what which with this that their these explain about according compare difference between tell properties mentioned name hain batao bataye kaun charaka caraka samhita sushruta susruta hridaya ashtanga sutrasthana give original passage authentic source references chapter verse locator where available".split()
)
LOC = re.compile(
    r"\b(?:(?:ca|su|ah|bs)\.\d+|as\.[a-z]+)\.\d+\.\d+[a-z]*(?:\.\d+[a-z0-9]*)?\b"
)
BOOKS = {
    "charaka": ("charaka", "caraka", "चरक"),
    "sushruta": ("sushruta", "susruta", "सुश्रुत"),
    "hridaya": ("hridaya", "hrdaya", "हृदय", "vagbhata", "वाग्भट"),
}


def fold(s):
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", s.lower()))


FORMS = {k: {fold(v) for v in [k] + values} for k, values in ALIASES.items()}


def concepts(q):
    words = set(re.findall("[a-z]+", q))
    if "दो" in q.split():
        words.add("two")
    words.update(w[:-3] for w in list(words) if w.endswith("sya"))
    keys = {
        key
        for key, forms in FORMS.items()
        if forms & words or any(v in q for v in forms if not v.isascii() or " " in v)
    }
    if "rogin" in keys and "रोग" not in q.split():
        keys.discard("vyadhi")
    if "vata" in keys and "samana" in keys:
        keys.discard("shamana")
    if "shamana" in words:
        keys.discard("samana")
    return keys


def contextualize(question, prior):
    q = fold(question)
    keys = concepts(q)
    if not prior or LOC.search(q) or len(q.split()) > 12:
        return question
    old = concepts(fold(prior[-1]))
    if keys and keys <= FACETS:
        return question + " " + " ".join(sorted(old - FACETS))
    if (
        keys
        and not keys & FACETS
        and re.search(r"^(and |aur |और|what about |how about )", q)
    ):
        return question + " " + " ".join(sorted(old & FACETS))
    if not keys and re.search(
        r"^(its |their |more|continue|इस|उस|inka |iske |elaborate)", q
    ):
        return question + " " + prior[-1][:300]
    return question


def approved(q):
    import import_sarit_charaka as ca
    import import_sarit_hridaya as ah
    import import_sarit_sushruta as su
    from import_sarit_catalog import SOURCES

    editions = {
        k: (m.DOC, m.SOURCE, "3.0")
        for k, m in (("charaka", ca), ("sushruta", su), ("hridaya", ah))
    }
    for k in ("sangraha", "bhela", "chakradatta"):
        filename, blob, _, _, version, _ = SOURCES[k]
        editions[k] = (
            "sarit-" + k + "-" + blob,
            "https://github.com/sarit/SARIT-corpus/blob/master/" + filename,
            version,
        )
    names_by_edition = {
        **BOOKS,
        "sangraha": ("sangraha", "samgraha", "संग्रह", "सङ्ग्रह"),
        "bhela": ("bhela", "भेल"),
        "chakradatta": ("chakradatta", "cakradatta", "चक्रदत्त"),
    }
    requested = {
        k for k, names in names_by_edition.items() if any(n in q for n in names)
    }
    return [
        (
            doc,
            url,
            "CC BY-SA " + v,
            "https://creativecommons.org/licenses/by-sa/" + v + "/",
        )
        for k, (doc, url, v) in editions.items()
        if not requested or k in requested
    ]


FIELDS = """SELECT p.passage_id,p.text_content,s.source_locator,d.title,d.source_url,
 d.licence_name,d.licence_url,d.rights_notes,d.document_id FROM library_passage p
 JOIN library_section s ON s.section_id=p.section_id
 JOIN library_document d ON d.document_id=p.document_id"""


# Keep the indexed predicate on the driving relation before metadata joins.
def lexical_arm(group):
    predicate = " OR ".join(LEX + " LIKE %s" for _ in group)
    relation = "(SELECT * FROM library_passage p WHERE " + predicate + " OFFSET 0) p"
    return "(" + FIELDS.replace("library_passage p", relation) + POLICY + " LIMIT 32)"


POLICY = """ JOIN unnest(%s::text[],%s::text[],%s::text[],%s::text[])
 AS allowed(document_id,source_url,licence_name,licence_url)
 ON (d.document_id,d.source_url,d.licence_name,d.licence_url)=
 (allowed.document_id,allowed.source_url,allowed.licence_name,allowed.licence_url)
 WHERE d.document_type='CLASSICAL_TEXT' AND d.publisher='SARIT'
 AND d.processing_status='EXTRACTED' AND d.rights_status='OPEN_ACCESS_REUSE_ALLOWED'
 AND d.access_scope='PRIVATE' AND length(trim(d.rights_notes))>0
 AND s.document_id=p.document_id AND length(trim(s.source_locator))>0 AND p.extraction_method='TEI_XML'"""
LEX = "lower(translate(p.text_content,'āīūṛṝḷṅñṭḍṇśṣḥṃṁ','aiurrlnntdnsshmm'))"
VECTOR = " JOIN classical_vector v ON v.passage_id=p.passage_id AND v.content_hash=md5(p.text_content)"


def allow_params(q):
    return [list(column) for column in zip(*approved(q))]


def dimensions(text):
    # Sanskrit inflection and compounds often attach directly to the stem.
    norm = fold(text)
    return {
        k
        for k, forms in FORMS.items()
        if any(
            f in norm
            for f in forms
            if len(f) >= 3 and f not in {"vat", "gun", "pitt", "kaph"}
        )
    }


def index_vectors(conn):
    with conn.cursor(name="reviewed_passages") as stream:
        # Force one indexed section lookup per passage even before ANALYZE.
        scan = FIELDS.replace(
            "JOIN library_section s ON s.section_id=p.section_id",
            "JOIN LATERAL (SELECT document_id,source_locator FROM library_section "
            "WHERE section_id=p.section_id OFFSET 0) s ON true",
        )
        stream.execute(scan + POLICY, allow_params(""))
        while batch := stream.fetchmany(500):
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO classical_vector VALUES (%s,%s,md5(%s))
                    ON CONFLICT(passage_id) DO UPDATE SET dimensions=excluded.dimensions,
                    content_hash=excluded.content_hash WHERE
                    (classical_vector.dimensions,classical_vector.content_hash)
                    IS DISTINCT FROM (excluded.dimensions,excluded.content_hash)""",
                    [(pid, sorted(dimensions(t)), t) for pid, t, *_ in batch],
                )


def anchors(q, keys):
    explicit = LOC.findall(q)[:6]
    if explicit:
        # Hridaya pads verse numbers to three digits, including user-entered 1.1.8.
        return [
            re.sub(r"^(ah[.]\d+[.]\d+[.])(\d+)", lambda m: m[1] + m[2].zfill(3), v)
            for v in explicit
        ]
    result = []
    if "guna" in keys:
        for key, suffix in zip(("vata", "pitta", "kapha"), ("011a", "011c", "012a")):
            if key in keys:
                result.append("ah.1.1." + suffix)
    if "dhatu" in keys and re.search("sapta|सप्त|seven|सात", q):
        result.append("ah.1.1.013a")
    if "mala" in keys and re.search("1[.]13|१[.]१३|three|traya|तीन", q):
        result.append("ah.1.1.013c")
    return result


def probes(q, keys):
    known = set().union(*(FORMS[k] for k in keys))
    extra = [
        w for w in re.findall("[a-z]{4,}", LOC.sub("", q)) if w not in STOP | known
    ]
    groups = [
        sorted(
            {
                f
                for f in FORMS[k]
                if f.isascii()
                and len(f) >= 3
                and f not in {"vat", "gun", "pitt", "kaph"}
            },
            key=lambda f: (f != k, len(f), f),
        )[:6]
        for k in sorted(keys, key=lambda k: (k in FACETS, k))
    ]
    return (groups + [[w] for w in dict.fromkeys(extra)])[:8]


def cosine(keys, doc):
    weights = {k: 0.45 for key in keys for k in RELATED.get(key, ())}
    weights.update(dict.fromkeys(keys, 1.0))
    norm = math.sqrt(sum(x * x for x in weights.values()) * len(doc))
    return sum(weights.get(k, 0) for k in doc) / norm if norm else 0


def locator_pattern(value):
    prefix = re.escape(value)
    if value.startswith("as."):
        prefix = prefix.replace(r"as\.sa\.", r"as\.[sś][aā]\.").replace(
            r"as\.su\.", r"as\.s[uū]\."
        )
    return "^" + prefix + ("[a-z]*" if value[-1].isdigit() else "") + "$"


def retrieve(question, limit=12):
    import psycopg

    q = fold(question)
    keys = concepts(q)
    locs = anchors(q, keys)
    groups = probes(q, keys)
    if not locs and keys and keys <= {"dvividha", "trividha", "nitya"}:
        return []
    if not groups and not locs and not keys:
        return []
    limit = max(1, min(int(limit), 24))
    params = allow_params(q)
    pool = {}
    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"], connect_timeout=4) as conn:
        conn.execute("SET LOCAL statement_timeout='2500ms'")

        def fetch(condition, args, join="", cap=48):
            sql = FIELDS + join + POLICY + " AND " + condition + " LIMIT %s"
            for row in conn.execute(sql, params + args + [cap]):
                pool[row[0]] = row

        if locs:
            fetch(
                "(" + " OR ".join("lower(s.source_locator) ~ %s" for _ in locs) + ")",
                [locator_pattern(x) for x in locs],
            )
        if not LOC.search(q):
            try:
                with conn.transaction():
                    if (
                        keys
                        and conn.execute(
                            "SELECT to_regclass('classical_vector')"
                        ).fetchone()[0]
                    ):
                        # Reserve candidates for passages that cover the entire question.
                        # A broad overlap limit can otherwise fill with one common term.
                        if 1 < len(keys) <= 8:
                            fetch(
                                "v.dimensions @> %s::text[]", [sorted(keys)], VECTOR, 24
                            )
                        if 2 < len(keys) <= 8 and len(pool) < 12:
                            # A facet may be implicit or expressed in a neighbouring half-verse.
                            # Include near-complete matches without scanning for every subset.
                            subsets = [keys - {k} for k in sorted(keys)]
                            fetch(
                                "("
                                + " OR ".join(
                                    "v.dimensions @> %s::text[]" for _ in subsets
                                )
                                + ")",
                                [sorted(part) for part in subsets],
                                VECTOR,
                                48,
                            )
                        dims = keys.union(*(RELATED.get(k, ()) for k in keys))
                        fetch("v.dimensions && %s::text[]", [sorted(dims)], VECTOR, 96)
            except psycopg.errors.QueryCanceled:
                print("Vector search timed out; trying lexical evidence", flush=True)
            try:
                with conn.transaction():
                    # Independent limits prevent a common first facet starving others.
                    if groups:
                        arms = [lexical_arm(group) for group in groups]
                        values = [
                            v
                            for group in groups
                            for v in ["%" + f + "%" for f in group] + params
                        ]
                        for row in conn.execute(" UNION ALL ".join(arms), values):
                            pool[row[0]] = row
            except psycopg.errors.QueryCanceled:
                if not pool:
                    raise
                print(
                    "Classical candidate search timed out; returning partial evidence",
                    flush=True,
                )
    return rank(pool.values(), keys, [] if LOC.search(q) else groups, locs, limit)


def rank(rows, keys, groups, locs, limit):
    candidates = []
    for row in rows:
        pid, t, loc, *_ = row
        norm = fold(t)
        matched = {i for i, g in enumerate(groups) if any(f in norm for f in g)}
        exact = any(
            re.fullmatch(
                re.escape(x) + ("[a-z]*" if x[-1].isdigit() else ""), fold(loc)
            )
            for x in locs
        )
        if locs and not exact and not groups:
            continue
        doc_keys = dimensions(t)
        # Do not let incidental number/frequency matches count as topical evidence.
        topics = keys - {"dvividha", "trividha", "nitya"}
        if (
            not exact
            and topics
            and not doc_keys.intersection(
                topics.union(*(RELATED.get(k, ()) for k in topics))
            )
        ):
            continue
        similarity = cosine(keys, doc_keys)
        score = 100 * exact + len(matched) + 2 * similarity
        if score:
            candidates.append((score, matched, row))
    used = Counter()
    covered = set()
    out = []
    while candidates and len(out) < limit:

        def priority(item):
            score, matched, row = item
            return (
                -score - len(matched - covered) + 0.7 * used[row[-1]],
                row[2],
                row[0],
            )

        best = min(candidates, key=priority)
        candidates.remove(best)
        _, matched, (pid, t, loc, title, url, lic, licurl, credit, doc) = best
        covered.update(matched)
        used[doc] += 1
        out.append(
            dict(
                text=t,
                source_identifier=loc,
                locator_kind="import_sequence"
                if loc.startswith("generated-")
                else "edition",
                source_file=title,
                source_url=url,
                licence=lic,
                licence_url=licurl,
                attribution=credit,
                passage_id=pid,
                document_id=doc,
                evidence_type="CLASSICAL_STATEMENT",
                retrieval="hybrid",
            )
        )
    return out


if __name__ == "__main__":
    import psycopg

    with psycopg.connect(os.environ["LIBRARY_DATABASE_URL"]) as conn:
        index_vectors(conn)
