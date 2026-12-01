
import asyncio
import json

from app.schemas import EvidenceItem
from app.services.claim_evaluator import evaluate_claims


EVIDENCE = {
    "E1": EvidenceItem(
        id="E1",
        content="The company's annual revenue increased by 20% compared with the previous year.",
        source="Financial report",
    ),
    "E2": EvidenceItem(
        id="E2",
        content="The company's net profit increased by 5% compared with the previous year.",
        source="Financial report",
    ),
    "E3": EvidenceItem(
        id="E3",
        content="The company's operating cash flow decreased by 30% compared with the previous year.",
        source="Financial report",
    ),
    "E4": EvidenceItem(
        id="E4",
        content="The company's total debt increased by 35% compared with the previous year.",
        source="Financial report",
    ),
    "E5": EvidenceItem(
        id="E5",
        content="The company's short-term liabilities increased by 25% compared with the previous year.",
        source="Financial report",
    ),
}


# Original claims from Experiment 1.
# Do not modify these claims for this evaluation.

AGENTS = [
    {
        "agent_id": "Agent-1",
        "evidence_ids": ["E1", "E2"],
        "claims": [
            "The company's annual revenue increased by 20%.",
            "The company's net profit increased by 5%.",
        ],
    },
    {
        "agent_id": "Agent-2",
        "evidence_ids": ["E1", "E2", "E3"],
        "claims": [
            "The company's annual revenue increased by 20% compared with the previous year.",
            "The company's net profit increased by 5% compared with the previous year.",
            "The company's operating cash flow decreased by 30% compared with the previous year.",
        ],
    },
    {
        "agent_id": "Agent-3",
        "evidence_ids": ["E1", "E2", "E4"],
        "claims": [
            "The company's annual revenue increased by 20% compared with the previous year.",
            "The company's net profit increased by 5% compared with the previous year.",
            "The company's total debt increased by 35% compared with the previous year.",
        ],
    },
    {
        "agent_id": "Agent-4",
        "evidence_ids": ["E1", "E2", "E5"],
        "claims": [
            "The company's annual revenue increased by 20% compared with the previous year.",
            "The company's net profit increased by 5% compared with the previous year.",
            "The company's short-term liabilities increased by 25% compared with the previous year.",
        ],
    },
    {
        "agent_id": "Agent-5",
        "evidence_ids": ["E1", "E2", "E3", "E4", "E5"],
        "claims": [
            "The company's annual revenue increased by 20%.",
            "The company's net profit increased by 5%.",
            "The company's total debt increased by 35%.",
            "The company's short-term liabilities increased by 25%.",
            "The company's operating cash flow decreased by 30%.",
        ],
    },
]


async def main():

    all_results = []

    for agent in AGENTS:

        print(f"\nEvaluating {agent['agent_id']}...")

        assigned_evidence = [
            EVIDENCE[evidence_id]
            for evidence_id in agent["evidence_ids"]
        ]

        result = await evaluate_claims(
            claims=agent["claims"],
            evidence=assigned_evidence,
        )

        agent_result = {
            "agent_id": agent["agent_id"],
            "model": result.model,
            "assessments": [
                assessment.model_dump()
                for assessment in result.assessments
            ],
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "estimated_cost_usd": result.estimated_cost_usd,
        }

        all_results.append(agent_result)

        for assessment in result.assessments:
            print(f"\nClaim: {assessment.claim}")
            print(f"Verdict: {assessment.verdict}")
            print(f"Supporting evidence: {assessment.supporting_evidence_ids}")
            print(f"Contradicting evidence: {assessment.contradicting_evidence_ids}")
            print(f"Explanation: {assessment.explanation}")

    output = {
        "experiment_id": "bdd22b65-ada7-4330-bfa0-cbe13c15e614",
        "evaluation_type": "claim_grounding",
        "agents": all_results,
    }

    with open(
        "data/first_experiment_claim_evaluations.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(output, file, indent=4, ensure_ascii=False)

    print("\n===================================")
    print("CLAIM EVALUATION COMPLETED")
    print("===================================")
    print("Agents evaluated:", len(all_results))
    print("Results saved to:")
    print("data/first_experiment_claim_evaluations.json")


if __name__ == "__main__":
    asyncio.run(main())
