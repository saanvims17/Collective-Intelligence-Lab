import unittest
from src.metrics import analyze_predictions

class ReliabilityMetricTests(unittest.TestCase):
    def setUp(self):
        self.gold={"t1":"A","t2":"B","t3":"C","t4":"D"}

    def test_pairwise_joint_failure_and_excess(self):
        outcomes={"t1":("X","Y"),"t2":("X","Y"),"t3":("C","C"),"t4":("D","D")}
        rows=[]
        for task,(a,b) in outcomes.items():
            rows += [{"task_id":task,"replicate_id":"r1","agent_id":"a1","predicted_answer":a},
                     {"task_id":task,"replicate_id":"r1","agent_id":"a2","predicted_answer":b}]
        pair=analyze_predictions(rows,self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertEqual(pair["observed_joint_failure_rate"],0.5)
        self.assertEqual(pair["independence_expected_joint_failure_rate"],0.25)
        self.assertEqual(pair["excess_joint_failure"],0.25)
        self.assertEqual(pair["double_fault_count"],2)

    def test_majority_accuracy_and_coverage_separate(self):
        rows=[]
        for agent,answer in (("a1","A"),("a2","A"),("a3","B")):
            rows.append({"task_id":"t1","replicate_id":"r1","agent_id":agent,"predicted_answer":answer})
        for agent,answer in (("a1","A"),("a2","B"),("a3","C")):
            rows.append({"task_id":"t2","replicate_id":"r1","agent_id":agent,"predicted_answer":answer})
        c=analyze_predictions(rows,self.gold)["collective"]
        self.assertEqual(c["strict_majority_groups_with_decision"],1)
        self.assertEqual(c["strict_majority_correct"],1)
        self.assertEqual(c["ties_or_no_strict_majority"],1)
        self.assertEqual(c["strict_majority_accuracy_when_decision"],1.0)

    def test_phi_undefined_when_error_variance_zero(self):
        rows=[]
        for task,answer in (("t1","A"),("t2","B"),("t3","C"),("t4","D")):
            rows += [{"task_id":task,"replicate_id":"r1","agent_id":"a1","predicted_answer":answer},
                     {"task_id":task,"replicate_id":"r1","agent_id":"a2","predicted_answer":answer}]
        pair=analyze_predictions(rows,self.gold)["pairwise_error_dependence"]["a1|a2"]
        self.assertIsNone(pair["error_phi_correlation"])

    def test_duplicate_agent_is_flagged(self):
        rows=[{"task_id":"t1","replicate_id":"r1","agent_id":"a1","predicted_answer":"A"},
              {"task_id":"t1","replicate_id":"r1","agent_id":"a1","predicted_answer":"B"}]
        self.assertEqual(len(analyze_predictions(rows,self.gold)["invalid_rows"]),1)

    def test_groups_below_expected_cohort_are_incomplete(self):
        rows=[{"task_id":"t1","replicate_id":"r1","agent_id":"a1","predicted_answer":"A"},
              {"task_id":"t1","replicate_id":"r1","agent_id":"a2","predicted_answer":"A"}]
        result=analyze_predictions(rows,self.gold,expected_agents=5)
        collective=result["collective"]
        self.assertEqual(collective["incomplete_groups"],1)
        self.assertEqual(collective["strict_majority_groups_with_decision"],0)
        self.assertFalse(collective["group_details"][0]["group_complete"])

if __name__=="__main__": unittest.main()
