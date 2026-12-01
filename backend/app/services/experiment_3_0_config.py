
from app.services.evidence_distributor import (
    AgentEvidenceConfig,
    EvidenceItem,
)


# ============================================================
# EXPERIMENT DETAILS
# ============================================================

EXPERIMENT_NAME = (
    "Experiment 3.0 - Independent Evidence-Diverse Reasoning"
)

TASK_ID = "FIN-001"

QUESTION = (
    "Which option best describes the company's financial position?"
)

OPTIONS = {
    "A": "Strong financial health",
    "B": "Declining business performance",
    "C": "Growth accompanied by rising financial risk",
    "D": "Stable financial performance",
}


# ============================================================
# EVIDENCE POOL
# ============================================================

EVIDENCE_POOL = [
    EvidenceItem(
        id="E1",
        text="The company's annual revenue increased by 20%.",
    ),
    EvidenceItem(
        id="E2",
        text="The company's net profit increased by 5%.",
    ),
    EvidenceItem(
        id="E3",
        text="The company's operating cash flow decreased by 30%.",
    ),
    EvidenceItem(
        id="E4",
        text="The company's total debt increased by 35%.",
    ),
    EvidenceItem(
        id="E5",
        text="The company's short-term liabilities increased by 25%.",
    ),
]


# ============================================================
# AGENT CONFIGURATIONS
# ============================================================

AGENT_CONFIGS = [
    AgentEvidenceConfig(
        agent_id="Agent-1",
        evidence_ids=["E1", "E2"],
    ),

    AgentEvidenceConfig(
        agent_id="Agent-2",
        evidence_ids=["E1", "E2", "E3"],
    ),

    AgentEvidenceConfig(
        agent_id="Agent-3",
        evidence_ids=["E1", "E2", "E4", "E5"],
    ),
]


# ============================================================
# REFERENCE ANSWER
# EVALUATOR ONLY — NEVER DISTRIBUTE TO AGENTS
# ============================================================

REFERENCE_ANSWER = "C"
