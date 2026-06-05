# core/language_understanding.py

from __future__ import annotations

from typing import Dict, Any, List
import re


NUMBER_WORDS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
}


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


ARABIC_SCRIPT_REPLACEMENTS = {

    "خطير": "urgent",
"خطيرة": "urgent",
"خطر": "urgent",
"بسرعة": "quickly",
"اتصرف": "act",
"أتصرّف": "act",
"تصرف": "act",

"انتبه": "precautions",
"انتبهلو": "precautions",
"احتياط": "precautions",
"احتياطات": "precautions",

"آمن": "safe",
"امن": "safe",
"أمان": "safety",

"نفع": "working",
"نجح": "working",
"تحسن": "improving",
"تحسّن": "improving",

"افحص": "check",
"أفحص": "check",
"ارجع": "again",
"إعادة": "again",

"حلول": "alternative",
"حل": "solution",
"تانية": "alternative",
"أخرى": "alternative",

"رشيت": "spray",
"ما رشيت": "do nothing",
"لم أرش": "do nothing",

"دوا": "treatment",
"دواء": "treatment",

"الري": "irrigation",
"المرض": "disease",

        "هالتشخيص": "this diagnosis",
    "هذا التشخيص": "this diagnosis",
    "التشخيص": "diagnosis",
    "اخترت": "selected",
    "اختار": "selected",
    "ليش اخترت": "why selected",

    "هالعلاج": "this treatment",
    "هذا العلاج": "this treatment",
    "اقتراح": "suggest",
    "اقترحت": "suggested",
    "تم اقتراح": "suggested",

    "طبقه": "apply it",
    "طبقو": "apply it",
    "أطبقه": "apply it",
    "استعمله": "use it",
    "استخدمه": "use it",
    "كم مرة": "how many times",
    "مرات": "times",

    "نطرت": "wait",
    "انتظرت": "wait",
    "كم يوم": "how many days",
    "عدة أيام": "several days",

    "تنتشر": "spread",
    "ينتشر": "spread",
    "انتشار": "spread",
    "الحقل": "field",
    "كامل الحقل": "whole field",

    "الرطوبة": "humidity",
    "رطوبة": "humidity",
    "المرض": "disease",

    "أضرار": "side effects",
    "اضرار": "side effects",
    "جانبية": "side effects",
    "مخاطر": "risks",
    "احتياطات": "precautions",
    "سلامة": "safety",

    "أراقب": "monitor",
    "راقب": "monitor",
    "المتابعة": "monitoring",
    "إعادة الفحص": "check again",
    "اعيد الفحص": "check again",
    "شو": "what",
    "ليش": "why",
    "ليه": "why",
    "كيف": "how",
    "قديش": "how much",
    "ايمتى": "when",
    "إيمتى": "when",
    "امتى": "when",

    "إذا": "if",
    "اذا": "if",
    "لو": "if",
    "أو": "or",
    "او": "or",
    "مش": "not",
    "مو": "not",
    "لا": "no",
    "نعم": "yes",
    "اي": "yes",

    "بكرا": "tomorrow",
    "هلق": "now",
    "أخرت": "delay",
    "اخرت": "delay",
    "تأخرت": "delay",
    "استنى": "wait",
    "ناطر": "wait",
    "شوي": "a little",

    "شتي": "rain",
    "مطر": "rain",
    "طقس": "weather",

    "دوا": "treatment",
    "علاج": "treatment",
    "العلاج": "treatment",
    "رش": "spray",
    "الرش": "spray",
    "مبيد فطري": "fungicide",
    "مبيد": "pesticide",
    "فطري": "fungicide",

    "سماد": "fertilizer",
    "السماد": "fertilizer",
    "غذاء": "fertilizer",
    "بوتاسيوم": "potassium",
    "فوسفور": "phosphorus",
    "نيتروجين": "nitrogen",

    "منيح": "good",
    "مناسب": "suitable",
    "بيمشي": "works",
    "بيفيد": "helps",
    "بكفي": "enough",

    "مي": "water",
    "ماء": "water",
    "سقي": "irrigation",
    "اسقي": "water",
    "أسقي": "water",

    "محصول": "yield",
    "المحصول": "yield",
    "انتاج": "production",
    "الإنتاج": "production",

    "سبب": "cause",
    "نتيجة": "result",
    "النتيجة": "result",
    "متأكد": "sure",
}


LOCAL_REPLACEMENTS = {

        "hالتشخيص": "this diagnosis",
    "hal tashkhis": "this diagnosis",
    "tashkhis": "diagnosis",
    "lesh ekhtert": "why selected",
    "leish ekhtert": "why selected",

    "hal 3ilej": "this treatment",
    "hal 3elaj": "this treatment",
    "hal dawa": "this treatment",
    "lesh hal dawa": "why this treatment",
    "lesh hal 3ilej": "why this treatment",

    "emta tab2o": "when apply it",
    "emta taba2o": "when apply it",
    "amta tab2o": "when apply it",
    "emtan esta3mlo": "when use it",
    "kam marra": "how many times",
    "kam mara": "how many times",

    "nater": "wait",
    "natre": "wait",
    "natr": "wait",
    "nottor": "wait",
    "notor": "wait",
    "kam yom": "how many days",

    "byentesher": "spread",
    "b yentesher": "spread",
    "tentosher": "spread",
    "kel l hakel": "whole field",
    "kel l7akel": "whole field",

    "rotoube": "humidity",
    "rtoube": "humidity",
    "rutube": "humidity",
    "marad": "disease",

    "adarar": "side effects",
    "darar": "harm",
    "janbiye": "side effects",
    "makhater": "risks",
    "ehtiyatat": "precautions",

    "ra2eb": "monitor",
    "rakeb": "monitor",
    "shu ra2eb": "what should i monitor",
    "emta rja3 efhas": "when should i check again",
    "shu": "what",
    "shou": "what",
    "chou": "what",
    "leh": "why",
    "leish": "why",
    "lesh": "why",
    "kif": "how",
    "ade": "how much",
    "adde": "how much",
    "emta": "when",
    "amtin": "when",
    "imtin": "when",

    "iza": "if",
    "eza": "if",
    "law": "if",
    "aw": "or",
    "w": "and",
    "bas": "but",
    "badal": "instead",
    "mahal": "instead",
    "mesh": "not",
    "mish": "not",
    "mo": "not",
    "la2": "no",
    "la": "no",
    "eh": "yes",
    "ee": "yes",

    "baad": "after",
    "baaed": "after",
    "ba3d": "after",
    "bukra": "tomorrow",
    "bokra": "tomorrow",
    "hala2": "now",
    "halla2": "now",
    "akhart": "delay",
    "akharet": "delay",
    "akher": "delay",
    "nater": "wait",
    "estanna": "wait",
    "shway": "a little",
    "shwe": "a little",

    "shte": "rain",
    "shete": "rain",
    "sheta": "rain",
    "shiti": "rain",
    "shita": "rain",
    "matar": "rain",
    "matra": "rain",

    "dawa": "treatment",
    "dewa": "treatment",
    "dwe": "treatment",
    "rash": "spray",
    "rish": "spray",
    "spray": "treatment",
    "medicine": "treatment",

    "smed": "fertilizer",
    "semad": "fertilizer",
    "smid": "fertilizer",
    "ghiza": "fertilizer",
    "ghiza lal zare3": "fertilizer",
    "akel lal zraa": "fertilizer",
    "plant food": "fertilizer",
    "food for plant": "fertilizer",
    "npk": "fertilizer",

    "mnih": "good",
    "mniha": "good",
    "mnihah": "good",
    "mashi": "okay",
    "meshe": "okay",
    "tamem": "okay",
    "byemche": "works",
    "byemshe": "works",
    "byefid": "helps",
    "byinfa3": "helps",
    "byekfi": "enough",
    "bekaffe": "enough",
    "kafi": "enough",
    "mnesib": "suitable",
    "zabit": "works",

    "fini": "can i",
    "fine": "can i",
    "fina": "can we",
    "lezim": "should",
    "lazim": "should",
    "baddi": "i want",
    "badde": "i want",

    "hal": "this",
    "hel": "this",
    "m2akad": "sure",
    "m2akde": "sure",
    "met2akad": "sure",
    "metaked": "sure",
    "ltreatment": "the treatment",
    "ldawa": "the treatment",
    "lspray": "the treatment",
    "lmay": "water",

    "baarf": "know",
    "baaref": "know",
    "b2aref": "know",
    "mishe": "working",
    "mishye": "working",
    "7al": "solution",
    "l7al": "solution",

    "bi2assir": "affect",
    "bt2assir": "affect",
    "bet2assir": "affect",
    "bi2el": "reduce",
    "by2all": "reduce",

    "es2e": "water",
    "es2i": "water",
    "sa2e": "water",
    "may": "water",

    "ma7soul": "yield",
    "mahsoul": "yield",
    "mahsul": "yield",
    "lma7soul": "yield",

    "sabab": "cause",
    "shi": "this",
    "aamlt": "did",
    "3amalt": "did",
}


PHRASE_REPLACEMENTS = {

    "when no": "when should i check again",
"what no if": "what precautions should i take",
"how if": "what should i monitor",
"no": "urgency guidance",
"if": "alternative treatment",

"this treatment": "is this treatment safe",
"treatment": "what treatment should i use",

"what if treatment": "what happens if i do nothing",
"what if spray": "what happens if i do not spray",
"what happens if i do not spray": "what happens if i do nothing",

"rain treatment": "what happens if it rains after treatment",
"what if rain treatment": "what happens if it rains after treatment",
"what happens if rain after spray": "what happens if it rains after treatment",

"disease irrigation": "does irrigation affect the disease",
"irrigation disease": "does irrigation affect the disease",

"urgent quickly": "is this urgent",
"act quickly": "is this urgent",
"should act quickly": "is this urgent",

"alternative solution": "what alternative treatments exist",
"alternative treatment": "what alternative treatments exist",

"safe treatment": "is this treatment safe",
"is this treatment safe": "is this treatment safe",

"working": "how do i know if treatment is working",
"improving": "how do i know if treatment is working",
"how working": "how do i know if treatment is working",

"check again": "when should i check again",
"again check": "when should i check again",
        "why selected this diagnosis": "why this diagnosis",
    "why selected diagnosis": "why this diagnosis",
    "why this diagnosis": "why this diagnosis",
    "ليش اخترت هالتشخيص": "why this diagnosis",

    "why this treatment": "why this treatment",
    "why selected this treatment": "why this treatment",
    "suggested this treatment": "why this treatment",

    "when apply it": "when should i apply treatment",
    "when use it": "when should i apply treatment",
    "how many times": "how many times should i apply treatment",
    "how many times use it": "how many times should i apply treatment",

    "what happens if wait how many days": "what happens if i delay treatment for several days",
    "what happens if wait several days": "what happens if i delay treatment for several days",
    "what happens if i wait": "what happens if i delay treatment",

    "can spread whole field": "can it spread to the whole field",
    "spread whole field": "can it spread to the whole field",
    "possible spread whole field": "can it spread to the whole field",

    "humidity affect disease": "does humidity affect the disease",
    "humidity affect this disease": "does humidity affect the disease",

    "side effects": "what are the side effects",
    "there are side effects": "what are the side effects",
    "what risks": "what are the risks",
    "precautions": "what precautions should i take",

    "what monitor": "what should i monitor",
    "when check again": "when should i check again",
    "what happen": "what happens",
    "what cause": "what causes",
    "what usually cause": "what usually causes",
    "why it is not": "why is it not",
    "why it not": "why is it not",
    "why no use": "why should i not use",
    "why not use": "why should i not use",
    "good or no": "is it suitable",
    "good or not": "is it suitable",
    "enough or no": "is it enough",
    "enough or not": "is it enough",
    "this product good": "is this product suitable",
    "this treatment good": "is this treatment suitable",
    "this okay": "is this okay",
    "can use": "can i use",
    "can wait": "can i wait",
    "dont": "do not",
    "can't": "cannot",
    "cant": "cannot",

    "why not common rust": "why is it not common rust",
    "why foliar fungicide": "why this treatment",
    "why fungicide": "why this treatment",
    "why use foliar fungicide": "why this treatment",
    "foliar fungicide": "treatment",

    "how can i check the results": "what should i monitor",
    "check the results": "what should i monitor",
    "check results": "what should i monitor",

    "this treatment is it suitable": "is this treatment suitable",
    "this treatment good or not": "is this treatment suitable",
    "this treatment good": "is this treatment suitable",

    "sure from the treatment": "how certain are you about the treatment",
    "sure about the treatment": "how certain are you about the treatment",

    "rain after spray": "rain after treatment",
    "rain after treatment": "what happens if it rains after treatment",
    "spray later": "delay treatment",
    "leave it": "do nothing",
    "fertilizer enough": "can fertilizer solve this issue",
    "fertilizer only": "can fertilizer alone solve this issue",
    "can use fertilizer only": "can fertilizer alone solve this issue",
    "plant food enough": "can fertilizer solve this issue",

    "what sabab": "what causes this",
    "what sabab this": "what causes this",
    "what sabab hal shi": "what causes this",
    "what cause this": "what causes this",

    "how know": "how do i know",
    "how know if": "how do i know if",
    "how baarf": "how do i know",
    "how baaref": "how do i know",
    "how b2aref": "how do i know",
    "why bade estaaml this treatment": "why this treatment",
"why should i use this treatment": "why this treatment",

"what bisir if do nothing": "what happens if i do nothing",
"what bisir if ma aamlt shi": "what happens if i do nothing",

"shete bi2assir": "does rain affect",
"lmay bet2assir": "does irrigation affect",

"this treatment mnesib": "is this treatment suitable",
"this treatment suitable": "is this treatment suitable",

"how bestaamil ldawa": "how to use treatment",
"how estamel dawa": "how to use treatment",

"kam yom": "how many days",

"how much sure": "how certain are you",
"how much m2akad": "how certain are you",

    "how bestaamil": "how to use",
    "how bestaamlo": "how to use",
    "how estamel": "how to use",
    "how estaaml": "how to use",

    "ma did shi": "do nothing",
    "ma aamlt shi": "do nothing",
    "ma 3amalt shi": "do nothing",

    "rain affect": "does rain affect",
    "rain bi2assir": "does rain affect",
    "rain bt2assir": "does rain affect",

    "can i water after the treatment": "can i water after treatment",
    "water after the treatment": "water after treatment",

    "how much sure": "how certain are you",
    "this treatment suitable": "is this treatment suitable",
    "this treatment good": "is this treatment suitable",
    "reduce yield": "does this reduce yield",
    "لماذا هذا العلاج": "why this treatment",
"لماذا تم اقتراح هذا العلاج": "why this treatment",
"لماذا هذا التشخيص": "why this diagnosis",
"ما سبب هذا المرض": "what causes this",
"ما السبب": "what causes this",
"متى أعيد الفحص": "when should i check again",
"متى يجب إعادة الفحص": "when should i check again",
"ماذا أراقب": "what should i monitor",
"ما الذي يجب مراقبته": "what should i monitor",
"هل سينتشر": "can it spread",
"هل يمكن أن ينتشر": "can it spread",
"ماذا لو انتظرت": "what happens if i wait",
"ماذا لو لم أفعل شيئا": "what happens if i do nothing",
}


SHORT_PATTERNS = [
    (r"^after (\d+) days?\??$", r"what happens if i delay treatment for \1 days"),
    (r"^rain\??$", "what happens if rain happens after treatment"),
    (r"^with rain\??$", "what happens if rain happens after treatment"),
    (r"^fertilizer\??$", "can fertilizer solve this issue instead of treatment"),
    (r"^fertilizer only\??$", "can fertilizer alone solve this issue instead of treatment"),
    (r"^later\??$", "what happens if i delay treatment"),
    (r"^tomorrow\??$", "should i wait until tomorrow"),
    (r"^kam yom\??$", "how many days"),
]


def contains_arabic_script(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text))


def apply_arabic_script_replacements(text: str) -> str:
    result = text.translate(ARABIC_DIGITS)

    for src in sorted(ARABIC_SCRIPT_REPLACEMENTS.keys(), key=len, reverse=True):
        dst = ARABIC_SCRIPT_REPLACEMENTS[src]
        result = result.replace(src, dst)

    # 🔥 REMOVE leftover Arabic characters
    result = re.sub(r"[\u0600-\u06FF]", " ", result)

    result = re.sub(r"\s+", " ", result)
    return result.strip()


def clean_text(text: str) -> str:
    text = text.strip().lower()
    text = text.translate(ARABIC_DIGITS)
    text = re.sub(r"[^\w\s?\u0600-\u06FF]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_numbers(text: str) -> str:
    for word, digit in NUMBER_WORDS.items():
        text = re.sub(rf"\b{word}\b", digit, text)
    return text


def apply_word_replacements(text: str, replacements: Dict[str, str]) -> str:
    result = text
    for src in sorted(replacements.keys(), key=len, reverse=True):
        dst = replacements[src]
        result = re.sub(rf"\b{re.escape(src)}\b", dst, result)
    result = re.sub(r"\s+", " ", result)
    return result.strip()


def apply_phrase_replacements(text: str) -> str:
    result = text
    for src in sorted(PHRASE_REPLACEMENTS.keys(), key=len, reverse=True):
        dst = PHRASE_REPLACEMENTS[src]
        result = result.replace(src, dst)
    result = re.sub(r"\s+", " ", result)
    return result.strip()


def expand_short_question(text: str) -> str:
    for pattern, replacement in SHORT_PATTERNS:
        if re.fullmatch(pattern, text):
            return re.sub(pattern, replacement, text)
    return text


def apply_lebanese_sentence_patterns(text: str) -> str:
    result = text

    result = re.sub(
        r"\bwhy not (.+)",
        r"why is it not \1",
        result
    )

    result = re.sub(
        r"\bwhy is it not (.+)",
        r"why is it not \1",
        result
    )

    result = re.sub(
        r"\bwhy (the )?treatment\b",
        r"why this treatment",
        result
    )

    result = re.sub(
        r"\bwhy (.+)?fungicide\b",
        r"why this treatment",
        result
    )

    result = re.sub(
        r"\bwhy bade estaaml this treatment\b",
        r"why this treatment",
        result
    )

    result = re.sub(
        r"\bwhy should i use this treatment\b",
        r"why this treatment",
        result
    )

    result = re.sub(
        r"\bthis treatment is it suitable\b",
        r"is this treatment suitable",
        result
    )

    result = re.sub(
        r"\bthis treatment suitable\b",
        r"is this treatment suitable",
        result
    )

    result = re.sub(
        r"\bhow can i check (the )?results?\b",
        r"what should i monitor",
        result
    )

    result = re.sub(
        r"\bhow do i know if working solution\b",
        r"what should i monitor",
        result
    )

    result = re.sub(
        r"\bhow do i know if (.+) working\b",
        r"what should i monitor",
        result
    )

    result = re.sub(
        r"\bsure (from|about|of|in) (the )?treatment\b",
        r"how certain are you about the treatment",
        result
    )

    result = re.sub(
        r"\bhow sure (from|about|of|in) (the )?treatment\b",
        r"how certain are you about the treatment",
        result
    )

    result = re.sub(
        r"\bwhat happens if delay (.+)",
        r"what happens if i delay \1",
        result
    )

    result = re.sub(
        r"\bwhat bisir what happens if i delay (.+)",
        r"what happens if i delay \1",
        result
    )

    result = re.sub(
        r"\bif delay (.+)",
        r"what happens if i delay \1",
        result
    )

    result = re.sub(
        r"\bwhat bisir if do nothing\b",
        r"what happens if i do nothing",
        result
    )

    result = re.sub(
        r"\bwhat happens if i do nothing\b",
        r"what happens if i do nothing",
        result
    )

    result = re.sub(
        r"\brain after (the )?treatment okay\b",
        r"what happens if it rains after treatment",
        result
    )

    result = re.sub(
        r"\bdoes rain affect\b",
        r"does rain affect this disease",
        result
    )

    result = re.sub(
        r"\bcan i water after treatment\b",
        r"can i water after treatment",
        result
    )

    result = re.sub(
        r"\bwater affect\b",
        r"does irrigation affect this",
        result
    )

    result = re.sub(
        r"\btreatment good or not\b",
        r"is this treatment suitable",
        result
    )

    result = re.sub(
        r"\btreatment good or no\b",
        r"is this treatment suitable",
        result
    )

    result = re.sub(
        r"\btreatment is it suitable\b",
        r"is this treatment suitable",
        result
    )

    result = re.sub(
        r"\bhow to use (the )?treatment\b",
        r"how to use treatment",
        result
    )

    result = re.sub(
        r"\bhow many days\b",
        r"how many days",
        result
    )

    result = re.sub(
        r"\bdoes this reduce yield\b",
        r"does this affect yield",
        result
    )

    result = re.sub(r"\s+", " ", result).strip()
    return result


def detect_language_features(raw_text: str, clean: str, normalized: str) -> Dict[str, Any]:
    local_hits = [
        word for word in LOCAL_REPLACEMENTS.keys()
        if re.search(rf"\b{re.escape(word)}\b", clean)
    ]

    return {
        "short_question": len(clean.split()) <= 4,
        "has_question_mark": "?" in raw_text,
        "contains_arabic_script": contains_arabic_script(raw_text),
        "possibly_broken_english": any(
            x in clean for x in [
                "what happen",
                "why it",
                "good or no",
                "enough or no",
                "can use",
            ]
        ),
        "possibly_lebanese_transliteration": len(local_hits) > 0,
        "local_words_detected": local_hits,
        "normalized_changed": clean != normalized,
    }


def normalize_farmer_question(raw_question: str) -> Dict[str, Any]:
    steps: List[str] = []

    clean = clean_text(raw_question)

    if contains_arabic_script(raw_question):
        before = clean
        clean = apply_arabic_script_replacements(raw_question.lower())
        clean = clean_text(clean)
        if clean != before:
            steps.append("arabic_script_replacements")

    normalized = normalize_numbers(clean)
    if normalized != clean:
        steps.append("normalize_numbers")

    before = normalized
    normalized = expand_short_question(normalized)
    if normalized != before:
        steps.append("expand_short_question")

    before = normalized
    normalized = apply_word_replacements(normalized, LOCAL_REPLACEMENTS)
    if normalized != before:
        steps.append("local_word_replacements")

    before = normalized
    normalized = apply_phrase_replacements(normalized)
    if normalized != before:
        steps.append("phrase_replacements")

    before = normalized
    normalized = apply_lebanese_sentence_patterns(normalized)
    if normalized != before:
        steps.append("lebanese_sentence_patterns")

    features = detect_language_features(raw_question, clean, normalized)

    return {
        "raw_text": raw_question,
        "clean_text": clean,
        "normalized_text": normalized,
        "normalization_steps": steps,
        "language_features": features,
    }