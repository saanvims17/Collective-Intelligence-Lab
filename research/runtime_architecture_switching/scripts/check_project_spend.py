#!/usr/bin/env python3
"""Read-only OpenAI project cost monitor. Makes no model-generation requests."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
STATE_FILE = Path.home() / ".runtime_architecture_switching_cost_monitor.json"
THRESHOLDS_USD = (5.0, 10.0, 12.0)
COSTS_URL = "https://api.openai.com/v1/organization/costs"


def load_env_file(path: Path) -> None:
    """Load simple KEY=VALUE entries without overriding existing shell variables."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or value.startswith("your_") or value == "proj_your_actual_project_id":
        raise RuntimeError(f"Set {name} in the local .env file before running this monitor.")
    return value


def parse_start_date(raw: str) -> int:
    try:
        parsed = date.fromisoformat(raw)
    except ValueError as exc:
        raise RuntimeError("OPENAI_COSTS_START_DATE must use YYYY-MM-DD.") from exc
    return int(datetime(parsed.year, parsed.month, parsed.day, tzinfo=timezone.utc).timestamp())


def fetch_project_costs(admin_key: str, project_id: str, start_time: int) -> tuple[float, int]:
    """Fetch every daily page and sum only the configured project's USD costs."""
    total_usd = 0.0
    bucket_count = 0
    page = None
    seen_pages: set[str] = set()
    end_time = int(time.time())

    while True:
        params: list[tuple[str, str]] = [
            ("start_time", str(start_time)),
            ("end_time", str(end_time)),
            ("bucket_width", "1d"),
            ("limit", "180"),
            ("project_ids", project_id),
            ("group_by", "project_id"),
        ]
        if page:
            params.append(("page", page))
        url = f"{COSTS_URL}?{urlencode(params)}"
        request = Request(
            url,
            headers={
                "Authorization": f"Bearer {admin_key}",
                "Content-Type": "application/json",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(
                f"OpenAI Costs API returned HTTP {exc.code}. Check the Admin API key, "
                f"project ID, and organization permissions. Response: {detail}"
            ) from exc
        except URLError as exc:
            raise RuntimeError(f"Could not reach the OpenAI Costs API: {exc.reason}") from exc
        except json.JSONDecodeError as exc:
            raise RuntimeError("OpenAI Costs API returned invalid JSON.") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise RuntimeError("Unexpected Costs API response: missing data buckets.")

        for bucket in payload["data"]:
            bucket_count += 1
            for item in bucket.get("results", []):
                returned_project = item.get("project_id")
                if returned_project != project_id:
                    raise RuntimeError(
                        "Costs API returned an unscoped or unexpected project result; "
                        "refusing to report a potentially incomplete total."
                    )
                amount = item.get("amount") or {}
                currency = str(amount.get("currency", "")).lower()
                if currency != "usd":
                    raise RuntimeError(f"Unexpected cost currency: {currency or 'missing'}.")
                value = amount.get("value")
                if not isinstance(value, (int, float)):
                    raise RuntimeError("Costs API returned a missing or invalid amount.")
                total_usd += float(value)

        next_page = payload.get("next_page")
        if not payload.get("has_more") or not next_page:
            break
        if next_page in seen_pages:
            raise RuntimeError("Costs API pagination repeated a cursor; stopping safely.")
        seen_pages.add(next_page)
        page = next_page

    return total_usd, bucket_count


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        value = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state: dict) -> None:
    temporary = STATE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    temporary.replace(STATE_FILE)
    try:
        STATE_FILE.chmod(0o600)
    except OSError:
        pass


def notify(title: str, message: str) -> None:
    if sys.platform == "darwin":
        escaped_title = title.replace("\\", "\\\\").replace('"', '\\"')
        escaped_message = message.replace("\\", "\\\\").replace('"', '\\"')
        script = f'display notification "{escaped_message}" with title "{escaped_title}"'
        subprocess.run(["osascript", "-e", script], check=False)
    else:
        print(f"NOTIFICATION: {title}: {message}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--no-notify",
        action="store_true",
        help="Print threshold crossings without displaying desktop notifications.",
    )
    args = parser.parse_args()

    load_env_file(ENV_FILE)
    admin_key = required_env("OPENAI_ADMIN_API_KEY")
    project_id = required_env("OPENAI_RESEARCH_PROJECT_ID")
    start_date = os.environ.get("OPENAI_COSTS_START_DATE", "").strip()
    if not start_date:
        raise RuntimeError(
            "Set OPENAI_COSTS_START_DATE in .env to the research project's creation date "
            "(YYYY-MM-DD), so the total covers the whole dedicated project."
        )
    start_time = parse_start_date(start_date)

    total_usd, bucket_count = fetch_project_costs(admin_key, project_id, start_time)
    state = load_state()
    notified = set(state.get(project_id, []))
    print(f"Project: {project_id}")
    print(f"Cost period start: {start_date} (UTC day boundary)")
    print(f"Daily buckets returned: {bucket_count}")
    print(f"Cumulative reported API cost: ${total_usd:.4f} USD")

    for threshold in THRESHOLDS_USD:
        key = f"{threshold:.0f}"
        if total_usd >= threshold and key not in notified:
            message = (
                f"Research project spend has reached ${total_usd:.2f}; "
                f"the ${threshold:.0f} threshold was crossed."
            )
            print(f"ALERT: {message}")
            if not args.no_notify:
                notify("Research API budget alert", message)
            notified.add(key)

    state[project_id] = sorted(notified, key=float)
    save_state(state)

    if total_usd >= 12.0:
        print("STOP: The $12 experiment-spend ceiling has been reached or exceeded.")
    elif total_usd >= 10.0:
        print("WARNING: Spend is at or above $10.")
    elif total_usd >= 5.0:
        print("WARNING: Spend is at or above $5.")
    else:
        print(f"Remaining to $5 early-warning threshold: ${5.0 - total_usd:.2f}")
    print("Note: Costs are reported in daily buckets and may lag recent activity.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
