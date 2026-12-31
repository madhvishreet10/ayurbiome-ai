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
