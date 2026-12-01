
from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# 1. EVIDENCE SCHEMA
# ============================================================

class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)


# ============================================================
# 2. AGENT EVIDENCE CONFIGURATION
# ============================================================

class AgentEvidenceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str
    evidence_ids: list[str] = Field(min_length=1)


# ============================================================
# 3. DISTRIBUTED EVIDENCE
# ============================================================

class DistributedAgentEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str
    assigned_evidence_ids: list[str]
    evidence: list[EvidenceItem]


# ============================================================
# 4. EVIDENCE DISTRIBUTOR
# ============================================================

class EvidenceDistributor:

    def __init__(
        self,
        evidence_pool: list[EvidenceItem],
        agent_configs: list[AgentEvidenceConfig],
    ):

        self.evidence_pool = evidence_pool
        self.agent_configs = agent_configs

        self._validate_configuration()

    # --------------------------------------------------------
    # Validate evidence and agent configurations
    # --------------------------------------------------------

    def _validate_configuration(self) -> None:

        if not self.evidence_pool:
            raise ValueError(
                "Evidence pool cannot be empty."
            )

        if not self.agent_configs:
            raise ValueError(
                "At least one agent configuration is required."
            )

        evidence_ids = [
            item.id
            for item in self.evidence_pool
        ]

        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError(
                "Evidence pool contains duplicate IDs."
            )

        agent_ids = [
            config.agent_id
            for config in self.agent_configs
        ]

        if len(agent_ids) != len(set(agent_ids)):
            raise ValueError(
                "Agent IDs must be unique."
            )

        available_ids = set(evidence_ids)

        for config in self.agent_configs:

            if len(config.evidence_ids) != len(
                set(config.evidence_ids)
            ):
                raise ValueError(
                    f"{config.agent_id} has duplicate evidence IDs."
                )

            unknown_ids = (
                set(config.evidence_ids) - available_ids
            )

            if unknown_ids:
                raise ValueError(
                    f"{config.agent_id} references unknown "
                    f"evidence IDs: {sorted(unknown_ids)}"
                )

    # --------------------------------------------------------
    # Distribute evidence
    # --------------------------------------------------------

    def distribute(self) -> list[DistributedAgentEvidence]:

        evidence_lookup = {
            item.id: item
            for item in self.evidence_pool
        }

        distributed = []

        for config in self.agent_configs:

            assigned_evidence = [
                evidence_lookup[evidence_id]
                for evidence_id in config.evidence_ids
            ]

            distributed.append(
                DistributedAgentEvidence(
                    agent_id=config.agent_id,
                    assigned_evidence_ids=config.evidence_ids,
                    evidence=assigned_evidence,
                )
            )

        return distributed

    # --------------------------------------------------------
    # Distribution summary
    # --------------------------------------------------------

    def get_distribution_summary(self) -> dict:

        distributed = self.distribute()

        return {
            "total_agents": len(distributed),
            "total_evidence_items": len(self.evidence_pool),
            "agents": [
                {
                    "agent_id": agent.agent_id,
                    "assigned_evidence_ids": (
                        agent.assigned_evidence_ids
                    ),
                    "evidence_count": len(agent.evidence),
                }
                for agent in distributed
            ],
        }
