from typing import Optional
from core.label_language import localize_label, localize_answer_key
from core.chat_state import ChatState

def localize_plan_text(text: str, response_language: str) -> str:
    """
    Localizes treatment-plan text for final printing/speaking.
    This is kept as a safety layer, even if treatment_engine already returns Arabic.
    """
    if response_language == "english":
        return text

    translations = {
        "Suspected Common Rust management": "إدارة حالة يُشتبه بأنها صدأ الذرة الشائع",
        "Possible pest-related symptom detected": "إدارة حالة يُشتبه بأنها مرتبطة بآفة أو حشرة",
        "Continue close monitoring to see whether the disease remains stable or begins spreading again.": "استمر في المراقبة الدقيقة لمعرفة ما إذا كان المرض مستقرًا أو بدأ بالانتشار مجددًا.",
        "Avoid immediate retreatment if disease pressure appears reduced after the earlier application.": "تجنب إعادة المعالجة فورًا إذا بدا أن ضغط المرض قد انخفض بعد التطبيق السابق.",
        "Recommended treatment options include:": "تشمل خيارات المعالجة المقترحة:",
        "Treatment instructions:": "تعليمات المعالجة:",
        "Trigger: confirmed and spreading.": "يُستخدم العلاج عند تأكيد الحالة ووجود انتشار.",
        "Triazole or strobilurin fungicide group (use a locally approved maize product)": "مبيد فطري من مجموعة الترايازول أو الستروبيلورين، مع استخدام منتج معتمد محليًا للذرة فقط.",
        "Example active ingredients depend on local registration": "تعتمد أمثلة المواد الفعالة على التسجيل والاعتماد المحلي.",
        "Use a locally approved fungicide only if disease pressure is increasing and healthy leaf area is being lost.": "استخدم مبيدًا فطريًا معتمدًا محليًا فقط إذا كان ضغط المرض يزداد وكانت المساحة الورقية السليمة تتناقص.",
        "Apply according to the approved label rate and timing for maize in your country.": "طبّق المنتج وفق الجرعة والتوقيت المعتمدين على الملصق الرسمي للذرة في بلدك.",
        "Avoid repeated use of the same mode of action without agronomic justification.": "تجنب تكرار استخدام نفس آلية التأثير دون مبرر زراعي واضح.",
        "Do not choose a fungicide only from the chatbot output; local agronomic guidance and approved labels should still be followed.": "لا تختر مبيدًا فطريًا اعتمادًا على مخرجات المساعد فقط؛ يجب اتباع الإرشادات الزراعية المحلية والملصقات الرسمية المعتمدة.",
        "If the disease is still light and localized, monitoring may be more appropriate than immediate spraying.": "إذا كان المرض لا يزال خفيفًا ومحدود الانتشار، فقد تكون المراقبة أنسب من الرش الفوري.",
    }

    translated = translations.get(text, text)

    if response_language == "both" and translated != text:
        return f"{text}\n{translated}"

    return translated


def localize_node_question(node: dict, response_language: str) -> str:
    """
    Uses question_ar from question_graph.py when Arabic is selected.
    Falls back to chat_language.localize_question for older nodes.
    """
    english_question = node.get("question", "")
    arabic_question = node.get("question_ar")

    # Accept both "ar" and "arabic" so raw frontend codes never fall through to English
    _is_arabic = response_language in ("arabic", "ar")
    if _is_arabic and arabic_question:
        return arabic_question

    _is_both = response_language == "both"
    if _is_both and arabic_question:
        return f"{english_question}\n{arabic_question}"

    return localize_question(english_question, response_language)


from core.question_engine import (
    get_start_node,
    get_next_askable_node,
    get_next_node_id,
    normalize_answer,
)
from core.confidence_engine import (
    refine_confidence,
    estimate_severity,
    final_assessment_label,
)
from core.treatment_engine import generate_treatment_plan
from core.voice import VoiceAssistant
from core.differential_engine import (
    should_use_top2_differential,
    get_top2_classes,
    initialize_top2_scores,
    get_top2_differential_questions,
    apply_top2_effects,
    get_top2_winner,
    get_top2_final_confidence,
    rank_top2,
)
from core.chat_language import localize_question, localize_prompt


def output_assistant_message(
    text: str,
    assistant_mode: str,
    voice_assistant: Optional[VoiceAssistant],
) -> None:
    print(f"\n{text}")

    if assistant_mode == "voice" and voice_assistant is not None:
        voice_assistant.speak(text)


def normalize_mode_choice(mode: str) -> str:
    mode = mode.strip().lower()

    if mode in {"text", "t", "نص", "كتابة", "كتابه"}:
        return "text"

    if mode in {"voice", "v", "صوت", "صوتي"}:
        return "voice"

    return ""


def ask_user_answer_mode(response_language: str = "english") -> str:
    while True:
        prompt = localize_prompt(
            "How would you like to answer? (text/voice):",
            response_language,
        )

        mode = input(f"{prompt} ").strip()
        normalized_mode = normalize_mode_choice(mode)

        if normalized_mode in {"text", "voice"}:
            return normalized_mode

        print(
            localize_prompt(
                "Invalid choice. Please enter 'text' or 'voice'.",
                response_language,
            )
        )


def get_user_answer(
    voice_assistant: Optional[VoiceAssistant] = None,
    response_language: str = "english",
) -> str:
    answer_mode = ask_user_answer_mode(response_language=response_language)

    if answer_mode == "voice":
        if voice_assistant is None:
            if response_language == "arabic":
                print("وضع الصوت غير متاح. سيتم استخدام الكتابة.")
            elif response_language == "both":
                print("Voice mode is not available. Falling back to text. / وضع الصوت غير متاح. سيتم استخدام الكتابة.")
            else:
                print("Voice mode is not available. Falling back to text.")
            return input("> ").strip()

        while True:
            if response_language == "arabic":
               voice_choice = input("استخدم ملف صوتي أم الميكروفون؟ (ملف/ميكروفون): ").strip().lower()
            elif response_language == "both":
                voice_choice = input("Use audio file or microphone? / استخدم ملف صوتي أم ميكروفون؟ (file/mic): ").strip().lower()
            else:
                voice_choice = input("Use audio file or microphone? (file/mic): ").strip().lower()

            if voice_choice in {"file", "ملف"}:
                if response_language == "arabic":
                    audio_path = input("أدخل مسار الملف الصوتي: ").strip()
                elif response_language == "both":
                    audio_path = input("Enter audio file path / أدخل مسار الملف الصوتي: ").strip()
                else:
                    audio_path = input("Enter audio file path: ").strip()

                text = voice_assistant.transcribe_audio_file(audio_path)
                print(f"[Transcribed raw]: {text}")
                return text

            elif voice_choice in {"mic", "microphone", "مايك", "ميكروفون", "الميكروفون"}:
                temp_path = "temp_answer.wav"

                if response_language == "arabic":
                    duration = input("مدة التسجيل بالثواني (الافتراضي 5): ").strip()
                elif response_language == "both":
                    duration = input("Recording duration in seconds / مدة التسجيل بالثواني (default 5): ").strip()
                else:
                    duration = input("Recording duration in seconds (default 5): ").strip()

                if not duration:
                    duration = 5
                else:
                    try:
                        duration = int(duration)
                    except ValueError:
                        duration = 5

                voice_assistant.record_microphone(temp_path, duration_seconds=duration)
                text = voice_assistant.transcribe_audio_file(temp_path)
                print(f"[Transcribed raw]: {text}")
                return text

            else:
                if response_language == "arabic":
                   print("خيار غير صالح. الرجاء إدخال ملف أو ميكروفون.")
                elif response_language == "both":
                    print("Invalid choice. Please enter file or mic. / خيار غير صالح. الرجاء إدخال file أو mic.")
                else:
                    print("Invalid choice. Please enter 'file' or 'mic'.")

    return input("> ").strip()


def ask_assistant_output_mode(enable_voice: bool, response_language: str = "english") -> str:
    if not enable_voice:
        return "text"

    while True:
        if response_language == "arabic":
            prompt = "كيف يجب أن يتواصل المساعد خلال الجلسة؟ (نص/صوت): "
            invalid = "خيار غير صالح. الرجاء إدخال نص أو صوت."
        elif response_language == "both":
            prompt = (
                "How should the assistant communicate for the full session? (text/voice):\n"
                "كيف يجب أن يتواصل المساعد خلال الجلسة؟ (نص/صوت): "
            )
            invalid = (
                "Invalid choice. Please enter text or voice.\n"
                "خيار غير صالح. الرجاء إدخال نص أو صوت."
            )
        else:
            prompt = "How should the assistant communicate for the full session? (text/voice): "
            invalid = "Invalid choice. Please enter 'text' or 'voice'."

        mode = input(prompt).strip()
        normalized_mode = normalize_mode_choice(mode)

        if normalized_mode in {"text", "voice"}:
            return normalized_mode

        print(invalid)


def build_intro_message(state: ChatState, response_language: str) -> str:
    label = localize_label(state.prediction, response_language)

    english = (
        f"The image suggests possible {state.prediction} "
        f"with initial confidence {state.initial_confidence:.4f}. "
        f"I need a few follow-up details before suggesting the best action."
    )

    lebanese = (
        f"الصورة بتدل إنو في احتمال تكون المشكلة هي {label} "
        f"وبثقة أولية {state.initial_confidence:.4f}. "
        "بدي اسألك كم سؤال قبل ما أعطيك أفضل توصية."
    )

    if response_language == "arabic":
        return lebanese

    if response_language == "both":
        return f"{english}\n\n{lebanese}"

    return english


def build_top2_intro(class_a: str, class_b: str, response_language: str) -> str:
    english = (
        f"The top two possible issues are {class_a} and {class_b}. "
        f"I will ask a few short questions to distinguish between them."
    )

    arabic = (
        f"أقرب احتمالين هما {class_a} و {class_b}. "
        "سأطرح بعض الأسئلة القصيرة للتمييز بينهما."
    )

    if response_language == "arabic":
        return arabic

    if response_language == "both":
        return f"{english}\n\n{arabic}"

    return english


def build_top2_result_message(final_prediction: str, response_language: str) -> str:
    english = f"Based on your answers, the more likely issue is {final_prediction}."
    arabic = f"بناءً على إجاباتك، الاحتمال الأقرب هو {final_prediction}."

    if response_language == "arabic":
        return arabic

    if response_language == "both":
        return f"{english}\n\n{arabic}"

    return english


def run_chatbot(
    detection_result: dict,
    classification_result: dict,
    diagnosis_type: str,
    enable_voice: bool = False,
    response_language: str = "english",
) -> ChatState:
    context = detection_result["context"]
    output = classification_result["result"]

    voice_assistant = VoiceAssistant() if enable_voice else None
    assistant_mode = ask_assistant_output_mode(
        enable_voice=enable_voice,
        response_language=response_language,
    )

    state = ChatState(
        plot_id=detection_result["plotId"],
        context=context,
        diagnosis_type=diagnosis_type,
        prediction=output["prediction"],
        initial_confidence=output["confidence"],
        detection_confidence=detection_result["detection"]["confidence"],
        top3=output.get("top3", []),
        source=output.get("source", ""),
        note=output.get("note", ""),
    )

    if response_language == "arabic":
        header = "=== مساعد المحادثة ==="
    elif response_language == "both":
        header = "=== CHATBOT ASSISTANT / مساعد المحادثة ==="
    else:
        header = "=== CHATBOT ASSISTANT ==="

    output_assistant_message(header, "text", None)
    output_assistant_message(
        build_intro_message(state, response_language),
        assistant_mode,
        voice_assistant,
    )

    use_differential = should_use_top2_differential(state.top3)

    if use_differential:
        top2 = get_top2_classes(state.top3)

        if top2 is not None:
            class_a, class_b = top2
            state.candidate_scores = initialize_top2_scores(state.top3)

            output_assistant_message(
                build_top2_intro(class_a, class_b, response_language),
                assistant_mode,
                voice_assistant,
            )

            differential_questions = get_top2_differential_questions(
                diagnosis_type=state.diagnosis_type,
                class_a=class_a,
                class_b=class_b,
            )

            for dq in differential_questions:
                localized_question = localize_question(dq["question"], response_language)

                output_assistant_message(
                    localized_question,
                    assistant_mode,
                    voice_assistant,
                )

                raw_answer = get_user_answer(
                    voice_assistant=voice_assistant,
                    response_language=response_language,
                )
                normalized = normalize_answer(raw_answer, dq["answer_type"])
                print(f"[Normalized answer]: {normalized}")

                state.remember_answer(dq["store_as"], normalized)

                state.candidate_scores = apply_top2_effects(
                    candidate_scores=state.candidate_scores,
                    question=dq,
                    normalized_answer=str(normalized),
                )

            state.candidate_ranked = rank_top2(state.candidate_scores)
            state.final_prediction = get_top2_winner(
                candidate_scores=state.candidate_scores,
                fallback_prediction=state.prediction,
            )

            output_assistant_message(
                build_top2_result_message(state.final_prediction, response_language),
                assistant_mode,
                voice_assistant,
            )
    else:
        state.final_prediction = state.prediction

    start_node_id = get_start_node(diagnosis_type, state.final_prediction)
    next_node = get_next_askable_node(state, start_node_id)

    while next_node is not None:
        state.current_node_id = next_node["id"]
        state.mark_node_asked(next_node["id"])

        localized_question = localize_node_question(next_node, response_language)

        output_assistant_message(
            localized_question,
            assistant_mode,
            voice_assistant,
        )

        raw_answer = get_user_answer(
            voice_assistant=voice_assistant,
            response_language=response_language,
        )
        normalized = normalize_answer(raw_answer, next_node["answer_type"])
        print(f"[Normalized answer]: {normalized}")

        state.remember_answer(next_node["store_as"], normalized)

        next_node_id = get_next_node_id(state, next_node, normalized)
        next_node = get_next_askable_node(state, next_node_id)

    base_refined = refine_confidence(
        prediction=state.final_prediction,
        diagnosis_type=state.diagnosis_type,
        initial_confidence=state.initial_confidence,
        answers=state.answers,
    )

    if state.candidate_scores:
        diff_refined = get_top2_final_confidence(
            candidate_scores=state.candidate_scores,
            fallback_confidence=base_refined,
        )
        state.updated_confidence = max(base_refined, diff_refined)
    else:
        state.updated_confidence = base_refined

    state.severity = estimate_severity(state.answers)
    state.final_assessment = final_assessment_label(state.updated_confidence)

    state.treatment_plan = generate_treatment_plan(
        prediction=state.final_prediction,
        diagnosis_type=state.diagnosis_type,
        context=state.context,
        answers=state.answers,
        confidence=state.updated_confidence,
        severity=state.severity,
        response_language=response_language,
    )

    state.answers["_assistant_mode"] = assistant_mode
    state.answers["_voice_enabled"] = enable_voice
    state.answers["_response_language"] = response_language

    return state

def clean_text_for_voice(text: str) -> str:
    """
    Removes console formatting that TTS reads badly:
    ===, bullet marks, underscores, brackets, repeated blank lines.
    """
    replacements = {
        "===": "",
        "---": "",
        "- ": "",
        "_": " ",
        "{": "",
        "}": "",
        "[": "",
        "]": "",
        "(": "",
        ")": "",
        "`": "",
    }

    cleaned = text
    for old, new in replacements.items():
        cleaned = cleaned.replace(old, new)

    lines = []
    for line in cleaned.splitlines():
        line = line.strip()
        if not line:
            continue
        lines.append(line)

    return "\n".join(lines)

def print_chatbot_summary(state: ChatState) -> None:
    assistant_mode = state.answers.get("_assistant_mode", "text")
    response_language = state.answers.get("_response_language", "english")
    voice_assistant = VoiceAssistant() if assistant_mode == "voice" else None

    def L(value):
        return localize_label(str(value), response_language)

    def clean_text_for_voice(text: str) -> str:
        replacements = {
            "===": "",
            "---": "",
            "- ": "",
            "_": " ",
            "{": "",
            "}": "",
            "[": "",
            "]": "",
            "(": "",
            ")": "",
            "`": "",
        }

        cleaned = text
        for old, new in replacements.items():
            cleaned = cleaned.replace(old, new)

        lines_for_voice = []
        for line in cleaned.splitlines():
            line = line.strip()
            if line:
                lines_for_voice.append(line)

        return "\n".join(lines_for_voice)

    plan = state.treatment_plan or {}
    title = plan.get("title", "N/A")
    actions = plan.get("actions", [])
    treatment = plan.get("treatment", [])
    warnings = plan.get("warnings", [])
    reasoning = plan.get("reasoning", [])

    lines = []

    if response_language == "arabic":
        lines.append("=== ملخص التشخيص النهائي ===")
        lines.append(f"رقم الحقل: {state.plot_id}")
        lines.append(f"نوع التشخيص: {L(state.diagnosis_type)}")
        lines.append(f"أول توقع للنموذج: {L(state.prediction)}")
        lines.append(f"التشخيص النهائي: {L(state.final_prediction)}")
        lines.append(f"الثقة الأولية: {state.initial_confidence:.4f}")
        lines.append(f"الثقة بعد التحديث: {state.updated_confidence:.4f}")
        lines.append(f"مستوى التقييم: {L(state.final_assessment)}")
        lines.append(f"الشدة المقدّرة: {L(state.severity)}")

        lines.append("")
        lines.append("إجابات المزارع:")
        for key, value in state.answers.items():
            if key.startswith("_"):
                continue
            localized_key = localize_answer_key(key, response_language)
            localized_value = L(value)
            lines.append(f"- {localized_key}: {localized_value}")

        lines.append("")
        lines.append("خطة الإجراء المقترحة:")
        lines.append(f"العنوان: {title}")

        lines.append("")
        lines.append("الإجراءات:")
        for action in actions:
            lines.append(f"- {localize_plan_text(action, response_language)}")

        lines.append("")
        lines.append("العلاج:")
        for item in treatment:
            lines.append(f"- {localize_plan_text(item, response_language)}")

        lines.append("")
        lines.append("التحذيرات:")
        for warning in warnings:
            lines.append(f"- {localize_plan_text(warning, response_language)}")

        lines.append("")
        lines.append("سبب التوصية:")
        for item in reasoning:
            lines.append(f"- {localize_plan_text(item, response_language)}")

    else:
        lines.append("=== CHATBOT FINAL SUMMARY ===")
        lines.append(f"Plot ID: {state.plot_id}")
        lines.append(f"Diagnosis type: {L(state.diagnosis_type)}")
        lines.append(f"Initial top prediction: {L(state.prediction)}")
        lines.append(f"Final predicted class: {L(state.final_prediction)}")
        lines.append(f"Initial confidence: {state.initial_confidence:.4f}")
        lines.append(f"Updated confidence: {state.updated_confidence:.4f}")
        lines.append(f"Assessment level: {L(state.final_assessment)}")
        lines.append(f"Estimated severity: {L(state.severity)}")

        lines.append("")
        lines.append("Farmer answers:")
        for key, value in state.answers.items():
            if key.startswith("_"):
                continue
            localized_key = localize_answer_key(key, response_language)
            localized_value = L(value)
            lines.append(f"- {localized_key}: {localized_value}")

        lines.append("")
        lines.append("Recommended action plan:")
        lines.append(f"Title: {title}")

        lines.append("")
        lines.append("Actions:")
        for action in actions:
            lines.append(f"- {action}")

        lines.append("")
        lines.append("Treatment:")
        for item in treatment:
            lines.append(f"- {item}")

        lines.append("")
        lines.append("Warnings:")
        for warning in warnings:
            lines.append(f"- {warning}")

        lines.append("")
        lines.append("Reasoning:")
        for item in reasoning:
            lines.append(f"- {item}")

    final_summary_text = "\n".join(lines)

    print("\n" + final_summary_text)

    if assistant_mode == "voice" and voice_assistant is not None:
        try:
            voice_text = clean_text_for_voice(final_summary_text)
            voice_assistant.speak(voice_text)
        except Exception as e:
            print(f"[VOICE ERROR] Failed while speaking final summary: {e}")