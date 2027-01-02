"""Read the public SARIT excerpts only. No model or private index access."""
import re

# Editorial Devanagari transliterations of the public exhibit (CC BY-SA 3.0).
# Preserve the edition's IAST verbatim alongside these reading aids.
READINGS = {
    "Ah.1.1.011a": "तत्र रूक्षो लघुः शीतः खरः सूक्ष्मश्चलोऽनिलः ।",
    "Ah.1.1.011c": "पित्तं सस्नेहतीक्ष्णोष्णं लघु विस्रं सरं द्रवम् ॥ ११ ॥",
    "Ah.1.1.012a": "स्निग्धः शीतो गुरुर्मन्दः श्लक्ष्णो मृत्स्नः स्थिरः कफः ।",
    "Ah.1.1.013a": "रसासृङ्मांसमेदोऽस्थिमज्जशुक्राणि धातवः ।",
    "Ah.1.1.013c": "सप्त दूष्या मला मूत्रशकृत्स्वेदादयोऽपि च ॥ १३ ॥",
}
# Normalized stems in the order of the curated study gloss, not a quotation.
TERMS = {
    "Ah.1.1.011a": "rūkṣa laghu śīta khara sūkṣma cala",
    "Ah.1.1.011c": "sa-sneha tīkṣṇa uṣṇa laghu visra sara drava",
    "Ah.1.1.012a": "snigdha śīta guru manda ślakṣṇa mṛtsna sthira",
}
GLOSS = re.compile(r"word[- ]by[- ]word|glossary|shabdarth|शब्दार्थ|शब्दों का अर्थ", re.I)
REFERENCE = re.compile(r"(?<!\w)Ah\.\d+\.\d+\.\d+[a-z]?(?!\w)", re.I)
QUOTE = re.compile(
    r"\b(?:shlokas?|shloks?|śloka|sloka|verses?|original passage|sanskrit text|"
    r"devanagari|iast|mool shlok|verbatim)\b|श्लोक|मूल पाठ|देवनागरी|" + GLOSS.pattern, re.I
)


def reading(question, rows, lang, exhibit):
    refs = REFERENCE.findall(question)
    if not refs and not QUOTE.search(question):
        return None
    public = exhibit(list(range(5)), lang)
    requested = {ref.lower() for ref in refs}
    if refs:
        rows = [r for r in public if r["source_identifier"].lower() in requested]
        if len(rows) != len(requested):
            rows = []
    else:
        # Never use model text, history quotations or restored passages as originals.
        ids = {r["source_identifier"] for r in rows if r["source_type"] == "CLASSICAL_TEXT"}
        rows = [r for r in public if r["source_identifier"] in ids]
    # A topic match alone cannot verify a user's requested chapter or verse number.
    if not refs and re.search(r"\d", question):
        rows = []
    if re.search(r"charak|caraka|su[sś]rut|चरक|सुश्रुत|mādhava|माधव", question, re.I):
        rows = []
    blocks = []
    for n, row in enumerate(rows, 1):
        locator = row["source_identifier"]
        row["source_id"] = f"S{n}"
        title = ["Sanskrit excerpt", "संस्कृत अंश", "Sanskrit ansh"][lang]
        gloss = ["Study meaning", "सरल अर्थ", "Saral arth"][lang]
        blocks.append(
            f"**{title} · {locator}** [S{n}]\n"
            f"{row['original_passage']}\n"
            f"Devanagari transliteration · {READINGS[locator]}\n"
            f"**{gloss}** · {row['study_note']}"
        )
        if GLOSS.search(question):
            if locator in TERMS:
                words = TERMS[locator].split()
                meanings = row["study_note"].partition(" — ")[2].split(", ")
                heading = ["Quality terms", "गुणों के शब्दार्थ", "Gunon ke arth"][lang]
                if len(words) == len(meanings):
                    lines = [f"- {term} — {meaning}" for term, meaning in zip(words, meanings)]
                    blocks.append(f"**{heading}** [S{n}]\n" + "\n".join(lines))
            else:
                blocks.append(["Only a passage summary is available.",
                               "इस अंश का केवल सार उपलब्ध है।",
                               "Is ansh ka sirf saar available hai."][lang])
    missing = [
        "I can’t verify that passage here. Try a topic such as Vata or an exact SARIT reference such as Ah.1.1.011a.",
        "यहाँ उस अंश की पुष्टि नहीं हो सकी। वात जैसे विषय या Ah.1.1.011a जैसे संदर्भ से पूछें।",
        "Yahaan yeh passage verify nahi hua. Vata jaisa topic ya Ah.1.1.011a jaisa reference dein.",
    ][lang]
    if blocks:
        blocks.append("Aṣṭāṅgahṛdayasaṃhitā · SARIT · CC BY-SA 3.0")
    return dict(answer="\n\n".join(blocks) or missing, generated=False, sources=rows,
                mode="SARIT · Sanskrit excerpts" if blocks else "Source unavailable")
