"""
Tests for src/evaluation_charts.py. The charts are drawn from a small hand-made
results dict, so the slow exhaustive search on high_solar never runs here;
only the quick example scenario is searched for real.
Run from the repository root:
    pytest tests/test_evaluation_charts.py
"""

import json
import os
import sys

import matplotlib
matplotlib.use("Agg")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import src.evaluation_charts as ec                                
from src.evaluation import load_scenario                            


def fake_scenario(baseline_valid, hill_gap, time_ms):
    def energy(cost, co2, grid, valid=True):
        return {"cost_eur": cost, "co2_kg": co2, "grid_kwh": grid, "valid": valid}
    return {"energy": {ec.BASELINE: energy(12.6, 11.4, 38.4, baseline_valid),
                       ec.OPTIMISED: energy(9.1, 8.8, 38.4)},
            "optimality": {"valid_schedules": 6240, "nodes": 6580, "time_ms": time_ms,
                           "optimal_score": 9.8,
                           "gaps": {"Hill climbing": hill_gap, "Random restart": 0.0,
                                    "Simulated annealing": 0.002}}}


# the second scenario covers a hatched (invalid) baseline, an "invalid" gap and a time in seconds
FAKE = {"example": fake_scenario(True, 0.0, 137.0),
        "restricted_supply": fake_scenario(False, None, 1500.0)}


def test_make_all_writes_charts(tmp_path):
    ec.make_all(FAKE, str(tmp_path))
    for name in ("savings_by_scenario.png", "algorithm_scaling.png"):
        assert (tmp_path / "images" / name).exists()


def test_change_text():
    assert ec.change_text(12.6, 9.1) == "(-28%)"
    assert ec.change_text(43.9, 43.89) == "(0%)"      # never "-0%"
    assert ec.change_text(0, 5) == "(0%)"             # no division by zero


def test_results_for_example():
    problem = load_scenario("example")
    energy = ec.energy_results(problem)
    assert energy[ec.OPTIMISED]["valid"]
    assert energy[ec.OPTIMISED]["cost_eur"] < energy[ec.BASELINE]["cost_eur"]

    optimality = ec.optimality_results(problem)
    assert optimality["valid_schedules"] == 6240
    assert set(optimality["gaps"]) == set(ec.ALGORITHMS)
    assert all(g is None or g >= 0 for g in optimality["gaps"].values())


def test_load_or_collect(tmp_path, monkeypatch):
    path = tmp_path / "results.json"
    path.write_text(json.dumps(FAKE))
    calls = []
    monkeypatch.setattr(ec, "collect", lambda scenarios: calls.append(scenarios) or {"x": 1})

    assert ec.load_or_collect(str(path), scenarios=list(FAKE)) == FAKE   # reused
    assert calls == []
    ec.load_or_collect(str(path), refresh=True, scenarios=list(FAKE))    # forced rerun
    ec.load_or_collect(str(path), scenarios=["example"])                 # different scenarios
    assert len(calls) == 2
    assert json.loads(path.read_text()) == {"x": 1}                      # new results saved
