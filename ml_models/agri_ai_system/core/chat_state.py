from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ChatState:
    plot_id: str
    context: Dict[str, Any]
    diagnosis_type: str
    prediction: str
    initial_confidence: float
    detection_confidence: float

    top3: List[Dict[str, Any]] = field(default_factory=list)
    source: str = ""
    note: str = ""

    answers: Dict[str, Any] = field(default_factory=dict)
    asked_nodes: List[str] = field(default_factory=list)
    current_node_id: Optional[str] = None

    # For top-2 ambiguity reasoning
    candidate_scores: Dict[str, float] = field(default_factory=dict)
    candidate_ranked: List[str] = field(default_factory=list)

    updated_confidence: float = 0.0
    severity: str = "unknown"
    final_assessment: str = ""
    final_prediction: str = ""
    treatment_plan: Dict[str, Any] = field(default_factory=dict)

    def remember_answer(self, key: str, value: Any) -> None:
        self.answers[key] = value

    def mark_node_asked(self, node_id: str) -> None:
        if node_id not in self.asked_nodes:
            self.asked_nodes.append(node_id)