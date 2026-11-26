import json
def test_results_exist():
 r=json.load(open("outputs/results.json"))
 assert r["customers"] >= 12000
 assert r["subscription_periods"] >= 20000
