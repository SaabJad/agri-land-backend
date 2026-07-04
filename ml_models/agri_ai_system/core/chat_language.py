# core/chat_language.py

QUESTION_TRANSLATIONS = {
    # -----------------------------
    # Gray Leaf Spot questions
    # -----------------------------
    "Do the lesions look rectangular and limited by the leaf veins? (yes/no/unknown)": {
        "arabic": "البقع مبينة مستطيلة ومحددة بعروق الورقة؟ (نعم/لا/غير معروف)",
        "both": "Do the lesions look rectangular and limited by the leaf veins? (yes/no/unknown)\nالبقع مبينة مستطيلة ومحددة بعروق الورقة؟ (نعم/لا/غير معروف)",
    },
    "Is the lower canopy more affected than the upper canopy? (yes/no/unknown)": {
        "arabic": "الجزء السفلي من النبات متأثر أكتر من الجزء العلوي؟ (نعم/لا/غير معروف)",
        "both": "Is the lower canopy more affected than the upper canopy? (yes/no/unknown)\nالجزء السفلي من النبات متأثر أكتر من الجزء العلوي؟ (نعم/لا/غير معروف)",
    },

    # -----------------------------
    # Common Rust questions
    # -----------------------------
    "Do you see many small rust-colored raised pustules on the leaves? (yes/no/unknown)": {
        "arabic": "شايف حبوب صغيرة لونها مثل الصدأ وبارزة شوي على أوراق الذرة؟ (نعم/لا/غير معروف)",
        "both": "Do you see many small rust-colored raised pustules on the leaves? (yes/no/unknown)\nشايف حبوب صغيرة لونها مثل الصدأ وبارزة شوي على أوراق الذرة؟ (نعم/لا/غير معروف)",
    },
    "Are the spots orange-brown or rust-colored? (yes/no/unknown)": {
        "arabic": "البقع لونها برتقالي مائل للبني أو مثل الصدأ؟ (نعم/لا/غير معروف)",
        "both": "Are the spots orange-brown or rust-colored? (yes/no/unknown)\nالبقع لونها برتقالي مائل للبني أو مثل الصدأ؟ (نعم/لا/غير معروف)",
    },
    "Are the pustules scattered on both sides of the leaves? (yes/no/unknown)": {
        "arabic": "الحبوب منتشرة على الجهتين من الورقة؟ (نعم/لا/غير معروف)",
        "both": "Are the pustules scattered on both sides of the leaves? (yes/no/unknown)\nالحبوب منتشرة على الجهتين من الورقة؟ (نعم/لا/غير معروف)",
    },

    # 🔥 IMPORTANT (THIS WAS MISSING)
    "Did the issue start mostly on older or lower leaves first? (yes/no/unknown)": {
        "arabic": "بلّشت المشكلة بالأوراق القديمة أو السفلية أول؟ (نعم/لا/غير معروف)",
        "both": "Did the issue start mostly on older or lower leaves first? (yes/no/unknown)\nبلّشت المشكلة بالأوراق القديمة أو السفلية أول؟ (نعم/لا/غير معروف)",
    },

    # -----------------------------
    # Blight questions
    # -----------------------------
    "Are the lesions long and cigar-shaped? (yes/no/unknown)": {
        "arabic": "البقع طويلة وشكلها مثل السيجار؟ (نعم/لا/غير معروف)",
        "both": "Are the lesions long and cigar-shaped? (yes/no/unknown)\nالبقع طويلة وشكلها مثل السيجار؟ (نعم/لا/غير معروف)",
    },
    "Do the lesions look gray-green or tan with dark borders? (yes/no/unknown)": {
        "arabic": "البقع لونها رمادي مخضر أو بني فاتح ومعها حواف غامقة؟ (نعم/لا/غير معروف)",
        "both": "Do the lesions look gray-green or tan with dark borders? (yes/no/unknown)\nالبقع لونها رمادي مخضر أو بني فاتح ومعها حواف غامقة؟ (نعم/لا/غير معروف)",
    },

    # -----------------------------
    # Nutrient deficiency questions
    # -----------------------------
    "Are the leaf edges yellowing or browning first? (yes/no/unknown)": {
        "arabic": "اصفرار أو احتراق الورقة بلّش من الأطراف؟ (نعم/لا/غير معروف)",
        "both": "Are the leaf edges yellowing or browning first? (yes/no/unknown)\nاصفرار أو احتراق الورقة بلّش من الأطراف؟ (نعم/لا/غير معروف)",
    },
    "Are older leaves more affected than younger leaves? (yes/no/unknown)": {
        "arabic": "الأوراق القديمة متأثرة أكتر من الجديدة؟ (نعم/لا/غير معروف)",
        "both": "Are older leaves more affected than younger leaves? (yes/no/unknown)\nالأوراق القديمة متأثرة أكتر من الجديدة؟ (نعم/لا/غير معروف)",
    },
    "Do you see purpling or reddish-purple color on leaves or stems? (yes/no/unknown)": {
        "arabic": "شايف لون بنفسجي أو أحمر بنفسجي على الأوراق أو الساق؟ (نعم/لا/غير معروف)",
        "both": "Do you see purpling or reddish-purple color on leaves or stems? (yes/no/unknown)\nشايف لون بنفسجي أو أحمر بنفسجي على الأوراق أو الساق؟ (نعم/لا/غير معروف)",
    },

    # -----------------------------
    # Insect / pest questions
    # -----------------------------
    "Do you see visible insects on the plant? (yes/no/unknown)": {
        "arabic": "شايف حشرات واضحة على النبتة؟ (نعم/لا/غير معروف)",
        "both": "Do you see visible insects on the plant? (yes/no/unknown)\nشايف حشرات واضحة على النبتة؟ (نعم/لا/غير معروف)",
    },
    "Do you see fine webbing on leaves or around the plant? (yes/no/unknown)": {
        "arabic": "شايف خيوط مثل العنكبوت على الأوراق أو حوالين النبتة؟ (نعم/لا/غير معروف)",
        "both": "Do you see fine webbing on leaves or around the plant? (yes/no/unknown)\nشايف خيوط مثل العنكبوت على الأوراق أو حوالين النبتة؟ (نعم/لا/غير معروف)",
    },
    "Do the leaves show tiny yellow or pale speckles? (yes/no/unknown)": {
        "arabic": "الأوراق فيها نقاط صغيرة صفراء أو باهتة؟ (نعم/لا/غير معروف)",
        "both": "Do the leaves show tiny yellow or pale speckles? (yes/no/unknown)\nالأوراق فيها نقاط صغيرة صفراء أو باهتة؟ (نعم/لا/غير معروف)",
    },
    "Do you see chewing damage or holes on the leaves? (yes/no/unknown)": {
        "arabic": "شايف ثقوب أو أكل على الأوراق؟ (نعم/لا/غير معروف)",
        "both": "Do you see chewing damage or holes on the leaves? (yes/no/unknown)\nشايف ثقوب أو أكل على الأوراق؟ (نعم/لا/غير معروف)",
    },

    # -----------------------------
    # General field condition questions
    # -----------------------------
    "Are all plants affected or only part of the plot? (all/some/unknown)": {
        "arabic": "كل النباتات متأثرة أو بس جزء من الحقل؟ (الكل/بعضها/غير معروف)",
        "both": "Are all plants affected or only part of the plot? (all/some/unknown)\nكل النباتات متأثرة أو بس جزء من الحقل؟ (الكل/بعضها/غير معروف)",
    },
    "How many days ago did you first notice the issue? (number/unknown)": {
        "arabic": "من كم يوم لاحظت المشكلة لأول مرة؟ (رقم/غير معروف)",
        "both": "How many days ago did you first notice the issue? (number/unknown)\nمن كم يوم لاحظت المشكلة لأول مرة؟ (رقم/غير معروف)",
    },
    "Is the problem spreading quickly? (yes/no/unknown)": {
        "arabic": "المشكلة عم تنتشر بسرعة؟ (نعم/لا/غير معروف)",
        "both": "Is the problem spreading quickly? (yes/no/unknown)\nالمشكلة عم تنتشر بسرعة؟ (نعم/لا/غير معروف)",
    },
    "Did you already apply any treatment? (yes/no/unknown)": {
        "arabic": "طبّقت أي علاج قبل هلأ؟ (نعم/لا/غير معروف)",
        "both": "Did you already apply any treatment? (yes/no/unknown)\nطبّقت أي علاج قبل هلأ؟ (نعم/لا/غير معروف)",
    },
    "How severe does the problem look now? (low/moderate/high/unknown)": {
        "arabic": "قدّيش المشكلة مبينة قوية هلأ؟ (خفيفة/متوسطة/شديدة/غير معروف)",
        "both": "How severe does the problem look now? (low/moderate/high/unknown)\nقدّيش المشكلة مبينة قوية هلأ؟ (خفيفة/متوسطة/شديدة/غير معروف)",
    },
}


def localize_question(question: str, language: str) -> str:
    # Accept raw "ar"/"en" codes as well as normalized "arabic"/"english"
    if language in ("english", "en"):
        return question
    lookup = "arabic" if language == "ar" else language

    translation = QUESTION_TRANSLATIONS.get(question)

    if not translation:
        return question

    return translation.get(lookup, question)


def localize_prompt(text: str, language: str) -> str:
    prompts = {
        "How would you like to answer? (text/voice):": {
            "arabic": "كيف بدك تجاوب؟ اكتب نص أو صوت:",
            "both": "How would you like to answer? (text/voice):\nكيف بدك تجاوب؟ اكتب نص أو صوت:",
        },
        "Invalid choice. Please enter 'text' or 'voice'.": {
            "arabic": "خيار غير صالح. اكتب نص أو صوت.",
            "both": "Invalid choice. Please enter text or voice.\nخيار غير صالح. اكتب نص أو صوت.",
        },
    }

    if language == "english":
        return text

    return prompts.get(text, {}).get(language, text)