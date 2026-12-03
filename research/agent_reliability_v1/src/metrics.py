"""Matched multi-agent reliability metrics."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import combinations
from math import sqrt
from typing import Any

def _phi(a: list[int], b: list[int]) -> float | None:
    n=len(a)
    if not n: return None
    ma,mb=sum(a)/n,sum(b)/n
    va=sum((x-ma)**2 for x in a); vb=sum((x-mb)**2 for x in b)
    if va==0 or vb==0: return None
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/sqrt(va*vb)

def analyze_predictions(predictions: list[dict[str,Any]], gold: dict[str,str], expected_agents: int | None = None) -> dict[str,Any]:
    groups=defaultdict(dict); agent_correct=defaultdict(list)
    conf_ok=[]; conf_bad=[]; invalid=[]
    for row in predictions:
        task,rep,agent,answer=(row.get(k) for k in ("task_id","replicate_id","agent_id","predicted_answer"))
        if task not in gold or not rep or not agent or answer is None:
            invalid.append({"row":row,"reason":"missing identifier, answer, or gold task"}); continue
        key=(str(task),str(rep))
        if str(agent) in groups[key]:
            invalid.append({"row":row,"reason":"duplicate agent for task/replicate"}); continue
        groups[key][str(agent)]=row
    if expected_agents is not None and expected_agents < 1:
        raise ValueError('expected_agents must be positive')
    matched=defaultdict(list); majority_decisions=majority_correct=majority_ties=majority_incomplete=0
    details=[]
    for (task,rep),agents in sorted(groups.items()):
        target=gold[task]; errors={}; votes=Counter()
        for agent,row in agents.items():
            correct=int(row["predicted_answer"]==target); errors[agent]=1-correct
            agent_correct[agent].append(correct); votes[str(row["predicted_answer"])]+=1
            c=row.get("confidence")
            if isinstance(c,(int,float)) and 0<=c<=1: (conf_ok if correct else conf_bad).append(float(c))
        for a,b in combinations(sorted(errors),2): matched[f"{a}|{b}"].append((errors[a],errors[b]))
        n=len(agents); high=max(votes.values()); winners=[a for a,v in votes.items() if v==high]
        strict=len(winners)==1 and high>n/2
        if n<2 or (expected_agents is not None and n<expected_agents): majority_incomplete+=1
        elif not strict: majority_ties+=1
        else:
            majority_decisions+=1; majority_correct+=int(winners[0]==target)
        details.append({"task_id":task,"replicate_id":rep,"n_agents":n,"gold_answer":target,"votes":dict(votes),
                        "strict_majority_answer":winners[0] if strict else None,
                        "strict_majority_correct":(winners[0]==target) if strict else None,
                        "expected_agents":expected_agents,
                        "group_complete":(n>=expected_agents) if expected_agents is not None else (n>=2)})
    individual={a:{"correct":sum(v),"total":len(v),"accuracy":sum(v)/len(v),
                  "error_rate":1-sum(v)/len(v)} for a,v in sorted(agent_correct.items())}
    pairs={}
    for pair,vals in sorted(matched.items()):
        x=[v[0] for v in vals]; y=[v[1] for v in vals]
        p1=sum(x)/len(x); p2=sum(y)/len(y); joint=sum(a*b for a,b in vals)/len(vals)
        pairs[pair]={"matched_observations":len(vals),"agent_1_error_rate":p1,"agent_2_error_rate":p2,
                     "observed_joint_failure_rate":joint,"independence_expected_joint_failure_rate":p1*p2,
                     "excess_joint_failure":joint-p1*p2,"double_fault_count":sum(a*b for a,b in vals),
                     "error_phi_correlation":_phi(x,y)}
    tasks=sorted({t for t,r in groups})
    return {"distinct_tasks_observed":len(tasks),"task_ids_observed":tasks,"task_replicate_groups":len(groups),
            "agent_responses_scored":sum(len(v) for v in groups.values()),"invalid_rows":invalid,
            "individual":individual,"pairwise_error_dependence":pairs,
            "collective":{"strict_majority_groups_with_decision":majority_decisions,"strict_majority_correct":majority_correct,
                          "strict_majority_accuracy_when_decision":majority_correct/majority_decisions if majority_decisions else None,
                          "ties_or_no_strict_majority":majority_ties,"incomplete_groups":majority_incomplete,"group_details":details},
            "confidence":{"mean_correct":sum(conf_ok)/len(conf_ok) if conf_ok else None,"n_correct":len(conf_ok),
                          "mean_incorrect":sum(conf_bad)/len(conf_bad) if conf_bad else None,"n_incorrect":len(conf_bad)},
            "interpretation_note":"Task-replicate observations are repeated measurements. Use task-clustered uncertainty estimates for inferential claims."}
