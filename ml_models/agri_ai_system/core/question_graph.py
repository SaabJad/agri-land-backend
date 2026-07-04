from typing import Dict, Any


QUESTION_GRAPH: Dict[str, Dict[str, Any]] = {
    # =========================================================
    # SHARED / GENERIC FOLLOW-UP NODES
    # =========================================================
    "symptom_start": {
        "id": "symptom_start",
        "question": "Are all plants affected or only part of the plot? (all/some/unknown)",
        "question_ar": "هل جميع النباتات متأثرة أم جزء من الحقل فقط؟ (الكل/بعضها/غير معروف)",
        "answer_type": "choice",
        "options": ["all", "some", "unknown"],
        "store_as": "affected_area",
        "next": "symptom_days_observed"
    },
    "symptom_days_observed": {
        "id": "symptom_days_observed",
        "question": "How many days ago did you first notice the issue? (number/unknown)",
        "question_ar": "منذ كم يوم لاحظت المشكلة لأول مرة؟ (رقم/غير معروف)",
        "answer_type": "number_or_unknown",
        "store_as": "days_observed",
        "next": "symptom_spread_rate"
    },
    "symptom_spread_rate": {
        "id": "symptom_spread_rate",
        "question": "Is the problem spreading quickly? (yes/no/unknown)",
        "question_ar": "هل تنتشر المشكلة بسرعة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "spread_rate",
        "next": "previous_treatment"
    },

    "insect_start": {
        "id": "insect_start",
        "question": "Did you directly see the insect or pest on the plant? (yes/no/unknown)",
        "question_ar": "هل رأيت الحشرة أو الآفة مباشرة على النبتة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "insect_seen",
        "next": "insect_days_observed"
    },
    "insect_days_observed": {
        "id": "insect_days_observed",
        "question": "How many days ago did you first notice this issue? (number/unknown)",
        "question_ar": "منذ كم يوم لاحظت هذه المشكلة لأول مرة؟ (رقم/غير معروف)",
        "answer_type": "number_or_unknown",
        "store_as": "days_observed",
        "next": "previous_treatment"
    },

    # =========================================================
    # TREATMENT HISTORY BRANCH
    # =========================================================
    "previous_treatment": {
        "id": "previous_treatment",
        "question": "Did you already apply any treatment? (yes/no/unknown)",
        "question_ar": "هل قمت بتطبيق أي معالجة سابقًا؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "previous_treatment",
        "follow_up_map": {
            "yes": "treatment_type",
            "no": "severity_check",
            "unknown": "severity_check"
        }
    },
    "treatment_type": {
        "id": "treatment_type",
        "question": "What type of treatment did you apply? (fungicide/insecticide/fertilizer/other/unknown)",
        "question_ar": "ما نوع المعالجة التي قمت بتطبيقها؟ (مبيد فطري/مبيد حشري/سماد/أخرى/غير معروف)",
        "answer_type": "choice",
        "options": ["fungicide", "insecticide", "fertilizer", "other", "unknown"],
        "store_as": "treatment_type",
        "next": "treatment_name"
    },
    "treatment_name": {
        "id": "treatment_name",
        "question": "What was the product or pesticide name?",
        "question_ar": "ما اسم المنتج أو المبيد الذي استخدمته؟",
        "answer_type": "text",
        "store_as": "treatment_name",
        "next": "treatment_method"
    },
    "treatment_method": {
        "id": "treatment_method",
        "question": "How was it applied? (spray/soil/seed/other/unknown)",
        "question_ar": "كيف تم تطبيق المعالجة؟ (رش/تربة/بذور/أخرى/غير معروف)",
        "answer_type": "choice",
        "options": ["spray", "soil", "seed", "other", "unknown"],
        "store_as": "treatment_method",
        "next": "treatment_effect"
    },
    "treatment_effect": {
        "id": "treatment_effect",
        "question": "Did you notice improvement after the treatment? (yes/no/not_sure)",
        "question_ar": "هل لاحظت تحسنًا بعد المعالجة؟ (نعم/لا/لست متأكدًا)",
        "answer_type": "choice",
        "options": ["yes", "no", "not_sure"],
        "store_as": "treatment_effect",
        "next": "severity_check"
    },

    # =========================================================
    # SEVERITY
    # =========================================================
    "severity_check": {
        "id": "severity_check",
        "question": "How severe does the problem look now? (low/moderate/high/unknown)",
        "question_ar": "ما درجة شدة المشكلة حاليًا؟ (خفيفة/متوسطة/شديدة/غير معروف)",
        "answer_type": "choice",
        "options": ["low", "moderate", "high", "unknown"],
        "store_as": "damage_severity",
        "next": None
    },

    # =========================================================
    # SYMPTOM-SPECIFIC NODES
    # =========================================================

    # ---------- Common Rust ----------
    "Common_Rust_1": {
        "id": "Common_Rust_1",
        "question": "Do you see many small rust-colored raised pustules on the leaves? (yes/no/unknown)",
        "question_ar": "هل ترى بثرات صغيرة وبارزة بلون الصدأ على أوراق الذرة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "rust_pustules",
        "next": "Common_Rust_2"
    },
    "Common_Rust_2": {
        "id": "Common_Rust_2",
        "question": "Did the issue start mostly on older/lower leaves, or on younger/upper leaves first?",
        "question_ar": "هل بدأت المشكلة غالبًا على الأوراق القديمة/السفلية، أم على الأوراق الأصغر/العلوية أولًا؟",
        "answer_type": "choice",
        "options": ["older_or_lower_leaves", "younger_or_upper_leaves", "both", "unknown"],
        "store_as": "lower_leaves_first",
        "next": "symptom_start"
    },

    # ---------- Gray Leaf Spot ----------
    "Gray_Leaf_Spot_1": {
        "id": "Gray_Leaf_Spot_1",
        "question": "Do the lesions look rectangular and limited by the leaf veins? (yes/no/unknown)",
        "question_ar": "هل تبدو الآفات مستطيلة الشكل ومحدودة بعروق الورقة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "rectangular_spots",
        "next": "Gray_Leaf_Spot_2"
    },
    "Gray_Leaf_Spot_2": {
        "id": "Gray_Leaf_Spot_2",
        "question": "Is the lower canopy more affected than the upper canopy? (yes/no/unknown)",
        "question_ar": "هل الجزء السفلي من المحصول أكثر تضررًا من الجزء العلوي؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "lower_canopy",
        "next": "symptom_start"
    },

    # ---------- Northern Leaf Blight ----------
    "Northern_Leaf_Blight_1": {
        "id": "Northern_Leaf_Blight_1",
        "question": "Do you see long cigar-shaped gray or tan lesions on the leaves? (yes/no/unknown)",
        "question_ar": "هل ترى آفات طويلة بشكل السيجار بلون رمادي أو بني فاتح على الأوراق؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "long_lesions",
        "next": "Northern_Leaf_Blight_2"
    },
    "Northern_Leaf_Blight_2": {
        "id": "Northern_Leaf_Blight_2",
        "question": "Has the weather recently been humid or favorable for leaf disease? (yes/no/unknown)",
        "question_ar": "هل كان الطقس مؤخرًا رطبًا أو ملائمًا لنمو أمراض الأوراق؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "humid_weather",
        "next": "symptom_start"
    },

    # ---------- Blight ----------
    "Blight_1": {
        "id": "Blight_1",
        "question": "Do you see larger dead or blighted leaf areas rather than small isolated spots? (yes/no/unknown)",
        "question_ar": "هل ترى مناطق ميتة أو متلفة كبيرة في الأوراق بدلاً من بقع صغيرة منفصلة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "blighted_areas",
        "next": "symptom_start"
    },

    # ---------- Mold ----------
    "Mold_1": {
        "id": "Mold_1",
        "question": "Do you see visible mold-like growth or surface fungal covering on the affected area? (yes/no/unknown)",
        "question_ar": "هل ترى نموًا فطريًا مرئيًا أو غطاءً فطريًا على سطح المنطقة المتضررة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "mold_visible",
        "next": "symptom_start"
    },

    # ---------- Phosphorus Deficiency ----------
    "Phosphorus_Deficiency_1": {
        "id": "Phosphorus_Deficiency_1",
        "question": "Do you see purple or reddish discoloration, especially on older leaves? (yes/no/unknown)",
        "question_ar": "هل ترى تلوّنًا أرجوانيًا أو أحمر، خاصةً على الأوراق القديمة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "purple_leaves",
        "next": "Phosphorus_Deficiency_2"
    },
    "Phosphorus_Deficiency_2": {
        "id": "Phosphorus_Deficiency_2",
        "question": "Is the issue appearing in patches across the field rather than random isolated spots? (yes/no/unknown)",
        "question_ar": "هل تظهر المشكلة في بقع موزعة عبر الحقل بدلاً من نقاط عشوائية منفصلة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "field_pattern",
        "next": "symptom_start"
    },

    # ---------- Potassium Deficiency ----------
    "Potassium_Deficiency_1": {
        "id": "Potassium_Deficiency_1",
        "question": "Do the leaf edges look yellowed or scorched first? (yes/no/unknown)",
        "question_ar": "هل تبدو حواف الأوراق صفراء أو محروقة في البداية؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "leaf_edge_burn",
        "next": "Potassium_Deficiency_2"
    },
    "Potassium_Deficiency_2": {
        "id": "Potassium_Deficiency_2",
        "question": "Are older leaves more affected than younger leaves? (yes/no/unknown)",
        "question_ar": "هل الأوراق القديمة أكثر تضررًا من الأوراق الأصغر؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "older_leaves_more",
        "next": "symptom_start"
    },

    # ---------- Healthy ----------
    "Healthy_1": {
        "id": "Healthy_1",
        "question": "Even though the model suggests healthy, do you still clearly see unusual spots, discoloration, or damage? (yes/no)",
        "question_ar": "رغم أن النموذج يُشير إلى صحة النبات، هل لا تزال ترى بقعًا أو تلوّنًا أو ضررًا غير عادي بوضوح؟ (نعم/لا)",
        "answer_type": "choice",
        "options": ["yes", "no"],
        "store_as": "visible_damage",
        "next": "symptom_start"
    },

    # =========================================================
    # INSECT-SPECIFIC NODES
    # =========================================================

    # ---------- Grasshopper ----------
    "grasshoper_1": {
        "id": "grasshoper_1",
        "question": "Do you see obvious chewing damage or holes in the leaves? (yes/no/unknown)",
        "question_ar": "هل ترى ضررًا واضحًا من المضغ أو ثقوبًا في الأوراق؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "chewing_damage",
        "next": "grasshoper_2"
    },
    "grasshoper_2": {
        "id": "grasshoper_2",
        "question": "Does the leaf tissue look eaten from the edges or in irregular pieces? (yes/no/unknown)",
        "question_ar": "هل يبدو أن نسيج الورقة مأكول من الحواف أو في قطع غير منتظمة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "irregular_leaf_loss",
        "next": "insect_start"
    },

    # ---------- Leaf Beetle ----------
    "leaf beetle_1": {
        "id": "leaf beetle_1",
        "question": "Do you see chewing holes or scraped leaf tissue? (yes/no/unknown)",
        "question_ar": "هل ترى ثقوب مضغ أو نسيج ورقي مكشوط؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "chewing_damage",
        "next": "leaf beetle_2"
    },
    "leaf beetle_2": {
        "id": "leaf beetle_2",
        "question": "Does the damage look like visible leaf feeding rather than discoloration or webbing? (yes/no/unknown)",
        "question_ar": "هل يبدو الضرر كتغذية واضحة على الأوراق بدلاً من تلوّن أو شبكة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "visible_leaf_feeding",
        "next": "insect_start"
    },

    # ---------- Weevil ----------
    "weevil_1": {
        "id": "weevil_1",
        "question": "Do you see chewing or notches on leaves or plant tissue? (yes/no/unknown)",
        "question_ar": "هل ترى أثار مضغ أو شقوقًا على الأوراق أو نسيج النبات؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "chewing_damage",
        "next": "weevil_2"
    },
    "weevil_2": {
        "id": "weevil_2",
        "question": "Does the damage look more like eaten tissue than yellow spotting or sticky residue? (yes/no/unknown)",
        "question_ar": "هل يبدو الضرر أشبه بأنسجة مأكولة بدلاً من بقع صفراء أو رواسب لزجة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "feeding_not_discoloration",
        "next": "insect_start"
    },

    # ---------- Earwig ----------
    "earwig_1": {
        "id": "earwig_1",
        "question": "Do you see chewing damage or irregular feeding marks on the plant? (yes/no/unknown)",
        "question_ar": "هل ترى ضررًا من المضغ أو علامات تغذية غير منتظمة على النبات؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "chewing_damage",
        "next": "insect_start"
    },

    # ---------- Aphids ----------
    "aphids_1": {
        "id": "aphids_1",
        "question": "Do you see clusters of small soft-bodied insects on leaves or stems? (yes/no/unknown)",
        "question_ar": "هل ترى مجموعات من الحشرات الصغيرة اللينة على الأوراق أو السيقان؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "colonies_present",
        "next": "aphids_2"
    },
    "aphids_2": {
        "id": "aphids_2",
        "question": "Do you notice sticky residue or honeydew on the leaves? (yes/no/unknown)",
        "question_ar": "هل تلاحظ رواسب لزجة أو ندوة عسل على الأوراق؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "sticky_honeydew",
        "next": "aphids_3"
    },
    "aphids_3": {
        "id": "aphids_3",
        "question": "Do the leaves look curled, weakened, or yellowed rather than chewed? (yes/no/unknown)",
        "question_ar": "هل تبدو الأوراق ملتفة أو ضعيفة أو صفراء بدلاً من مأكولة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "curling_yellowing",
        "next": "insect_start"
    },

    # ---------- Ants ----------
    "ants_1": {
        "id": "ants_1",
        "question": "Do you mainly see ant movement or activity around affected plants? (yes/no/unknown)",
        "question_ar": "هل ترى بشكل رئيسي حركة أو نشاط النمل حول النباتات المتضررة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "ant_activity",
        "next": "ants_2"
    },
    "ants_2": {
        "id": "ants_2",
        "question": "Do you also notice another insect problem near the same area, such as clustering or sticky residue? (yes/no/unknown)",
        "question_ar": "هل تلاحظ أيضًا مشكلة حشرية أخرى في نفس المنطقة، مثل تجمعات أو رواسب لزجة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "associated_insects",
        "next": "insect_start"
    },

    # ---------- Red Spider ----------
    "red spider_1": {
        "id": "red spider_1",
        "question": "Do you see yellow, pale, or speckled spotting on the leaves rather than chewing holes? (yes/no/unknown)",
        "question_ar": "هل ترى بقعًا صفراء أو شاحبة أو منقطة على الأوراق بدلاً من ثقوب مضغ؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "leaf_speckling",
        "next": "red spider_2"
    },
    "red spider_2": {
        "id": "red spider_2",
        "question": "Do you see fine webbing on the leaves or around the affected area? (yes/no/unknown)",
        "question_ar": "هل ترى شبكًا رفيعًا على الأوراق أو حول المنطقة المتضررة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "fine_webbing",
        "next": "red spider_3"
    },
    "red spider_3": {
        "id": "red spider_3",
        "question": "Do the leaves look bronzed, dry, or weakened rather than eaten? (yes/no/unknown)",
        "question_ar": "هل تبدو الأوراق نحاسية اللون أو جافة أو ضعيفة بدلاً من مأكولة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "leaf_bronzing_drying",
        "next": "insect_start"
    },

    # ---------- Fall Armyworm ----------
    "fall armyworm_1": {
        "id": "fall armyworm_1",
        "question": "Is the damage concentrated in the whorl or young central leaves? (yes/no/unknown)",
        "question_ar": "هل يتركز الضرر في قلب النبات أو في الأوراق المركزية الصغيرة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "whorl_damage",
        "next": "fall armyworm_2"
    },
    "fall armyworm_2": {
        "id": "fall armyworm_2",
        "question": "Do you see dark frass or waste material inside the whorl? (yes/no/unknown)",
        "question_ar": "هل ترى فضلات داكنة أو بقايا داخل قلب النبات؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "frass_present",
        "next": "fall armyworm_3"
    },
    "fall armyworm_3": {
        "id": "fall armyworm_3",
        "question": "Do the leaves show fresh feeding damage or ragged holes from active larval feeding? (yes/no/unknown)",
        "question_ar": "هل تظهر على الأوراق آثار تغذية حديثة أو ثقوب ممزقة بسبب يرقات نشطة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "active_larval_feeding",
        "next": "insect_start"
    },

    # ---------- Corn Worm ----------
    "corn worm_1": {
        "id": "corn worm_1",
        "question": "Is the main damage around ears, silks, or kernels? (yes/no/unknown)",
        "question_ar": "هل يتمركز الضرر الرئيسي حول الكيزان أو الأوبار أو الحبوب؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "ear_damage",
        "next": "corn worm_2"
    },
    "corn worm_2": {
        "id": "corn worm_2",
        "question": "Do you see frass or active larval feeding near the affected ear area? (yes/no/unknown)",
        "question_ar": "هل ترى فضلات حشرية أو تغذية يرقات نشطة بالقرب من منطقة الكوز المتضرر؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "frass_present",
        "next": "insect_start"
    },

    # ---------- Stem Borer ----------
    "stem borrer_1": {
        "id": "stem borrer_1",
        "question": "Do you suspect internal stem tunneling or holes in the stem? (yes/no/unknown)",
        "question_ar": "هل تشتبه في وجود أنفاق داخلية في الساق أو ثقوب فيها؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "stem_tunneling",
        "next": "stem borrer_2"
    },
    "stem borrer_2": {
        "id": "stem borrer_2",
        "question": "Do you see dead-heart symptoms or inner feeding damage rather than surface chewing? (yes/no/unknown)",
        "question_ar": "هل ترى أعراض قلب ميت أو ضرر تغذية داخلي بدلاً من مضغ سطحي؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "dead_heart_or_internal_damage",
        "next": "insect_start"
    },

    # ---------- Caterpillar ----------
    "catterpillar_1": {
        "id": "catterpillar_1",
        "question": "Do you see obvious chewing damage or eaten leaf tissue? (yes/no/unknown)",
        "question_ar": "هل ترى ضررًا واضحًا من المضغ أو نسيج ورقي مأكول؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "chewing_damage",
        "next": "catterpillar_2"
    },
    "catterpillar_2": {
        "id": "catterpillar_2",
        "question": "Do you see active larvae or fresh feeding signs such as frass? (yes/no/unknown)",
        "question_ar": "هل ترى يرقات نشطة أو علامات تغذية حديثة مثل الفضلات؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "active_larval_feeding",
        "next": "insect_start"
    },

    # ---------- Slug ----------
    "slug_1": {
        "id": "slug_1",
        "question": "Do you see slime trails or moist feeding marks on the leaves or nearby soil? (yes/no/unknown)",
        "question_ar": "هل ترى آثار مخاط أو علامات تغذية رطبة على الأوراق أو التربة المجاورة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "slime_trails",
        "next": "slug_2"
    },
    "slug_2": {
        "id": "slug_2",
        "question": "Does the damage look like irregular scraping or holes formed under moist conditions? (yes/no/unknown)",
        "question_ar": "هل يبدو الضرر كأنه كشط غير منتظم أو ثقوب تكوّنت في ظروف رطبة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "moist_irregular_damage",
        "next": "insect_start"
    },

    # ---------- Snail ----------
    "snail_1": {
        "id": "snail_1",
        "question": "Did you see snails, shells, or shell traces near the affected plants? (yes/no/unknown)",
        "question_ar": "هل رأيت حلزونات أو قواقع أو آثار قواقع بالقرب من النباتات المتضررة؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "shell_seen",
        "next": "snail_2"
    },
    "snail_2": {
        "id": "snail_2",
        "question": "Do you see slime trails or feeding marks consistent with snail activity? (yes/no/unknown)",
        "question_ar": "هل ترى آثار مخاط أو علامات تغذية تدل على نشاط الحلزون؟ (نعم/لا/غير معروف)",
        "answer_type": "choice",
        "options": ["yes", "no", "unknown"],
        "store_as": "slime_trails",
        "next": "insect_start"
    }
}


START_NODES = {
    "symptom": {
        "Common_Rust": "Common_Rust_1",
        "Gray_Leaf_Spot": "Gray_Leaf_Spot_1",
        "Northern_Leaf_Blight": "Northern_Leaf_Blight_1",
        "Blight": "Blight_1",
        "Mold": "Mold_1",
        "Phosphorus_Deficiency": "Phosphorus_Deficiency_1",
        "Potassium_Deficiency": "Potassium_Deficiency_1",
        "Healthy": "Healthy_1",
        "default": "symptom_start"
    },
    "insect": {
        "grasshoper": "grasshoper_1",
        "leaf beetle": "leaf beetle_1",
        "weevil": "weevil_1",
        "earwig": "earwig_1",
        "aphids": "aphids_1",
        "ants": "ants_1",
        "red spider": "red spider_1",
        "fall armyworm": "fall armyworm_1",
        "corn worm": "corn worm_1",
        "stem borrer": "stem borrer_1",
        "catterpillar": "catterpillar_1",
        "slug": "slug_1",
        "snail": "snail_1",
        "default": "insect_start"
    }
}
