"""Offline JSONL scorer for the reliability benchmark."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from src.metrics import analyze_predictions

def read_jsonl(path: Path) -> list[dict]:
    rows=[]
    with path.open(encoding="utf-8") as handle:
        for number,line in enumerate(handle,1):
            if line.strip():
                try: rows.append(json.loads(line))
                except json.JSONDecodeError as exc: raise ValueError(f"{path}:{number}: invalid JSON: {exc}") from exc
    return rows

def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument("--predictions",required=True,type=Path)
    parser.add_argument("--gold",type=Path,default=Path("benchmarks/gold_labels.jsonl"))
    parser.add_argument("--output",type=Path)
    parser.add_argument("--expected-agents",type=int,default=5)
    args=parser.parse_args()
    gold_rows=read_jsonl(args.gold)
    gold={r["task_id"]:r["gold_answer"] for r in gold_rows}
    if len(gold)!=len(gold_rows): raise ValueError("Duplicate task_id in gold labels")
    report=analyze_predictions(read_jsonl(args.predictions),gold,expected_agents=args.expected_agents)
    rendered=json.dumps(report,indent=2,sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(rendered+"\n",encoding="utf-8")
    print(rendered)

if __name__=="__main__": main()
