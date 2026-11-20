import unittest
from optimize import evaluate, trial_cost

RATES = {"astra":{"input":10,"cached_input":1,"output":20},
         "sol":{"input":2,"cached_input":0.2,"output":4}}

def trial(route, i, model, passed=True, complete=True, sessions=None):
    return {"route":route,"task":"fixture","run":str(i),"graded":True,
            "passed":passed,"usage_complete":complete,
            "sessions":sessions if sessions is not None else [
                {"model":model,"usage":{"input_tokens":100000,
                                       "cached_input_tokens":0,"output_tokens":1000}}]}

class RouteTests(unittest.TestCase):
    def bases(self):
        return [trial("astra-direct",i,"astra") for i in range(3)]
    def test_cheaper_verified_candidate(self):
        rows=self.bases()+[trial("sol-direct",i,"sol") for i in range(3)]
        self.assertEqual(evaluate(rows,RATES)["eligible_routes"],["sol-direct"])
    def test_one_sample_not_enough(self):
        rows=[trial("astra-direct",0,"astra"),trial("sol-direct",0,"sol")]
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_quality_failure(self):
        rows=self.bases()+[trial("sol-direct",i,"sol",passed=i!=1) for i in range(3)]
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_incomplete_worker_usage(self):
        rows=self.bases()+[trial("sol-worker",i,"sol",complete=False) for i in range(3)]
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_worker_spend_included(self):
        worker={"model":"astra","usage":{"input_tokens":1000000,
                     "cached_input_tokens":0,"output_tokens":1000}}
        rows=self.bases()+[trial("sol-worker",i,"sol",sessions=[
            {"model":"sol","usage":{"input_tokens":100000,
             "cached_input_tokens":0,"output_tokens":1000}},worker]) for i in range(3)]
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_missing_usage(self):
        row=trial("sol-direct",0,"sol")
        del row["sessions"][0]["usage"]["cached_input_tokens"]
        self.assertIsNone(trial_cost(row,RATES))
    def test_unpaired_tasks(self):
        rows=self.bases()+[trial("sol-direct",i+10,"sol") for i in range(3)]
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_duplicate_pairs(self):
        rows=self.bases()+[trial("sol-direct",i,"sol") for i in range(3)]
        rows.append(rows[-1])
        self.assertFalse(evaluate(rows,RATES)["eligible_routes"])
    def test_cached_gt_input(self):
        row=trial("sol-direct",0,"sol")
        row["sessions"][0]["usage"]["cached_input_tokens"]=100001
        self.assertIsNone(trial_cost(row,RATES))

if __name__=="__main__":
    unittest.main()
