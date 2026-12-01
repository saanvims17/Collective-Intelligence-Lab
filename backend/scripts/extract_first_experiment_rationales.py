
import asyncio
import json
import sqlite3
from pathlib import Path

from app.services.rationale_extractor import extract_rationale_statements


EXPERIMENT_ID = "bdd22b65-ada7-4330-bfa0-cbe13c15e614"

DATABASE_PATH = Path("data/collective_lab.db")

OUTPUT_PATH = Path(
    "data/first_experiment_rationale_extractions.json"
)


def load_agent_rationales():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT agent_id, response_json
        FROM agent_runs
        WHERE experiment_id = ?
          AND status = 'success'
        ORDER BY agent_id
        """,
        (EXPERIMENT_ID,),
    ).fetchall()

    conn.close()

    agents = []

    for row in rows:
        response = json.loads(row["response_json"] or "{}")

        agents.append({
            "agent_id": row["agent_id"],
            "rationale": response.get("rationale", ""),
            "answer": response.get("answer"),
        })

    return agents


async def main():
    agents = load_agent_rationales()

    if not agents:
        raise RuntimeError(
            "No successful agent responses found for this experiment."
        )

    results = []

    total_input_tokens = 0
    total_output_tokens = 0
    total_cost = 0.0

    for agent in agents:
        print(f"\n{'=' * 60}")
        print(f"Extracting rationale: {agent['agent_id']}")
        print(f"{'=' * 60}")

        result = await extract_rationale_statements(
            rationale=agent["rationale"]
        )

        agent_result = {
            "agent_id": agent["agent_id"],
            "answer": agent["answer"],
            "original_rationale": agent["rationale"],
            "extracted_statements": [
                {
                    "text": statement.text,
                    "type": statement.statement_type,
                    "certainty": statement.certainty,
                }
                for statement in result.statements
            ],
            "model": result.model,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "estimated_cost_usd": result.estimated_cost_usd,
        }

        results.append(agent_result)

        total_input_tokens += result.input_tokens
        total_output_tokens += result.output_tokens
        total_cost += result.estimated_cost_usd

        for index, statement in enumerate(
            result.statements,
            start=1,
        ):
            print(f"\nStatement {index}: {statement.text}")
            print(f"Type: {statement.statement_type}")
            print(f"Certainty: {statement.certainty}")

    output = {
        "experiment_id": EXPERIMENT_ID,
        "extraction_model": (
            results[0]["model"] if results else None
        ),
        "agents_evaluated": len(results),
        "total_statements": sum(
            len(agent["extracted_statements"])
            for agent in results
        ),
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_estimated_cost_usd": total_cost,
        "agents": results,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT_PATH.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    print(f"\n{'=' * 60}")
    print("RATIONALE EXTRACTION COMPLETED")
    print(f"{'=' * 60}")
    print("Agents evaluated:", len(results))
    print("Statements extracted:", output["total_statements"])
    print("Input tokens:", total_input_tokens)
    print("Output tokens:", total_output_tokens)
    print("Estimated cost: $", round(total_cost, 8))
    print("Saved to:", OUTPUT_PATH)


if __name__ == "__main__":
    asyncio.run(main())
