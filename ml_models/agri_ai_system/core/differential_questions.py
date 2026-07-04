from typing import Dict, List, Any


TOP2_DIFFERENTIAL_QUESTIONS: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
    "symptom": {
        ("Common_Rust", "Gray_Leaf_Spot"): [
            {
                "id": "rust_vs_gls_1",
                "question": "Do you see small rust-colored raised pustules on the leaves? (yes/no/unknown)",
                "question_ar": "هل ترى بثرات صغيرة مرتفعة بلون الصدأ على الأوراق؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_rust_pustules",
                "effects": {
                    "yes": {"Common_Rust": 0.20, "Gray_Leaf_Spot": -0.08},
                    "no": {"Common_Rust": -0.12}
                }
            },
            {
                "id": "rust_vs_gls_2",
                "question": "Do the lesions look rectangular and limited by leaf veins? (yes/no/unknown)",
                "question_ar": "هل تبدو الآفات مستطيلة ومحدودة بعروق الورقة؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_rectangular_lesions",
                "effects": {
                    "yes": {"Gray_Leaf_Spot": 0.20, "Common_Rust": -0.06},
                    "no": {"Gray_Leaf_Spot": -0.10}
                }
            }
        ],

        ("Gray_Leaf_Spot", "Northern_Leaf_Blight"): [
            {
                "id": "gls_vs_nlb_1",
                "question": "Do the lesions look rectangular and limited by leaf veins? (yes/no/unknown)",
                "question_ar": "هل تبدو الآفات مستطيلة ومحدودة بعروق الورقة؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_rectangular_lesions",
                "effects": {
                    "yes": {"Gray_Leaf_Spot": 0.20, "Northern_Leaf_Blight": -0.08},
                    "no": {"Gray_Leaf_Spot": -0.10}
                }
            },
            {
                "id": "gls_vs_nlb_2",
                "question": "Do you see long cigar-shaped gray or tan lesions? (yes/no/unknown)",
                "question_ar": "هل ترى آفات طويلة بشكل السيجار بلون رمادي أو بني؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_cigar_lesions",
                "effects": {
                    "yes": {"Northern_Leaf_Blight": 0.20, "Gray_Leaf_Spot": -0.08},
                    "no": {"Northern_Leaf_Blight": -0.10}
                }
            }
        ],

        ("Common_Rust", "Blight"): [
            {
                "id": "rust_vs_blight_1",
                "question": "Do you see many small rust-colored raised spots rather than large dead patches? (yes/no/unknown)",
                "question_ar": "هل ترى بقعًا صغيرة كثيرة مرتفعة بلون الصدأ بدلاً من بقع كبيرة ميتة؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_rust_vs_blight_pattern",
                "effects": {
                    "yes": {"Common_Rust": 0.18, "Blight": -0.08},
                    "no": {"Blight": 0.12}
                }
            }
        ],

        ("Phosphorus_Deficiency", "Potassium_Deficiency"): [
            {
                "id": "p_vs_k_1",
                "question": "Do you see purple or reddish discoloration, especially on older leaves? (yes/no/unknown)",
                "question_ar": "هل ترى تلوّنًا أرجوانيًا أو أحمر، خاصةً على الأوراق القديمة؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_purple_reddish",
                "effects": {
                    "yes": {"Phosphorus_Deficiency": 0.20, "Potassium_Deficiency": -0.05},
                    "no": {"Phosphorus_Deficiency": -0.10}
                }
            },
            {
                "id": "p_vs_k_2",
                "question": "Do leaf edges look yellowed or scorched first? (yes/no/unknown)",
                "question_ar": "هل تبدو حواف الأوراق صفراء أو محروقة في البداية؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_leaf_edge_burn",
                "effects": {
                    "yes": {"Potassium_Deficiency": 0.20, "Phosphorus_Deficiency": -0.05},
                    "no": {"Potassium_Deficiency": -0.10}
                }
            }
        ],
    },

    "insect": {
        ("fall armyworm", "corn worm"): [
            {
                "id": "armyworm_vs_cornworm_1",
                "question": "Is the damage concentrated in the whorl or young central leaves? (yes/no/unknown)",
                "question_ar": "هل يتركز الضرر في قلب النبات أو في الأوراق المركزية الصغيرة؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_whorl_damage",
                "effects": {
                    "yes": {"fall armyworm": 0.20, "corn worm": -0.05},
                    "no": {"fall armyworm": -0.10}
                }
            },
            {
                "id": "armyworm_vs_cornworm_2",
                "question": "Is the main damage around ears, silks, or kernels? (yes/no/unknown)",
                "question_ar": "هل يتمركز الضرر الرئيسي حول الكيزان أو الأوبار أو الحبوب؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_ear_damage",
                "effects": {
                    "yes": {"corn worm": 0.20, "fall armyworm": -0.05},
                    "no": {"corn worm": -0.10}
                }
            }
        ],

        ("aphids", "ants"): [
            {
                "id": "aphids_vs_ants_1",
                "question": "Do you see clusters of small soft-bodied insects on leaves or stems? (yes/no/unknown)",
                "question_ar": "هل ترى مجموعات من الحشرات الصغيرة اللينة على الأوراق أو السيقان؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_soft_bodied_colonies",
                "effects": {
                    "yes": {"aphids": 0.20, "ants": -0.05},
                    "no": {"aphids": -0.10}
                }
            },
            {
                "id": "aphids_vs_ants_2",
                "question": "Do you notice sticky residue or honeydew on the leaves? (yes/no/unknown)",
                "question_ar": "هل تلاحظ رواسب لزجة أو ندوة عسل على الأوراق؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_honeydew",
                "effects": {
                    "yes": {"aphids": 0.18, "ants": 0.05},
                    "no": {"aphids": -0.10}
                }
            }
        ],

        ("slug", "snail"): [
            {
                "id": "slug_vs_snail_1",
                "question": "Did you see shells near the plants? (yes/no/unknown)",
                "question_ar": "هل رأيت قواقع بالقرب من النباتات؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_shells",
                "effects": {
                    "yes": {"snail": 0.20, "slug": -0.05},
                    "no": {"slug": 0.10}
                }
            },
            {
                "id": "slug_vs_snail_2",
                "question": "Did you see slime trails or moist feeding damage? (yes/no/unknown)",
                "question_ar": "هل رأيت آثار مخاط أو ضرر تغذية رطب؟ (نعم/لا/غير معروف)",
                "answer_type": "choice",
                "store_as": "dq_slime_trails",
                "effects": {
                    "yes": {"slug": 0.14, "snail": 0.14},
                    "no": {}
                }
            }
        ],
    }
}