"""Load an explicit, versioned budget policy from JSON configuration."""

import json
from pathlib import Path

from .guard import BudgetPolicy, ModelPricing


def load_budget_policy(path: str | Path) -> BudgetPolicy:
    """Load budget limits and verified model rates; unknown models fail closed."""
    with Path(path).open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if payload.get("currency") != "INR":
        raise ValueError("Budget configuration currency must be INR.")

    pricing = {
        model: ModelPricing(
            input_usd_per_million=float(rates["input_usd_per_million"]),
            output_usd_per_million=float(rates["output_usd_per_million"]),
        )
        for model, rates in payload["models"].items()
    }
    return BudgetPolicy(
        total_budget_inr=float(payload["total_budget_inr"]),
        contingency_inr=float(payload["contingency_inr"]),
        usd_to_inr=float(payload["usd_to_inr"]),
        pricing=pricing,
    )
