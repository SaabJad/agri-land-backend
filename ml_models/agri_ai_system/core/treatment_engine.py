import json
from pathlib import Path
from typing import Any, Dict, List


RULES_PATH = Path(__file__).resolve().parent.parent / "mock_data" / "treatment_rules.json"

PEST_LIKE_SYMPTOM_LABELS = {
    "Leaf_Beetle",
    "Red_spider",
    "sticky_insect",
    "yellow_striped_flea_beetle",
}


def load_treatment_rules() -> Dict[str, Any]:
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _growth_stage_comment(growth_stage: str) -> str:
    if growth_stage.startswith("V"):
        return (
            f"The crop is currently at growth stage {growth_stage}, which is still within the vegetative period. "
            f"At this stage, continued leaf damage can reduce plant vigor and affect later crop development, "
            f"so early monitoring and timely intervention are important if the issue remains active."
        )
    if growth_stage.startswith("R"):
        return (
            f"The crop is currently at growth stage {growth_stage}, which means it is already in the reproductive period. "
            f"At this stage, plant stress can affect grain development more directly, so management decisions should be made carefully and promptly."
        )
    return (
        f"The crop is currently at growth stage {growth_stage}. "
        f"This stage should be considered when deciding how urgent the intervention needs to be."
    )


def _severity_comment(severity: str) -> str:
    if severity == "high":
        return (
            "The reported severity is high, which suggests the issue is already affecting a substantial part of the crop or causing notable damage."
        )
    if severity == "moderate":
        return (
            "The reported severity is moderate, which suggests the issue is important enough to monitor closely and may require intervention if it continues to spread."
        )
    return (
        "The reported severity is still low, so careful monitoring may be enough if the issue is not expanding."
    )


def _weather_comment(weather: Dict[str, Any]) -> str:
    humidity = weather.get("humidity", "unknown")
    rainfall = weather.get("rainfall", "unknown")
    return (
        f"Recent field context includes humidity around {humidity} percent and rainfall around {rainfall}. "
        f"These conditions can influence how quickly some problems develop and how closely the plot should be monitored."
    )


def _treatment_branch(answers: Dict[str, Any]) -> str:
    previous = answers.get("previous_treatment", "unknown")
    effect = answers.get("treatment_effect", "unknown")

    if previous == "no":
        return "no_previous_treatment"
    if previous == "yes" and effect == "no":
        return "previous_treatment_no_improvement"
    if previous == "yes" and effect == "yes":
        return "previous_treatment_improved"
    return "default"


def _treatment_history_comment(answers: Dict[str, Any]) -> str:
    previous = answers.get("previous_treatment", "unknown")

    if previous == "no":
        return (
            "No previous treatment was reported, so the recommendation focuses on confirmation, monitoring, and deciding the most suitable first intervention."
        )

    if previous == "yes":
        treatment_type = answers.get("treatment_type", "unknown")
        treatment_method = answers.get("treatment_method", "unknown")
        effect = answers.get("treatment_effect", "unknown")

        if effect == "no":
            return (
                f"A previous {treatment_type} treatment was already applied using the {treatment_method} method, "
                f"but the farmer reported no clear improvement. This suggests the issue may still be active, "
                f"the product may not have matched the real cause, or the application may not have been fully effective."
            )

        if effect == "yes":
            return (
                f"A previous {treatment_type} treatment was already applied using the {treatment_method} method, "
                f"and the farmer reported some improvement. This suggests the issue may already be partially controlled, "
                f"so immediate retreatment may not be necessary unless symptoms continue to spread."
            )

        return (
            "A previous treatment was reported, but its outcome remains uncertain. "
            "The next decision should therefore depend on whether the issue is still active in the field."
        )

    return (
        "Treatment history is uncertain, so the recommendation focuses on current field confirmation before escalation."
    )


def _special_pest_like_symptom_rule(
    context: Dict[str, Any],
    answers: Dict[str, Any],
    severity: str
) -> Dict[str, Any]:
    growth_stage = context.get("growthStage", "unknown")
    weather = context.get("weather", {})
    return {
        "title": "Possible pest-related symptom detected",
        "actions": [
            "Inspect the affected plants closely for visible insects, eggs, webbing, or chewing signs.",
            "Run the insect diagnosis path with a closer image if the farmer believes a pest is directly involved.",
            "Delay final pesticide choice until pest presence is confirmed more clearly."
        ],
        "treatment": [
            "Move to the insect diagnosis branch before selecting a treatment product."
        ],
        "warnings": [
            "The current output appears pest-related even though it came from the symptom branch, so an additional check is recommended."
        ],
        "reasoning": [
            "The symptom output suggests that the visible plant pattern may actually be associated with pest activity rather than a purely foliar symptom.",
            _growth_stage_comment(growth_stage),
            _severity_comment(severity),
            _treatment_history_comment(answers),
            _weather_comment(weather),
        ]
    }


def _generic_rule(
    prediction: str,
    diagnosis_type: str,
    context: Dict[str, Any],
    answers: Dict[str, Any],
    severity: str
) -> Dict[str, Any]:
    growth_stage = context.get("growthStage", "unknown")
    weather = context.get("weather", {})

    if diagnosis_type == "symptom":
        return {
            "title": f"General symptom management for {prediction}",
            "actions": [
                "Monitor the issue across several plants and compare how widespread it is becoming.",
                "Capture a closer and clearer image if uncertainty remains high.",
                "Use local agronomic guidance before taking any chemical action."
            ],
            "treatment": [
                "Do not select treatment until the issue is confirmed more clearly."
            ],
            "warnings": [
                "This case does not yet have a specific treatment rule, so the recommendation remains general."
            ],
            "reasoning": [
                f"The model suggested {prediction}, but a general symptom-management path was used because no class-specific rule has been defined yet.",
                _growth_stage_comment(growth_stage),
                _severity_comment(severity),
                _treatment_history_comment(answers),
                _weather_comment(weather),
            ]
        }

    return {
        "title": f"General insect management for {prediction}",
        "actions": [
          "Inspect the plot carefully and confirm whether the suspected insect is still active.",
          "Estimate how many plants are affected and whether the issue is spreading.",
          "Use field observations together with local pest-management recommendations before deciding on treatment."
        ],
        "treatment": [
          "Select an insecticide only if infestation is confirmed and management threshold is justified.",
          "Use only locally approved products and follow the approved label."
        ],
        "warnings": [
          "Avoid immediate treatment decisions when field activity and spread are not yet clear."
        ],
        "reasoning": [
          f"The model suggested {prediction}, but a more general insect-management path was used because there is no class-specific rule yet for this insect.",
          _growth_stage_comment(growth_stage),
          _severity_comment(severity),
          _treatment_history_comment(answers),
          _weather_comment(weather),
        ]
    }


def _build_treatment_lines(rule: Dict[str, Any]) -> List[str]:
    treatment_block = rule.get("treatment", {})
    trigger = treatment_block.get("trigger", "unknown")
    products = treatment_block.get("products", [])
    instructions = treatment_block.get("instructions", [])

    lines: List[str] = []

    if trigger == "not_needed":
        lines.extend(instructions)
        return lines

    if trigger == "move_to_insect_path":
        lines.extend(instructions)
        return lines

    if trigger:
        lines.append(f"Trigger: {trigger.replace('_', ' ')}.")

    if products:
        lines.append("Recommended treatment options include:")
        for p in products:
            lines.append(p)

    if instructions:
        lines.append("Treatment instructions:")
        for instr in instructions:
            lines.append(instr)

    return lines


# =========================================================
# LANGUAGE / LOCALIZATION HELPERS
# =========================================================

def _is_arabic(response_language: str) -> bool:
    return response_language in {"arabic", "ar"}

def _is_both(response_language: str) -> bool:
    return response_language == "both"

def _display_text(english: str, arabic: str, response_language: str) -> str:
    if _is_arabic(response_language):
        return arabic
    if _is_both(response_language):
        return f"{english}\n{arabic}"
    return english

def _localize_value(value: Any, response_language: str) -> str:
    text = str(value)
    if response_language == "english":
        return text

    direct = {
        "Suspected Common Rust management": "إدارة حالة يُشتبه بأنها صدأ الذرة الشائع",
        "Possible pest-related symptom detected": "إدارة حالة يُشتبه بأنها مرتبطة بآفة أو حشرة",
        "Inspect several plants across the plot and check whether rust-colored pustules are localized or spreading upward in the canopy.": "افحص عدة نباتات في الحقل وتحقق مما إذا كانت البثرات بلون الصدأ محدودة في منطقة معينة أو تنتشر نحو الأجزاء العلوية من النبات.",
        "Prioritize protection of healthy leaf area if the disease is becoming more visible across multiple plants.": "أعطِ الأولوية لحماية المساحة الورقية السليمة إذا أصبح المرض ظاهرًا على عدة نباتات.",
        "Reassess the plot again within about 5 to 7 days to check whether disease pressure is increasing.": "أعد تقييم الحقل خلال 5 إلى 7 أيام تقريبًا للتحقق مما إذا كان ضغط المرض يزداد.",
        "Continue close monitoring to see whether the disease remains stable or begins spreading again.": "استمر في المراقبة الدقيقة لمعرفة ما إذا كان المرض مستقرًا أو بدأ بالانتشار مجددًا.",
        "Avoid immediate retreatment if disease pressure appears reduced after the earlier application.": "تجنب إعادة المعالجة فورًا إذا بدا أن ضغط المرض قد انخفض بعد التطبيق السابق.",
        "Recommended treatment options include:": "تشمل خيارات المعالجة المقترحة:",
        "Treatment instructions:": "تعليمات المعالجة:",
        "Trigger: confirmed and spreading.": "يُستخدم العلاج عند تأكيد الحالة ووجود انتشار.",
        "Trigger: increasing disease pressure.": "يُستخدم العلاج عند ازدياد ضغط المرض.",
        "Trigger: not needed.": "لا توجد حاجة مباشرة للعلاج.",
        "Triazole or strobilurin fungicide group (use a locally approved maize product)": "مبيد فطري من مجموعة الترايازول أو الستروبيلورين، مع استخدام منتج معتمد محليًا للذرة فقط.",
        "Example active ingredients depend on local registration": "تعتمد أمثلة المواد الفعالة على التسجيل والاعتماد المحلي.",
        "Use a locally approved fungicide only if disease pressure is increasing and healthy leaf area is being lost.": "استخدم مبيدًا فطريًا معتمدًا محليًا فقط إذا كان ضغط المرض يزداد وكانت المساحة الورقية السليمة تتناقص.",
        "Apply according to the approved label rate and timing for maize in your country.": "طبّق المنتج وفق الجرعة والتوقيت المعتمدين على الملصق الرسمي للذرة في بلدك.",
        "Avoid repeated use of the same mode of action without agronomic justification.": "تجنب تكرار استخدام نفس آلية التأثير دون مبرر زراعي واضح.",
        "Do not choose a fungicide only from the chatbot output; local agronomic guidance and approved labels should still be followed.": "لا تختر مبيدًا فطريًا اعتمادًا على مخرجات المساعد فقط؛ يجب اتباع الإرشادات الزراعية المحلية والملصقات الرسمية المعتمدة.",
        "If the disease is still light and localized, monitoring may be more appropriate than immediate spraying.": "إذا كان المرض لا يزال خفيفًا ومحدود الانتشار، فقد تكون المراقبة أنسب من الرش الفوري.",
        "Inspect the affected plants closely for visible insects, eggs, webbing, or chewing signs.": "افحص النباتات المتأثرة بدقة للتحقق من وجود حشرات مرئية أو بيوض أو خيوط أو علامات قضم.",
        "Run the insect diagnosis path with a closer image if the farmer believes a pest is directly involved.": "شغّل مسار تشخيص الحشرات بصورة أقرب إذا كان المزارع يعتقد أن آفة حشرية متورطة مباشرة.",
        "Delay final pesticide choice until pest presence is confirmed more clearly.": "أجّل اختيار المبيد النهائي إلى حين تأكيد وجود الآفة بشكل أوضح.",
        "Move to the insect diagnosis branch before selecting a treatment product.": "انتقل إلى مسار تشخيص الحشرات قبل اختيار منتج علاجي.",
        "The current output appears pest-related even though it came from the symptom branch, so an additional check is recommended.": "تبدو النتيجة الحالية مرتبطة بآفة رغم أنها صدرت من مسار الأعراض، لذلك يُنصح بإجراء تحقق إضافي.",
        "The symptom output suggests that the visible plant pattern may actually be associated with pest activity rather than a purely foliar symptom.": "تشير نتيجة الأعراض إلى أن النمط الظاهر على النبات قد يكون مرتبطًا بنشاط آفة، وليس عرضًا ورقيًا فقط.",
    }

    if text in direct:
        return _display_text(text, direct[text], response_language)

    # Dynamic fallback translations
    if text.startswith("Trigger: "):
        value = text.replace("Trigger: ", "").strip().rstrip(".")
        ar = f"شرط استخدام العلاج: {value.replace('_', ' ')}."
        return _display_text(text, ar, response_language)

    if text.startswith("General symptom management for "):
        pred = text.replace("General symptom management for ", "")
        return _display_text(text, f"إرشادات عامة لإدارة أعراض {pred}", response_language)

    if text.startswith("General insect management for "):
        pred = text.replace("General insect management for ", "")
        return _display_text(text, f"إرشادات عامة لإدارة حشرة {pred}", response_language)

    if text.startswith("Management guidance for "):
        pred = text.replace("Management guidance for ", "")
        return _display_text(text, f"إرشادات إدارة الحالة لـ {pred}", response_language)

    if text.startswith("The crop is currently at growth stage "):
        # Used for V/R/unknown growth-stage comments
        return _display_text(text, _growth_stage_comment_ar_from_en(text), response_language)

    if text.startswith("The reported severity is high"):
        return _display_text(text, "الشدة المبلغ عنها مرتفعة، وهذا يشير إلى أن المشكلة تؤثر بالفعل على جزء كبير من المحصول أو تسبب ضررًا ملحوظًا.", response_language)

    if text.startswith("The reported severity is moderate"):
        return _display_text(text, "الشدة المبلغ عنها متوسطة، وهذا يعني أن الحالة تستحق مراقبة دقيقة وقد تحتاج إلى تدخل إذا استمر انتشارها.", response_language)

    if text.startswith("The reported severity is still low"):
        return _display_text(text, "الشدة المبلغ عنها لا تزال منخفضة، لذلك قد تكون المراقبة الدقيقة كافية إذا لم تكن المشكلة تتوسع.", response_language)

    if text.startswith("Recent field context includes humidity around "):
        return _display_text(text, _weather_comment_ar_from_en(text), response_language)

    if text.startswith("No previous treatment was reported"):
        return _display_text(text, "لم يتم الإبلاغ عن أي معالجة سابقة، لذلك تركز التوصية على التأكد من الحالة والمراقبة واختيار أول تدخل مناسب عند الحاجة.", response_language)

    if text.startswith("A previous ") and "no clear improvement" in text:
        return _display_text(text, "تم الإبلاغ عن معالجة سابقة، لكن لم يظهر تحسن واضح. قد يشير ذلك إلى أن المشكلة ما زالت نشطة، أو أن المنتج لم يكن مناسبًا للسبب الحقيقي، أو أن طريقة التطبيق لم تكن فعالة بما يكفي.", response_language)

    if text.startswith("A previous ") and "some improvement" in text:
        return _display_text(text, "تم الإبلاغ عن معالجة سابقة مع وجود بعض التحسن. قد يعني ذلك أن الحالة أصبحت تحت السيطرة جزئيًا، لذلك لا يُنصح بإعادة المعالجة فورًا إلا إذا استمر انتشار الأعراض.", response_language)

    if text.startswith("A previous treatment was reported"):
        return _display_text(text, "تم الإبلاغ عن معالجة سابقة، لكن نتيجتها غير مؤكدة. لذلك يجب أن يعتمد القرار التالي على ما إذا كانت المشكلة لا تزال نشطة في الحقل.", response_language)

    if text.startswith("Treatment history is uncertain"):
        return _display_text(text, "تاريخ المعالجة غير مؤكد، لذلك تركز التوصية على تأكيد الحالة الحالية في الحقل قبل التصعيد.", response_language)

    if text.startswith("The current maize variety is "):
        variety = text.replace("The current maize variety is ", "").split(",")[0]
        return _display_text(text, f"الصنف الحالي للذرة هو {variety}، لذلك يجب تفسير أداء الحقل وقابلية الإصابة ضمن سياق المزرعة المحلي.", response_language)

    if text.startswith("The visible pattern is consistent with Common Rust"):
        return _display_text(text, "النمط المرئي يتوافق مع صدأ الذرة الشائع، خاصة عند الإبلاغ عن بثرات مرتفعة بلون الصدأ وبداية الأعراض على الأوراق السفلية.", response_language)

    if text.startswith("The model suggested "):
        return _display_text(text, "اقترح النموذج هذا التشخيص، وتم استخدام مسار إدارة عام لأن قاعدة علاج مخصصة لهذه الفئة لم تُعرّف بعد.", response_language)

    return text

def _growth_stage_comment_ar_from_en(text: str) -> str:
    # Extract growth stage between phrase and comma/period when possible
    stage = "غير معروف"
    marker = "growth stage "
    if marker in text:
        rest = text.split(marker, 1)[1]
        stage = rest.split(",", 1)[0].split(".", 1)[0].strip()
    if stage.startswith("V"):
        return f"المحصول حاليًا في مرحلة النمو {stage}، وهي ضمن المرحلة الخضرية. في هذه المرحلة، قد يؤدي استمرار ضرر الأوراق إلى تقليل قوة النبات والتأثير في تطوره لاحقًا، لذلك تُعد المراقبة المبكرة والتدخل في الوقت المناسب مهمين إذا بقيت المشكلة نشطة."
    if stage.startswith("R"):
        return f"المحصول حاليًا في مرحلة النمو {stage}، أي أنه ضمن المرحلة التكاثرية. في هذه المرحلة، قد يؤثر الإجهاد النباتي بشكل مباشر أكثر في تطور الحبوب، لذلك يجب اتخاذ قرارات الإدارة بحذر وفي الوقت المناسب."
    return f"المحصول حاليًا في مرحلة النمو {stage}. يجب أخذ هذه المرحلة بعين الاعتبار عند تحديد مدى الحاجة إلى التدخل."

def _weather_comment_ar_from_en(text: str) -> str:
    # Keep simple and robust
    return "تتضمن بيانات الحقل الحديثة رطوبة وهطول أمطار مسجلين. يمكن لهذه الظروف أن تؤثر في سرعة تطور بعض المشكلات ومدى الحاجة إلى مراقبة الحقل عن قرب."

def _localize_plan(plan: Dict[str, Any], response_language: str) -> Dict[str, Any]:
    if response_language == "english":
        return plan

    return {
        "title": _localize_value(plan.get("title", ""), response_language),
        "actions": [_localize_value(x, response_language) for x in plan.get("actions", [])],
        "treatment": [_localize_value(x, response_language) for x in plan.get("treatment", [])],
        "warnings": [_localize_value(x, response_language) for x in plan.get("warnings", [])],
        "reasoning": [_localize_value(x, response_language) for x in plan.get("reasoning", [])],
    }

def generate_treatment_plan(
    prediction: str,
    diagnosis_type: str,
    context: Dict[str, Any],
    answers: Dict[str, Any],
    confidence: float,
    severity: str,
    response_language: str = "english",
) -> Dict[str, Any]:

    rules = load_treatment_rules()

    # 🔹 Special case (pest-like symptom)
    if diagnosis_type == "symptom" and prediction in PEST_LIKE_SYMPTOM_LABELS:
        raw_plan = _special_pest_like_symptom_rule(context, answers, severity)
        return _localize_plan(raw_plan, response_language)

    # 🔹 Load rules
    crop_rules = rules.get(diagnosis_type, {})
    rule = crop_rules.get(prediction)

    # 🔹 Fallback (no rule found)
    if rule is None:
        raw_plan = _generic_rule(
            prediction,
            diagnosis_type,
            context,
            answers,
            severity
        )
        return _localize_plan(raw_plan, response_language)

    # 🔹 Branch logic
    branch = _treatment_branch(answers)

    actions = rule.get("actions", {}).get(branch)
    if not actions:
        actions = rule.get("actions", {}).get("default", [])

    warnings = rule.get("warnings", {}).get("default", [])
    treatment_lines = _build_treatment_lines(rule)

    # 🔹 Context
    growth_stage = context.get("growthStage", "unknown")
    variety = context.get("variety", "unknown")
    weather = context.get("weather", {})

    # 🔹 Reasoning
    reasoning = [
        rule.get("reasoning_intro", f"The model suggested {prediction}."),
        _growth_stage_comment(growth_stage),
        _severity_comment(severity),
        _treatment_history_comment(answers),
        _weather_comment(weather),
        f"The current maize variety is {variety}, so field performance and susceptibility should also be interpreted in the local farm context."
    ]

    # 🔹 Build RAW plan first
    raw_plan = {
        "title": rule.get("title", f"Management guidance for {prediction}"),
        "actions": actions,
        "treatment": treatment_lines,
        "warnings": warnings,
        "reasoning": reasoning
    }

    # 🔥 FINAL STEP (THIS WAS MISSING / WRONG BEFORE)
    return _localize_plan(raw_plan, response_language)