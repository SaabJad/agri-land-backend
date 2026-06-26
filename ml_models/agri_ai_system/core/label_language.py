# core/label_language.py

LABEL_TRANSLATIONS = {
    "Common_Rust": {"arabic": "صدأ الذرة الشائع"},
    "Gray_Leaf_Spot": {"arabic": "تبقّع الأوراق الرمادي"},
    "Blight": {"arabic": "لفحة الأوراق"},
    "Northern_Leaf_Blight": {"arabic": "لفحة الأوراق الشمالية"},
    "Potassium_Deficiency": {"arabic": "نقص البوتاسيوم"},
    "Phosphorus_Deficiency": {"arabic": "نقص الفوسفور"},
    "Red_spider": {"arabic": "العنكبوت الأحمر"},
    "Leaf_Beetle": {"arabic": "خنفساء الأوراق"},
    "grasshoper": {"arabic": "الجراد"},
    "weevil": {"arabic": "السوسة"},
    "aphids": {"arabic": "حشرات المن"},
    "earwig": {"arabic": "أبو مقص"},
    "sticky_insect": {"arabic": "حشرة لزجة"},
    "yellow_striped_flea_beetle": {"arabic": "خنفساء البرغوث المخططة الصفراء"},

    "symptom": {"arabic": "أعراض مرضية"},
    "insect": {"arabic": "حشرات أو آفات"},

    "high-confidence": {"arabic": "ثقة عالية"},
    "medium-confidence": {"arabic": "ثقة متوسطة"},
    "low-confidence": {"arabic": "ثقة منخفضة"},

    "high": {"arabic": "شديدة"},
    "moderate": {"arabic": "متوسطة"},
    "low": {"arabic": "خفيفة"},
    "unknown": {"arabic": "غير معروف"},

    "yes": {"arabic": "نعم"},
    "no": {"arabic": "لا"},
    "not_sure": {"arabic": "لست متأكدًا"},
    "all": {"arabic": "جميع النباتات"},
    "some": {"arabic": "جزء من الحقل"},

    "fungicide": {"arabic": "مبيد فطري"},
    "insecticide": {"arabic": "مبيد حشري"},
    "fertilizer": {"arabic": "سماد"},
    "other": {"arabic": "أخرى"},

    "spray": {"arabic": "رش"},
    "soil": {"arabic": "تربة"},
    "seed": {"arabic": "بذور"},

    "older_or_lower_leaves": {"arabic": "الأوراق القديمة/السفلية"},
    "younger_or_upper_leaves": {"arabic": "الأوراق الأصغر/العلوية"},
    "both": {"arabic": "كلاهما"},
}

ANSWER_KEY_TRANSLATIONS = {
    "rust_pustules": "وجود بثرات بلون الصدأ",
    "lower_leaves_first": "الأوراق التي بدأت عليها المشكلة أولًا",
    "affected_area": "مساحة الإصابة",
    "days_observed": "عدد الأيام منذ ملاحظة المشكلة",
    "spread_rate": "سرعة الانتشار",
    "previous_treatment": "وجود معالجة سابقة",
    "treatment_type": "نوع المعالجة",
    "treatment_name": "اسم المنتج أو المبيد",
    "treatment_method": "طريقة التطبيق",
    "treatment_effect": "تأثير المعالجة",
    "damage_severity": "شدة الضرر",

    "rectangular_spots": "بقع مستطيلة",
    "lower_canopy": "إصابة الجزء السفلي من النبات",
    "long_lesions": "آفات طويلة على الأوراق",
    "humid_weather": "طقس رطب",
    "blighted_areas": "مناطق أوراق تالفة",
    "mold_visible": "وجود عفن ظاهر",
    "purple_leaves": "تلون بنفسجي أو أحمر",
    "field_pattern": "نمط الإصابة في الحقل",
    "leaf_edge_burn": "احتراق حواف الأوراق",
    "older_leaves_more": "الأوراق القديمة أكثر تأثرًا",
    "visible_damage": "وجود ضرر ظاهر",
}


def localize_answer_key(key: str, language: str = "english") -> str:
    if language == "arabic":
        return ANSWER_KEY_TRANSLATIONS.get(key, key.replace("_", " "))
    return key.replace("_", " ")

def localize_label(label: str, language: str = "english") -> str:
    if label is None:
        return ""

    text = str(label)

    if language == "english":
        return text.replace("_", " ")

    data = LABEL_TRANSLATIONS.get(text)
    if data:
        return data.get("arabic", text.replace("_", " "))

    return text.replace("_", " ")