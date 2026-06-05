# -*- coding: utf-8 -*-

TRANSLATIONS = {
    "en": {
        "treatment_type": "What type of treatment did you apply?",
        "treatment_name": "What was the product or pesticide name?",
        "treatment_method": "How was it applied?",
        "treatment_effect": "Did you notice improvement after the treatment?",

        "monitor": "Continue close monitoring to assess disease progression.",
        "no_retreatment": "Avoid immediate retreatment if the condition is improving.",

        "warning_1": "Follow locally approved pesticide guidelines.",
        "warning_2": "Avoid unnecessary spraying if the issue is limited.",

        "reason_1": "The symptoms match Common Rust patterns.",
        "reason_2": "Environmental conditions support disease development."
    },

    "ar": {
        "treatment_type": "ما نوع المعالجة التي قمت بتطبيقها؟",
        "treatment_name": "ما اسم المنتج أو المبيد المستخدم؟",
        "treatment_method": "كيف تم تطبيق المعالجة؟",
        "treatment_effect": "هل لاحظت تحسنًا بعد المعالجة؟",

        "monitor": "استمر في المراقبة الدقيقة لتقييم تطور الحالة.",
        "no_retreatment": "تجنب إعادة المعالجة فورًا إذا كانت الحالة تتحسن.",

        "warning_1": "يجب اتباع الإرشادات المحلية المعتمدة لاستخدام المبيدات.",
        "warning_2": "تجنب الرش غير الضروري إذا كانت المشكلة محدودة.",

        "reason_1": "تتطابق الأعراض مع نمط صدأ الذرة الشائع.",
        "reason_2": "تدعم الظروف البيئية تطور المرض."
    }
}


def t(key, lang="en"):
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, key)