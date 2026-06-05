from core.pipeline import detect_corn_only, classify_selected_model
from core.chatbot import run_chatbot, print_chatbot_summary
from core.advisory_engine import build_advisory_context, answer_followup_question
from core.response_language import get_response_language_from_user
from core.voice import VoiceAssistant

def yes_input(value: str) -> bool:
    value = value.strip().lower()
    return value in {
        "yes", "y",
        "نعم", "اي", "إي", "اه", "أه",
        "eh", "ee", "e",
        "صحيح", "تمام"
    }

def print_detection_result(result, response_language="english"):
    if response_language == "arabic":
        print("\n=== نتيجة الكشف ===")
        print(f"تم اكتشاف الذرة: {result['detection']['is_corn']}")
        print(f"ثقة الكشف: {result['detection']['confidence']:.4f}")
        print(f"إحداثيات التحديد: {result['detection']['bbox']}")
        print("تم اكتشاف الذرة بنجاح.")

    elif response_language == "both":
        print("\n=== DETECTION RESULT / نتيجة الكشف ===")
        print(f"Corn detected / تم اكتشاف الذرة: {result['detection']['is_corn']}")
        print(f"Detection confidence / ثقة الكشف: {result['detection']['confidence']:.4f}")
        print(f"Bounding box / إحداثيات التحديد: {result['detection']['bbox']}")
        print(f"{result['message']} / تم اكتشاف الذرة بنجاح.")

    else:
        print("\n=== DETECTION RESULT ===")
        print(f"Corn detected: {result['detection']['is_corn']}")
        print(f"Detection confidence: {result['detection']['confidence']:.4f}")
        print(f"Bounding box: {result['detection']['bbox']}")
        print(result["message"])


def print_classification_result(diagnosis_type, result, response_language="english"):
    output = result["result"]

    if response_language == "arabic":
        print(f"\n=== نتيجة {diagnosis_type.upper()} ===")
        print(f"التوقع: {output['prediction']}")
        print(f"الثقة: {output['confidence']:.4f}")

        if "source" in output:
            print(f"مصدر النموذج: {output['source']}")

        if "top3" in output:
            print("أفضل 3 نتائج:")
            for i, item in enumerate(output["top3"], start=1):
                print(f"  {i}. {item['class']}: {item['confidence']:.4f}")

        if "note" in output:
            print(f"ملاحظة: {output['note']}")

        print("تم التشخيص بنجاح.")

    elif response_language == "both":
        print(f"\n=== {diagnosis_type.upper()} RESULT / نتيجة التشخيص ===")
        print(f"Prediction / التوقع: {output['prediction']}")
        print(f"Confidence / الثقة: {output['confidence']:.4f}")

        if "source" in output:
            print(f"Model source / مصدر النموذج: {output['source']}")

        if "top3" in output:
            print("Top-3 / أفضل 3 نتائج:")
            for i, item in enumerate(output["top3"], start=1):
                print(f"  {i}. {item['class']}: {item['confidence']:.4f}")

        if "note" in output:
            print(f"Note / ملاحظة: {output['note']}")

        print(f"{result['message']} / تم التشخيص بنجاح.")

    else:
        print(f"\n=== {diagnosis_type.upper()} RESULT ===")
        print(f"Prediction: {output['prediction']}")
        print(f"Confidence: {output['confidence']:.4f}")

        if "source" in output:
            print(f"Model source: {output['source']}")

        if "top3" in output:
            print("Top-3:")
            for i, item in enumerate(output["top3"], start=1):
                print(f"  {i}. {item['class']}: {item['confidence']:.4f}")

        if "note" in output:
            print(f"Note: {output['note']}")

        print(result["message"])


def build_recommendation_object(chatbot_state):
    treatment_plan = chatbot_state.treatment_plan or {}

    return {
        "title": treatment_plan.get("title", ""),
        "actions": treatment_plan.get("actions", []),
        "treatment": treatment_plan.get("treatment", []),
        "warnings": treatment_plan.get("warnings", []),
        "reasoning": treatment_plan.get("reasoning", []),
    }


def build_diagnosis_result_object(chatbot_state):
    return {
        "diagnosisType": chatbot_state.diagnosis_type,
        "initialPrediction": chatbot_state.prediction,
        "initialConfidence": chatbot_state.initial_confidence,
        "finalPrediction": chatbot_state.final_prediction or chatbot_state.prediction,
        "finalConfidence": chatbot_state.updated_confidence or chatbot_state.initial_confidence,
        "assessmentLevel": chatbot_state.final_assessment,
        "severity": chatbot_state.severity,
        "top3": chatbot_state.top3,
    }


def ask_voice_enabled(response_language="english"):
    if response_language == "arabic":
        answer = input("\هل تريد تفعيل الصوت؟ (نعم/لا): ").strip()
    elif response_language == "both":
        answer = input("\nEnable voice functionality? / هل تريد تفعيل الصوت؟ (yes/no): ").strip()
    else:
        answer = input("\nEnable voice functionality? (yes/no): ").strip()

    return yes_input(answer)


def print_advisory_intro(response_language="english"):
    if response_language == "arabic":
        print("\n=== وضع الأسئلة الاستشارية ===")
        print("يمكنك الآن طرح أسئلة إضافية حول التشخيص والتوصية.")
        print("أمثلة:")
        print("- لماذا هذا التشخيص؟")
        print("- لماذا هذا العلاج؟")
        print("- ماذا لو انتظرت 3 أيام؟")
        print("- ماذا لو لم أفعل شيئاً؟")
        print("- ما الآثار الجانبية؟")
        print("- هل يمكنني الري بعد العلاج؟")
        print("- هل السماد يكفي؟")
        print("- هل يمكن أن يساعد Mancozeb هنا؟")
        print("اكتب q للخروج.\n")

    elif response_language == "both":
        print("\n=== ADVISORY FOLLOW-UP MODE / وضع الأسئلة الاستشارية ===")
        print("You can now ask follow-up questions about this diagnosis and recommendation.")
        print("يمكنك الآن طرح أسئلة إضافية حول التشخيص والتوصية.")
        print("Examples / أمثلة:")
        print("- Why do you think this is Gray Leaf Spot? / لماذا هذا التشخيص؟")
        print("- Why this treatment? / لماذا هذا العلاج؟")
        print("- What if I wait 3 days? / ماذا لو انتظرت 3 أيام؟")
        print("- What if I do nothing? / ماذا لو لم أفعل شيئاً؟")
        print("- Can I irrigate after this? / هل يمكنني الري بعد العلاج؟")
        print("- Can fertilizer solve this? / هل السماد يكفي؟")
        print("- Can Mancozeb help here? / هل يمكن أن يساعد Mancozeb هنا؟")
        print("Type q to exit / اكتب q للخروج.\n")

    else:
        print("\n=== ADVISORY FOLLOW-UP MODE ===")
        print("You can now ask follow-up questions about this diagnosis and recommendation.")
        print("Examples:")
        print("- Why do you think this is Gray Leaf Spot?")
        print("- Why this treatment?")
        print("- What if I wait 3 days?")
        print("- What if I do nothing?")
        print("- What are the side effects?")
        print("- What precautions should I take?")
        print("- Can I irrigate after this?")
        print("- Can fertilizer solve this?")
        print("- Can Mancozeb help here?")
        print("Type 'q' to exit.\n")


from core.voice import VoiceAssistant

def run_advisory_followup_mode(chatbot_state, response_language):
    advisory_context = build_advisory_context(
        plot_context=chatbot_state.context,
        diagnosis_result=build_diagnosis_result_object(chatbot_state),
        farmer_answers=chatbot_state.answers,
        recommendation=build_recommendation_object(chatbot_state),
    )

    assistant_mode = chatbot_state.answers.get("_assistant_mode", "text")
    voice_assistant = VoiceAssistant() if assistant_mode == "voice" else None

    print_advisory_intro(response_language)

    while True:
        # =====================================================
        # ASK USER HOW THEY WANT TO ASK THE Q&A QUESTION
        # =====================================================
        if assistant_mode == "voice":
            if response_language == "arabic":
                question_mode = input("كيف تريد طرح السؤال؟ (نص/صوت): ").strip().lower()
            else:
                question_mode = input("How would you like to ask? (text/voice): ").strip().lower()

            if question_mode in {"صوت", "voice", "v"}:
                temp_path = "temp_advisory_question.wav"

                if response_language == "arabic":
                    duration = input("مدة التسجيل بالثواني (الافتراضي 5): ").strip()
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
                user_question = voice_assistant.transcribe_audio_file(temp_path).strip()
                print(f"[Transcribed question]: {user_question}")

            else:
                if response_language == "arabic":
                    user_question = input("سؤالك: ").strip()
                else:
                    user_question = input("Your question: ").strip()

        else:
            if response_language == "arabic":
                user_question = input("سؤالك: ").strip()
            else:
                user_question = input("Your question: ").strip()

        # =====================================================
        # EMPTY / EXIT
        # =====================================================
        if not user_question:
            if response_language == "arabic":
                print("الرجاء إدخال سؤال أو كتابة q للخروج.")
            else:
                print("Please enter a question or type q to exit.")
            continue

        if user_question.lower() in {"q", "quit", "exit", "خروج"}:
            if response_language == "arabic":
                print("تم الخروج من وضع الأسئلة الاستشارية.")
            else:
                print("Exiting advisory follow-up mode.")
            break

        # =====================================================
        # GET ANSWER
        # =====================================================
        response = answer_followup_question(
            user_question=user_question,
            advisory_context=advisory_context,
            pesticide_catalog_path="mock_data/pesticide_catalog.json",
            response_language=response_language,
        )

        answer_text = response["answer"]

        if response_language == "arabic":
            print("\n--- الإجابة الاستشارية ---")
        else:
            print("\n--- ADVISORY ANSWER ---")

        print(answer_text)

        # =====================================================
        # SPEAK ANSWER IF SESSION IS VOICE
        # =====================================================
        if assistant_mode == "voice" and voice_assistant is not None:
            try:
                voice_assistant.speak(answer_text)
            except Exception as e:
                print(f"[VOICE ERROR] Failed to speak advisory answer: {e}")

        print(f"\n[Normalized question]: {response.get('normalized_question', '')}")
        print(f"[Intent]: {response.get('intent', 'unknown')}")

        uncertainty_note = response.get("uncertainty_note", "")
        if uncertainty_note:
            print(f"[Note]: {uncertainty_note}")

        recognized_product = response.get("entities", {}).get("recognized_product")
        if recognized_product:
            print(f"[Recognized product]: {recognized_product.get('name', 'unknown')}")

        print()


def execute_diagnosis_flow(detection_result, diagnosis_type, response_language):
    crop = detection_result["detection"]["crop"]
    classification_result = classify_selected_model(crop, diagnosis_type)

    if classification_result["status"] == "success":
        print_classification_result(diagnosis_type, classification_result, response_language)

        enable_voice = ask_voice_enabled(response_language)

        chatbot_state = run_chatbot(
            detection_result=detection_result,
            classification_result=classification_result,
            diagnosis_type=diagnosis_type,
            enable_voice=enable_voice,
            response_language=response_language,
        )

        print_chatbot_summary(chatbot_state)
        run_advisory_followup_mode(chatbot_state, response_language)
        return True

    if classification_result["status"] == "need_closer_image":
        print_classification_result(diagnosis_type, classification_result, response_language)
        return classification_result

    if response_language == "arabic":
        print(classification_result.get("message", "حدث خطأ في التشخيص."))
    elif response_language == "both":
        print(classification_result.get("message", "Diagnosis error.") + " / حدث خطأ في التشخيص.")
    else:
        print(classification_result["message"])

    return False


def main():
    response_language = get_response_language_from_user()

    if response_language == "arabic":
        plot_id = input("أدخل رقم الحقل (الافتراضي P01): ").strip()
        image_path = input("أدخل مسار الصورة: ").strip()
    elif response_language == "both":
        plot_id = input("Enter plot ID / أدخل رقم الحقل (default P01): ").strip()
        image_path = input("Enter image path / أدخل مسار الصورة: ").strip()
    else:
        plot_id = input("Enter plot ID (default P01): ").strip()
        image_path = input("Enter image path: ").strip()

    if not plot_id:
        plot_id = "P01"
    plot_id = plot_id.upper()

    detection_result = detect_corn_only(image_path, plot_id)

    if detection_result["status"] == "error":
        if response_language == "arabic":
            print("\n=== خطأ ===")
        elif response_language == "both":
            print("\n=== ERROR / خطأ ===")
        else:
            print("\n=== ERROR ===")
        print(detection_result["message"])
        return

    if detection_result["status"] == "not_corn":
        if response_language == "arabic":
            print("\n=== النتيجة ===")
            print("لم يتم اكتشاف الذرة في الصورة.")
        elif response_language == "both":
            print("\n=== RESULT / النتيجة ===")
            print(f"{detection_result['message']} / لم يتم اكتشاف الذرة في الصورة.")
        else:
            print("\n=== RESULT ===")
            print(detection_result["message"])
        return

    print_detection_result(detection_result, response_language)

    while True:
        if response_language == "arabic":
            diagnosis_prompt = "\nأي نوع تشخيص تريد؟ (symptom/insect, q للخروج): "
        elif response_language == "both":
            diagnosis_prompt = "\nWhich diagnosis would you like? / أي نوع تشخيص تريد؟ (symptom/insect, q to exit): "
        else:
            diagnosis_prompt = "\nWhich diagnosis would you like? (symptom/insect, q to exit): "

        diagnosis_type = input(diagnosis_prompt).strip().lower()

        if diagnosis_type == "q":
            if response_language == "arabic":
                print("تم الخروج.")
            elif response_language == "both":
                print("Exiting. / تم الخروج.")
            else:
                print("Exiting.")
            return

        if diagnosis_type not in {"symptom", "insect"}:
            if response_language == "arabic":
                print("خيار غير صالح. الرجاء إدخال symptom أو insect أو q.")
            elif response_language == "both":
                print("Invalid choice. Please enter symptom, insect, or q. / خيار غير صالح.")
            else:
                print("Invalid choice. Please enter 'symptom', 'insect', or 'q'.")
            continue

        flow_result = execute_diagnosis_flow(
            detection_result=detection_result,
            diagnosis_type=diagnosis_type,
            response_language=response_language,
        )

        if flow_result is True:
            return

        if isinstance(flow_result, dict) and flow_result.get("status") == "need_closer_image":
            while True:
                if response_language == "arabic":
                    new_image_path = input("\nأدخل مسار صورة أوضح أو q للخروج: ").strip()
                elif response_language == "both":
                    new_image_path = input("\nEnter a closer image path / أدخل مسار صورة أوضح (or q): ").strip()
                else:
                    new_image_path = input("\nEnter a closer image path (or q to exit): ").strip()

                if new_image_path.lower() == "q":
                    if response_language == "arabic":
                        print("تم الخروج.")
                    elif response_language == "both":
                        print("Exiting. / تم الخروج.")
                    else:
                        print("Exiting.")
                    return

                new_detection_result = detect_corn_only(new_image_path, plot_id)

                if new_detection_result["status"] == "error":
                    if response_language == "arabic":
                        print("\n=== خطأ ===")
                    elif response_language == "both":
                        print("\n=== ERROR / خطأ ===")
                    else:
                        print("\n=== ERROR ===")
                    print(new_detection_result["message"])
                    continue

                if new_detection_result["status"] == "not_corn":
                    if response_language == "arabic":
                        print("\n=== النتيجة ===")
                        print("لم يتم اكتشاف الذرة في الصورة.")
                    elif response_language == "both":
                        print("\n=== RESULT / النتيجة ===")
                        print(f"{new_detection_result['message']} / لم يتم اكتشاف الذرة في الصورة.")
                    else:
                        print("\n=== RESULT ===")
                        print(new_detection_result["message"])
                    continue

                print_detection_result(new_detection_result, response_language)

                retry_flow_result = execute_diagnosis_flow(
                    detection_result=new_detection_result,
                    diagnosis_type=diagnosis_type,
                    response_language=response_language,
                )

                if retry_flow_result is True:
                    return

                if not (
                    isinstance(retry_flow_result, dict)
                    and retry_flow_result.get("status") == "need_closer_image"
                ):
                    break


if __name__ == "__main__":
    main()