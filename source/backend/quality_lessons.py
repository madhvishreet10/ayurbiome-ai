"""Editorial learning aids for the three public dosha excerpts."""
import re
from sanskrit_reader import TERMS, READINGS

# Examples illustrate vocabulary only. They aren't assertions about patients.
EXAMPLES = {
    "Ah.1.1.011a": (
        "Think of a dry leaf. It feels light in your hand and moves with a breeze. That image helps you remember three different qualities: dry, light and mobile.",
        "सूखे पत्ते को हाथ में लेकर सोचिए। वह हल्का है और हवा में आसानी से हिलता है। इससे रूखा, हल्का और गतिशील तीनों गुण याद रहते हैं।",
        "Ek sukha patta socho. Haath mein halka lagta hai aur hawa mein hilta hai. Isse dry, light aur mobile teen alag gun yaad rehte hain.",
    ),
    "Ah.1.1.011c": (
        "Imagine pouring warm water. Warmth tells you about temperature, liquid describes its form, and flowing describes how it moves.",
        "गर्म पानी को गिलास में डालते हुए सोचिए। गरम ताप का गुण है, द्रव उसका रूप है और बहना उसकी गति बताता है।",
        "Garam paani glass mein daalte hue socho. Garam temperature batata hai, liquid uska form aur flowing uski movement.",
    ),
    "Ah.1.1.012a": (
        "Picture a smooth glass plate with a drop of oil on it. The glass is smooth even when dry. The oil adds an oily feel. That is the difference between ślakṣṇa and snigdha.",
        "काँच की सूखी प्लेट छूकर देखिए। उसकी सतह पहले से ही समतल और चिकनी है। अब उस पर तेल की एक बूँद लगाइए। जो चिकनाई तेल से आई, वह अलग है। पहले गुण को श्लक्ष्ण और दूसरे को स्निग्ध कहते हैं।",
        "Ek dry glass plate socho. Uski surface pehle se smooth hai. Ab ek boond tel lagao. Smooth surface ko ślakṣṇa kehte hain aur tel jaisi chiknai ko snigdha.",
    ),
}
NATURE = re.compile(r"prakri?ti|prakṛti|nature|constitution|प्रकृति", re.I)
EXAMPLE = re.compile(r"examples?|analogy|उदाहरण|मिसाल|misaal", re.I)
LIMITED = re.compile(
    r"symptoms?|treat|cure|diet|medicine|disease|cause|function|remed|food|weight loss|"
    r"लक्षण|इलाज|उपचार|दवा|आहार|कारण|खाना|kam kaise|kaise badh", re.I
)


def lesson(q, row, lang):
    key = row["source_identifier"]
    if key not in TERMS:
        return None
    topic, _, gloss = row["study_note"].partition(" — ")
    if LIMITED.search(q):
        return [
            f"The passage I have describes the qualities of {topic} [S1]. It doesn’t answer this question about health or bodily function.",
            f"इस अंश में {topic} के गुण दिए गए हैं [S1]। स्वास्थ्य या शरीर के कामकाज से जुड़े इस प्रश्न का उत्तर इसमें नहीं है।",
            f"Is passage mein {topic} ke gun diye hain [S1]. Health ya body function ke is sawaal ka jawab ismein nahi hai.",
        ][lang]
    if re.search(r"\b(brief|short|list only|one line)\b|संक्षेप|एक लाइन", q, re.I):
        return row["study_note"] + " [S1]"
    example = EXAMPLES[key][lang]
    if EXAMPLE.search(q):
        return row["study_note"] + " [S1]\n\n" + example
    if not re.search(r"explain|qualities|guna|simple|samjha|detail|गुण|समझा|सरल|विस्तार", q, re.I) and not NATURE.search(q):
        return None
    title = [f"Understanding {topic}", f"{topic} को कैसे समझें?", f"{topic} ko kaise samjhein?"][lang]
    intro = [
        "In Ayurveda, a guna is a descriptive quality. Read these terms as different ways of describing one dosha.",
        "आयुर्वेद में गुण का मतलब है किसी चीज़ की विशेषता। यहाँ एक ही दोष को अलग-अलग पहलुओं से समझाया गया है।",
        "Ayurveda mein guna ka matlab hai kisi cheez ki khasiyat. Yahan ek hi dosha ko alag angles se samjhaya gaya hai.",
    ][lang]
    if NATURE.search(q):
        intro = [
            f"Do you mean the qualities of {topic} or a person’s prakriti? Prakriti means a person’s constitution. This passage describes the dosha itself [S1]. It cannot tell you someone’s personality.",
            "दोष के गुण और किसी व्यक्ति की प्रकृति अलग बातें हैं। इस अंश में दोष के गुण बताए गए हैं [S1]। इससे किसी व्यक्ति का स्वभाव तय नहीं किया जा सकता।",
            "Dosha ke gun aur kisi insaan ki prakriti alag baatein hain. Yeh passage dosha ke gun batata hai [S1]. Isse kisi ka personality type decide nahi hota.",
        ][lang]
    words = TERMS[key].split()
    meanings = gloss.split(", ")
    if len(words) != len(meanings):
        return None
    items = "\n".join(f"- **{w}** — {m}" for w, m in zip(words, meanings))
    heading = ["Qualities", "गुण", "Gun"][lang]
    aid = ["An example to remember", "याद रखने का आसान तरीका", "Yaad rakhne ka tarika"][lang]
    return (f"### {title}\n{intro}\n\n**{heading}** [S1]\n{items}\n\n"
            f"**{aid}**\n{example}\n\n**Aṣṭāṅgahṛdaya · {key}** [S1]\n"
            f"{READINGS[key]}\nSARIT · Devanagari transliteration · CC BY-SA 3.0")
