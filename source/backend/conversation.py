"""Presentation choices only. Never import these into the evidence catalog."""
import re

LANGUAGES = {
    "auto": "Match the latest question, retaining the conversation language for short follow-ups",
    "en": "Use conversational English",
    "hi": "Use idiomatic Hindi in Devanagari",
    "mixed": "Use natural Roman-script Hinglish, mixing Hindi and English technical vocabulary",
    "sa": "Use clear Sanskrit in Devanagari for your own prose; distinguish it from quotations",
}
LEVELS = {
    "adaptive": "Infer depth from the current question",
    "intro": "Start with a plain-language takeaway and explain each unfamiliar term",
    "student": "Teach at undergraduate level with definitions and a short comparison for revision",
    "research": "Prioritize methods, evidence tiers, uncertainty and unresolved research questions",
}
REPLIES = {
    "en": ("Hello! What would you like to explore?", "You're welcome. Which aspect shall we explore next?", "Which plant or concept do you mean?"),
    "hi": ("नमस्ते! आप किस विषय पर चर्चा करना चाहेंगे?", "आपका स्वागत है। आगे किस पहलू पर चर्चा करें?", "आप किस पौधे या अवधारणा की बात कर रहे हैं?"),
    "mixed": ("Namaste! Aaj kis topic par baat karein?", "Khushi hui! Ab kaunsa aspect explore karein?", "Aap kis plant ya concept ki baat kar rahe hain?"),
    "sa": ("नमस्ते। किं ज्ञातुम् इच्छसि?", "स्वागतम्। अधुना किं ज्ञातुम् इच्छसि?", "कस्य वनस्पतेः कस्य वा विषयस्य चर्चा क्रियते?"),
}


def style(language, level):
    return (LANGUAGES.get(language, LANGUAGES["auto"]) + ". " +
            LEVELS.get(level, LEVELS["adaptive"]) +
            ". Resolve short follow-ups from the user's topic. If ambiguous, ask one focused "
            "clarifying question without guessing. Never use preferences as factual support.")


def social_reply(question, language, prior):
    word = question.casefold().strip(" .!?।")
    groups = (("hi", "hello", "hey", "namaste", "नमस्ते", "नमस्कार", "नमस्कारः", "नमो नमः"),
              ("thanks", "thank you", "shukriya", "धन्यवाद", "धन्यवादाः"),
              ("its properties", "what about it", "इसके गुण", "iske gun", "तस्य गुणाः"))
    for index, group in enumerate(groups):
        if word in group and (index != 2 or not prior):
            if language not in REPLIES:
                language = ("sa" if word.endswith(("ः", "नमः")) else
                            "hi" if re.search("[ऀ-ॿ]", word) else
                            "mixed" if word in ("namaste", "shukriya", "iske gun") else "en")
            return REPLIES[language][index]

GOALS = {
    "understand": "Connect the main idea to a prerequisite. Use one concrete supported example.",
    "exam": "Teach for exam revision. Emphasize discriminating features and common confusions.",
    "practice": "Use guided practice. Give a short explanation and a single cited recall exercise. When the learner attempts it, give feedback on the specific gap and then increase difficulty gradually.",
    "appraise": "Appraise study design, comparators, endpoints, limitations and gaps separately.",
}
FORMATS = {
    "brief": "Give the conclusion first and at most three short points.",
    "steps": "Build from prerequisites through intermediate conclusions in numbered steps.",
    "compare": "Use parallel criteria to compare alternatives. Show unknowns explicitly.",
}
FOLLOW_UP = re.compile(
    r"^(?:(?:please|can you|could you) )?(?:simplify(?: that| it)?|explain (?:this|that|it|again)(?: more simply| in detail)?|"
    r"i (?:am confused|don.t understand)|try again|give (?:me )?(?:an )?examples?|why|how so|go deeper|continue|more|tell me more|"
    r"what (?:about|is) (?:the )?(?:evidence|limitations|mechanism|risks|sources)|"
    r"(?:make|put) (?:this|that|it) (?:shorter|simpler|in a table)|"
    r"compare (?:them|the two)|quiz me|test me|i don.t know|give me a hint|next question|और बताइए|सरल भाषा में समझाइए|उदाहरण दीजिए|"
    r"aur batao|simple mein samjhao|udaharan do|विस्तरेण कथय|उदाहरणं ददातु)$", re.I)


def follow_up(text):
    return bool(FOLLOW_UP.fullmatch(text.strip().strip(".?!। "))) or text.casefold().strip(" .!?।") in {
        "what about it", "its properties", "इसके गुण", "iske gun", "तस्य गुणाः"}


def topic(question, prior):
    from classical_retrieval import contextualize
    # Skip intervening style-only requests. Never use an assistant claim as a search term.
    resolved = []
    for turn in prior:
        if not follow_up(turn):
            resolved.append(contextualize(turn, resolved)[:500])
    if follow_up(question) and resolved:
        if question.casefold().strip(" .!?।") in ("its properties", "इसके गुण", "iske gun", "तस्य गुणाः"):
            return resolved[-1] + " guna"
        return resolved[-1]
    return contextualize(question, resolved)


def teaching(question, goal, form):
    if re.search(r"simpl|confus|don't understand|सरल|समझ नहीं|samajh nahi", question, re.I):
        return GOALS.get(goal, "") + " Rebuild the explanation from first principles in plain words. Take one small step at a time."
    if re.search(r"go deeper|in detail|विस्तार|विस्तरेण", question, re.I):
        return GOALS.get(goal, "") + " Provide more depth, including the evidence behind each inference and unresolved limits."
    if re.search(r"compare|versus|तुलना", question, re.I):
        form = "compare"
    return " ".join(x for x in (GOALS.get(goal), FORMATS.get(form)) if x)


def reply_language(language, text):
    if language in REPLIES:
        return language
    if re.search("स्य |[ः]|कथय|ददातु", text):
        return "sa"
    if re.search("[ऀ-ॿ]", text):
        return "hi"
    return "mixed" if re.search(r"\b(?:kya|hai|aur|samjhao|batao|iske|kaise)\b", text, re.I) else "en"


def unavailable(language, has_sources):
    messages = {
        "en": ("I couldn't find a verified passage. Which text, plant or topic should I search?",
               "A verified generated answer is unavailable. Review the retrieved sources below."),
        "hi": ("कोई प्रमाणित अंश नहीं मिला। किस ग्रंथ, पौधे या विषय में खोजूँ?",
               "उत्तर की पुष्टि नहीं हो सकी। नीचे दिए गए स्रोत देखें।"),
        "mixed": ("Verified passage nahi mila. Kis text, plant ya topic mein search karun?",
                  "Answer verify nahi hua. Neeche diye gaye sources dekhein."),
        "sa": ("प्रमाणितः पाठः न लब्धः। कस्य ग्रन्थस्य अन्वेषणं करवाणि?",
               "उत्तरस्य पुष्टिः न जाता। अधोलिखितानि स्रोतांसि पश्यतु।"),
    }
    return messages[language][int(has_sources)]
