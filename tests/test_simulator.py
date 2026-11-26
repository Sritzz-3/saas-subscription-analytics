import yaml
from src.simulator import simulate
def test_simulated_data_minimums(tmp_path):
 d=simulate(yaml.safe_load(open("config.yaml")),tmp_path)
 assert len(d["customers"]) >= 12000
 assert len(d["subscription_periods"]) >= 20000
 assert (d["subscription_periods"].mrr > 0).all()
