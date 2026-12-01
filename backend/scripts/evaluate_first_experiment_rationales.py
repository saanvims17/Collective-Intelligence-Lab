
import asyncio
import json
import sqlite3
from pathlib import Path

from app.schemas import EvidenceItem
from app.services.claim_evaluator import evaluate_claims


EXPERIMENT_ID = "bdd22b65-ada7-4330-bfa0-cbe13c15e614"

DATABASE_PATH = Path("data/collective_lab.db")
TASK_PATH = Path("data/demo_task.json")

EXTRACTION_PATH = Path(
    "data/first_experiment_rationale_extractions.json"
)
OUTPUT_PATH = Path(
    "data/first_experiment_rationale_grounding_v2.json"
)
def load_assigned_evidence():
    """Retrieve the exact evidence assigned to each original agent."""

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT agent_id, assigned_evidence
        FROM agent_runs
        WHERE experiment_id = ?
          AND status = 'success'
        ORDER BY agent_id
        """,
        (EXPERIMENT_ID,),
    ).fetchall()

    conn.close()

    return {
        row["agent_id"]: json.loads(row["assigned_evidence"])
        for row in rows
    }



def load_evidence():
    """Load the original task evidence."""

    with TASK_PATH.open("r", encoding="utf-8") as file:
        data = json.load(file)

    evidence_items = data["task"]["evidence"]

    return {
        item["id"]: EvidenceItem(**item)
        for item in evidence_items
    }


def save_results(output):
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )


async def main():
    with EXTRACTION_PATH.open("r", encoding="utf-8") as file:
        extraction_data = json.load(file)

    assigned_evidence = load_assigned_evidence()
    evidence_map = load_evidence()

    output = {
        "experiment_id": EXPERIMENT_ID,
        "evaluation_method": "LLM-based rationale evidence grounding",
        "agents_evaluated": 0,
        "total_statements": 0,
        "verdict_totals": {
            "supported": 0,
            "contradicted": 0,
            "insufficient": 0,
        },
        "agents": [],
    }

    for agent in extraction_data["agents"]:

        agent_id = agent["agent_id"]

        print("\n" + "=" * 60)
        print(f"Evaluating rationale grounding: {agent_id}")
        print("=" * 60)

        if agent_id not in assigned_evidence:
            raise ValueError(
                f"No assigned evidence record found for {agent_id}"
            )

        evidence_ids = assigned_evidence[agent_id]

        missing_ids = [
            evidence_id
            for evidence_id in evidence_ids
            if evidence_id not in evidence_map
        ]

        if missing_ids:
            raise ValueError(
                f"Unknown evidence IDs for {agent_id}: {missing_ids}"
            )

        agent_evidence = [
            evidence_map[evidence_id]
            for evidence_id in evidence_ids
        ]

        statements = agent["extracted_statements"]

        statement_texts = [
            statement["text"]
            for statement in statements
        ]

        if not statement_texts:
            print("No statements to evaluate.")
            continue

        evaluation = await evaluate_claims(
            claims=statement_texts,
            evidence=agent_evidence,
        )

        assessments = []

        for assessment in evaluation.assessments:

            original_statement = next(
                statement
                for statement in statements
                if statement["text"] == assessment.claim
            )

            verdict = assessment.verdict

            output["verdict_totals"][verdict] += 1

            assessment_data = {
                "statement": assessment.claim,
                "statement_type": original_statement["type"],
                "certainty": original_statement["certainty"],
                "verdict": verdict,
                "supporting_evidence_ids": (
                    assessment.supporting_evidence_ids
                ),
                "contradicting_evidence_ids": (
                    assessment.contradicting_evidence_ids
                ),
                "explanation": assessment.explanation,
            }

            assessments.append(assessment_data)

            print(f"\nStatement: {assessment.claim}")
            print(f"Type: {original_statement['type']}")
            print(f"Certainty: {original_statement['certainty']}")
            print(f"Verdict: {verdict}")
            print(
                "Supporting evidence:",
                assessment.supporting_evidence_ids,
            )
            print(
                "Contradicting evidence:",
                assessment.contradicting_evidence_ids,
            )
            print("Explanation:", assessment.explanation)

        agent_output = {
            "agent_id": agent_id,
            "assigned_evidence_ids": evidence_ids,
            "statements_evaluated": len(assessments),
            "model": evaluation.model,
            "input_tokens": evaluation.input_tokens,
            "output_tokens": evaluation.output_tokens,
            "estimated_cost_usd": evaluation.estimated_cost_usd,
            "assessments": assessments,
        }

        output["agents"].append(agent_output)
        output["agents_evaluated"] += 1
        output["total_statements"] += len(assessments)

        # Save after each agent to preserve completed evaluations.
        save_results(output)

    print("\n" + "=" * 60)
    print("RATIONALE GROUNDING EVALUATION COMPLETED")
    print("=" * 60)

    print("Agents evaluated:", output["agents_evaluated"])
    print("Statements evaluated:", output["total_statements"])

    print("\nVerdict totals:")

    for verdict, count in output["verdict_totals"].items():
        print(f"{verdict}: {count}")

    print("\nResults saved to:", OUTPUT_PATH)


if __name__ == "__main__":
    asyncio.run(main())
