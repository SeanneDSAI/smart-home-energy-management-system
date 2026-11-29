# Smart Home Energy Management System (SHEMS)

[![Tests](https://github.com/SeanneDSAI/smart-home-energy-management-system/actions/workflows/tests.yml/badge.svg)](https://github.com/SeanneDSAI/smart-home-energy-management-system/actions/workflows/tests.yml)

**Module:** AINL3001 Knowledge-Driven AI · **Group:** Dream Team Wallahi

## Project overview

SHEMS is a knowledge-driven AI system that schedules home appliances and battery use to cut electricity cost and carbon under time-of-use tariffs.

It decides **when to run flexible appliances** (dishwasher, washing machine, EV charger, immersion heater) and **how to use a home battery**. It works across a 24-hour day split into 48 half-hour slots and respects:

- time-of-use electricity prices (night / day / peak)
- appliance deadlines (e.g. laundry done by 07:00)
- the home's main supply limit
- quiet hours for noisy appliances
- solar generation and home occupancy

On the example household, the optimised schedule costs about 28% less than running every appliance as early as possible. With a large solar array it costs 66% less.

| AI technique | File |
|---|---|
| Knowledge representation: a knowledge graph of devices, tariff and occupancy | [src/knowledge_base.py](src/knowledge_base.py) |
| Rule-based expert system: forward chaining with explanations | [src/rules.py](src/rules.py), [src/controller.py](src/controller.py) |
| Constraint satisfaction: node consistency, then backtracking with MRV and forward checking | [src/csp.py](src/csp.py) |
| Local search: random-restart hill climbing and simulated annealing over cost + carbon | [src/localsearch.py](src/localsearch.py) |

See [proposal/proposal.md](proposal/proposal.md) for the full problem description and design.

## Required packages

| Package | Version | Needed for |
|---|---|---|
| Python | 3.10 or newer | everything |
| [matplotlib](https://matplotlib.org) | 3.5 or newer | the charts and the dashboard |
| [pytest](https://pytest.org) | 7.0 or newer | running the tests |

The AI code (knowledge base, rules, controller, CSP, local search and scheduler) uses only the Python standard library. Both packages are listed in [requirements.txt](requirements.txt).

## Installation

```bash
git clone https://github.com/SeanneDSAI/smart-home-energy-management-system
cd smart-home-energy-management-system

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

To check the installation, run the tests with `pytest`. All 123 should pass.

## System architecture

```text
   data/scenarios/<name>/
             │
             ▼
     knowledge_base.py
       │           │
       ▼           ▼
    csp.py      rules.py
       │           │
       ▼           ▼
 localsearch.py  controller.py
       │           │
       ▼           │
  scheduler.py     │
       │           │
       ▼           ▼
     visualisation.py
             │
             ▼
        main_cli.py
```

| Module | Role |
|---|---|
| `data/scenarios/<name>/` | Four JSON files: appliances, home, occupancy, tariff |
| `knowledge_base.py` | Knowledge graph + the facts true in each slot |
| `csp.py` | The problem and its constraints |
| `rules.py` | Forward chaining over the facts |
| `controller.py` | Battery decision + reason for each half hour |
| `localsearch.py` | Cost function, hill climbing, simulated annealing |
| `scheduler.py` | Baseline + both searches, picks the best schedule |
| `visualisation.py` | Charts and dashboard for one scenario |
| `main_cli.py` | Interactive menu that ties it all together |
| `evaluation.py`, `evaluation_charts.py` | Compare the algorithms across every scenario (outside the main flow) |

### How the pieces fit

1. **Knowledge base.** A scenario's four JSON files are loaded into a knowledge graph. Every other module asks it questions, such as an appliance's power, the price in a slot, or whether a slot is in quiet hours.
2. **CSP model.** `make_problem` turns the knowledge base into a CSP. The variables are the flexible appliances, each domain is the set of start slots that fit the appliance's time window, and the constraints are quiet hours and the supply limit. `is_valid` checks a full schedule, and `backtracking_search` finds valid schedules.
3. **Local search.** Random-restart hill climbing (20 restarts) and simulated annealing look for the cheapest schedule. The cost function is:

   ```text
   cost = money (EUR) + 0.000083 × carbon (g CO2) + 10 × constraint violations
   ```

   The carbon weight is roughly the EU carbon market price per gram. A violation is each kW over the supply limit, and each slot in which a noisy appliance runs during quiet hours.
4. **Scheduler.** Runs a "run as early as possible" baseline and both searches, scores them all with the same cost function, and picks the best. The menu and the charts both use it, so they always agree on which schedule is best.
5. **Rule-based controller.** For each half hour, forward chaining over the rules decides whether the battery charges from the grid, charges from solar, discharges or does nothing. It also gives advice, such as not running noisy appliances in quiet hours. Every decision comes with a written reason.
6. **Visualisation.** The best schedule and the controller's battery log are drawn as charts and combined into a dashboard.
7. **Evaluation.** Runs every algorithm on every scenario, finds the true optimum by exhaustive search, and charts how close each algorithm gets and how much it saves.

**Known limitation:** the schedule is chosen without the battery. The searches pick the appliance times first, and the controller then reacts to that schedule, so the battery's savings never change which schedule is picked.

### AIMA problem formulation

The system follows the AIMA approach from the labs: the problem is defined once by `make_problem(kb)` in [src/csp.py](src/csp.py), and the general algorithms (backtracking, hill climbing, simulated annealing) take it as input without knowing anything about appliances.

| Element | In this system | Code |
|---|---|---|
| **Problem formulation** | Choose when each flexible appliance runs in a day of 48 half-hour slots, at the lowest cost and carbon, within its time window, the supply limit and quiet hours. Then decide what the battery does in each slot. | `make_problem` in [csp.py](src/csp.py) |
| **State representation** | A schedule: a list with one start slot per flexible appliance. The CSP builds it up as a partial assignment `{appliance: start slot}`. The controller's state is the battery's charge in each slot. | [csp.py](src/csp.py), [controller.py](src/controller.py) |
| **Actions** | CSP: give the next appliance a start slot from its domain. Local search: move one appliance to another start slot. Controller: charge from the grid, charge from solar, discharge, or do nothing. | `backtrack` ([csp.py](src/csp.py)), `generate_neighbours` ([localsearch.py](src/localsearch.py)), `run_day` ([controller.py](src/controller.py)) |
| **Goal conditions** | Every appliance is placed in its time window, the grid supply limit is never exceeded, and no noisy appliance runs in quiet hours (`is_valid`). The local search also looks for the lowest cost. | `is_valid`, `cost` |
| **Knowledge representation** | A knowledge graph with an `is_a` hierarchy (`FlexibleAppliance` and `FixedAppliance` are each an `Appliance`) and relations such as `power_kw` and `earliest_slot`, plus the tariff timetable, occupancy and hourly profiles. The facts true in each slot are strings for the rules. | [knowledge_base.py](src/knowledge_base.py) |
| **Reasoning mechanism** | Backtracking with node consistency, MRV and forward checking finds valid schedules. Hill climbing and simulated annealing find the cheapest. Forward chaining over the rules decides the battery action and explains it. | [csp.py](src/csp.py), [localsearch.py](src/localsearch.py), [rules.py](src/rules.py) |

### Project structure

```text
smart-home-energy-management-system/
├── .github/workflows/
│   └── tests.yml             # CI: runs pytest on Python 3.10 and 3.12
├── data/
│   └── scenarios/            # one scenario = four JSON files
│       ├── example/
│       │   ├── appliances.json
│       │   ├── home.json
│       │   ├── occupancy.json
│       │   └── tariff.json
│       ├── high_solar/
│       ├── no_solar_battery/
│       └── restricted_supply/
├── outputs/                  # everything the code generates (images + data)
├── src/
│   ├── __init__.py
│   ├── knowledge_base.py     # loads scenarios into the knowledge graph
│   ├── rules.py              # rule set and forward chaining
│   ├── controller.py         # runs the rules, decides the battery
│   ├── csp.py                # CSP, backtracking, MRV, forward checking
│   ├── localsearch.py        # cost function, hill climbing, annealing
│   ├── scheduler.py          # runs the baseline and searches, picks the best
│   ├── visualisation.py      # charts and dashboard for one scenario
│   ├── evaluation.py         # compares the algorithms across every scenario
│   └── evaluation_charts.py  # charts comparing the scenarios
├── tests/                    # what each file covers is under "Tests"
├── proposal/
│   └── proposal.md           # problem description and design
├── docs/                     # report
├── presentation/             # slides for the demo
├── assets/                   # images and other media
├── .gitignore
├── main_cli.py               # interactive menu
├── requirements.txt          # matplotlib, pytest
└── README.md
```

## How to run the system

Run every command from the repository root, with the virtual environment active.

### Interactive menu (recommended)

```bash
python main_cli.py                           # starts with data/scenarios/example
python main_cli.py data/scenarios/<name>     # starts with any other scenario
```

```text
=======================================
 Scenario: data/scenarios/example
---------------------------------------
 1  Show the scenario
 2  Find the best schedule
 3  Run the battery controller
 4  Make charts (saved to outputs/example/)
 5  Switch scenario
 q  Quit
=======================================
```

| Option | What it does |
|---|---|
| 1 | Summarises the house, appliances, tariff, occupancy, solar and battery. |
| 2 | Runs random-restart hill climbing and simulated annealing, compares them with a "run as early as possible" baseline, and prints the best schedule. |
| 3 | Runs the rule-based battery controller for the day and prints each slot where it acts or gives advice, with the reason. |
| 4 | Saves the charts and dashboard to `outputs/<scenario>/images/`, then offers to open them in a window. |
| 5 | Lists every scenario in `data/scenarios/` and switches to the one you pick, without restarting. |

The searches are random, so the menu uses a fixed seed (`SEED = 1` in [main_cli.py](main_cli.py)). Each run gives the same results, so the numbers in this README and the demo always match.

### Evaluation

```bash
python -m src.evaluation                     # tables comparing the algorithms on every scenario
python -m src.evaluation_charts              # charts of the evaluation, saved to outputs/evaluation/images/
python -m src.evaluation_charts --refresh    # rerun the searches instead of reusing the saved numbers
```

`src.evaluation` compares, for each scenario, backtracking with and without MRV and forward checking, the local search algorithms over 10 seeded runs, and the cost, carbon and grid energy before and after optimisation. It also finds the true optimum by exhaustive search and measures how far each local search ends from it. The exhaustive search on `high_solar` checks about 1.4 million schedules and takes from 30 seconds to a minute and a half, depending on the machine.

A saved run is in [outputs/evaluation/data/evaluation_results.txt](outputs/evaluation/data/evaluation_results.txt). To update it, run `python -m src.evaluation > outputs/evaluation/data/evaluation_results.txt`.

The first run of `src.evaluation_charts` does the same searches and saves the numbers to `outputs/evaluation/data/results.json`. Later runs redraw the charts from that file in a few seconds.

### Running modules on their own

```bash
python -m src.knowledge_base [scenario]           # summarise a scenario
python -m src.csp                                 # first valid schedule found by backtracking, and how many there are
python -m src.controller                          # battery controller for the example day
python -m src.localsearch                         # random start, hill climbing, then random-restart hill climbing
python -m src.visualisation [scenario] [out_dir]  # write charts (default out_dir: outputs/<scenario>/)
```

### Using the CSP solver from Python

```python
from src.knowledge_base import load_knowledge_base
from src.csp import make_problem, backtracking_search, is_valid

kb = load_knowledge_base("data/scenarios/example")
problem = make_problem(kb)

schedules, nodes = backtracking_search(problem)              # first valid schedule
every, nodes = backtracking_search(problem, limit=None)      # every valid schedule
plain, nodes = backtracking_search(problem, use_mrv=False,
                                   use_forward_checking=False)  # compare the heuristics
```

`nodes` counts the search nodes visited, which shows how much MRV and forward checking prune.

## Example outputs

### Best schedule (menu option 2, example scenario)

```text
  Schedule                           Cost  Valid
  Run as early as possible         13.553  yes
  Random-restart hill climbing      9.816  yes
  Simulated annealing               9.818  yes

Best schedule (Random-restart hill climbing):

  Appliance              kW  Runs
  washing_machine       2.0  21:30-23:00  (noisy)
  dishwasher            1.8  21:00-23:00  (noisy)
  immersion_heater      3.0  03:00-04:00
  ev_charger            7.0  02:00-05:00
```

The optimised schedule scores about 28% lower than the baseline. It moves the EV charger and immersion heater onto the cheap night rate and finishes the noisy appliances before quiet hours start at 23:00.

### Battery controller (menu option 3, example scenario)

```text
00:00  soc= 6.25 kWh  demand= 0.3 kW  charge_grid  cheap night rate and the battery is below its overnight target (room kept for tomorrow's solar); ...
01:00  soc=  7.0 kWh  demand= 0.3 kW  -            quiet hours, so do not run noisy appliances
08:00  soc= 7.18 kWh  demand= 0.6 kW  charge_solar spare solar beyond the home's demand, with room in the battery
17:00  soc= 9.94 kWh  demand= 0.8 kW  discharge    peak tariff, so importing now is costly; costly period and the battery has usable charge; ...
```

### Dashboard (menu option 4, example scenario)

![SHEMS dashboard for the example scenario](outputs/example/images/dashboard.png)

### Evaluation across the scenarios

![Baseline vs optimised schedule in each scenario](outputs/evaluation/images/savings_by_scenario.png)

Optimising cuts the daily cost by 24–28% in the scenarios without much solar, by moving usage to cheaper times. The energy bought from the grid stays the same. With high solar it cuts cost by 66% and grid energy by 67%, because appliances move into the sunny hours. In the restricted-supply scenario the baseline breaks the supply limit (hatched), but the optimised schedule does not.

![Local search quality and the cost of finding the optimum](outputs/evaluation/images/algorithm_scaling.png)

Random-restart hill climbing found the true optimum in every scenario. Plain hill climbing and simulated annealing come close on the smaller problems but fall short on `high_solar`, where the exhaustive search has to check about 1.4 million valid schedules.

### All generated files

For each scenario, `outputs/<scenario>/images/` holds the dashboard and its five charts: energy use, electricity price, carbon intensity, battery charge (if the scenario has a battery) and schedule cost. `outputs/evaluation/` holds the two evaluation charts above, the numbers they are drawn from (`data/results.json`) and the saved output of `src.evaluation` (`data/evaluation_results.txt`).

## Tests

```bash
pytest -v
```

There are 123 tests:

| File | Tests | Covers |
|---|---|---|
| [test_knowledge_base.py](tests/test_knowledge_base.py) | 15 | Time slots, graph queries, tariffs, bad input |
| [test_rules.py](tests/test_rules.py) | 21 | Each rule, chaining, explanations, a full day |
| [test_controller.py](tests/test_controller.py) | 10 | Battery on top of the schedule, supply limit |
| [test_csp.py](tests/test_csp.py) | 30 | Domains, constraints, MRV, forward checking, backtracking |
| [test_localsearch.py](tests/test_localsearch.py) | 22 | Cost function, neighbours, hill climbing, annealing |
| [test_scheduler.py](tests/test_scheduler.py) | 4 | Every schedule is valid, the searches beat the baseline |
| [test_visualisation.py](tests/test_visualisation.py) | 3 | Demand totals, every chart is written |
| [test_evaluation_charts.py](tests/test_evaluation_charts.py) | 6 | Evaluation charts, saved results reused |
| [test_cli.py](tests/test_cli.py) | 7 | Menu options and switching scenario |
| [test_integration.py](tests/test_integration.py) | 5 | Every scenario through every module |

GitHub Actions ([.github/workflows/tests.yml](.github/workflows/tests.yml)) runs the full suite on Python 3.10 and 3.12 for every push and pull request to `main`.

## Scenario format

A scenario is a folder holding four JSON files. Times are `"HH:MM"` strings on the hour or half hour, from `00:00` to `24:00`. A time window can wrap past midnight, e.g. `"18:00"` to `"07:00"`.

**`appliances.json`** is a list of appliances, each either flexible or fixed:

```json
{ "name": "dishwasher", "power_kw": 1.8, "duration_minutes": 120,
  "flexible": true, "noisy": true, "earliest": "20:00", "latest_finish": "07:00" }

{ "name": "oven", "power_kw": 2.5, "duration_minutes": 60,
  "flexible": false, "start": "18:00" }
```

**`home.json`** holds the supply limit, a 24-value hourly base load, and optionally a 24-value hourly solar profile and a battery:

```json
{ "supply_limit_kw": 12.0,
  "base_load_kw_hourly": [0.3, 0.3, "... 24 values"],
  "solar_kw_hourly":     [0, 0, "... 24 values"],
  "battery": { "capacity_kwh": 10.0, "max_charge_kw": 5.0, "max_discharge_kw": 5.0,
               "initial_charge_kwh": 4.0, "min_charge_kwh": 1.0, "efficiency": 0.9 } }
```

**`occupancy.json`** lists the time ranges when someone is home and the quiet hours:

```json
{ "home":  [["00:00", "08:30"], ["17:30", "24:00"]],
  "quiet": [["23:00", "07:00"]] }
```

**`tariff.json`** holds the price periods, which must cover every slot exactly once, and a 24-value hourly carbon intensity:

```json
{ "periods": [
    { "name": "night", "times": [["23:00", "08:00"]], "price_eur_per_kwh": 0.18 },
    { "name": "day",   "times": [["08:00", "17:00"], ["19:00", "23:00"]], "price_eur_per_kwh": 0.34 },
    { "name": "peak",  "times": [["17:00", "19:00"]], "price_eur_per_kwh": 0.42 } ],
  "carbon_g_per_kwh_hourly": [220, 210, "... 24 values"] }
```

The example prices are illustrative and follow the structure of Irish smart time-of-use tariffs.

To add a scenario, copy `data/scenarios/example/` to a new folder and edit the files. A flexible appliance whose time window is shorter than its run time is rejected when the problem is built.

## Changes from the proposal

All four techniques in the [proposal](proposal/proposal.md) were built, but some design details changed:

1. **One start time per appliance**, not on/off in every slot. Appliances like a dishwasher can't pause mid-cycle, the search space is smaller, and the CSP and local search share one schedule format.
2. **The battery is run by the controller**, not the search, so every battery decision has a written reason. As a result, the battery doesn't affect which schedule is picked (see the known limitation above).
3. **Every appliance runs.** Each one is a task the household needs done, so the system decides when, not whether.
4. **Local search uses penalties** instead of searching only the CSP's valid schedules. It can pass through invalid schedules on the way to better ones, and it still reaches the true optimum in every scenario.
5. **The EV is scheduled**, not controlled by a rule. Solar is in the cost function, so the search moves the EV charger into sunny hours when that is cheaper.
6. **Discharge depends on the battery's reserve**, not a 50% threshold, so more stored energy is used at peak times.
7. **Plain functions instead of the AIMA lab classes.** The code keeps the AIMA split between problem and algorithm: `make_problem` defines the problem once, and every algorithm takes it as input (see [AIMA problem formulation](#aima-problem-formulation)). It uses a dictionary rather than the lab's `Problem` and `Node` classes, which kept each part small and easy to test.

## Team contribution statement

Each member owned one part of the system and its tests, and the parts were joined through the shared knowledge base and schedule format. Work was merged through pull requests on GitHub.

| Student | Role | Primary Responsibilities | GitHub |
|---|---|---|---|
| Dillon Thornton | Knowledge Base & Data Model | Built the knowledge base and data model ([src/knowledge_base.py](src/knowledge_base.py)): loads a scenario's four JSON files into a knowledge graph with an `is_a` class hierarchy, plus the tariff timetable, occupancy and hourly profiles. Wrote the query functions every other module uses (`query_graph`, `appliances_of_type`, `price`, `hourly_value`, `facts_at`), validation that rejects bad times, duplicate names, overlapping or incomplete tariffs and unknown appliance types, and the `describe_kb` scenario summary. Created the example scenario and the knowledge base tests ([tests/test_knowledge_base.py](tests/test_knowledge_base.py)). | [dillon329](https://github.com/dillon329) |
| Alex Rolff | CSP Scheduler & Search | Built the constraint satisfaction scheduler ([src/csp.py](src/csp.py)): the shared problem definition, the quiet-hours and supply-limit constraints with `is_valid`, node consistency, and backtracking with MRV and forward checking. The evaluation uses the search to find the true optimum. | [roflalex](https://github.com/roflalex) |
| Seanne Oriemo | Rule-Based Controller | Built the rule-based expert system: the forward-chaining rules with a written reason for each decision ([src/rules.py](src/rules.py)) and the battery controller that runs them across the day on top of the optimised schedule, within the supply limit ([src/controller.py](src/controller.py)), with their tests ([tests/test_rules.py](tests/test_rules.py), [tests/test_controller.py](tests/test_controller.py)). Set up the GitHub repository and co-wrote the proposal. | [SeanneDSAI](https://github.com/SeanneDSAI) |
| Arshdip Chera | Local Search & Optimisation | I built the local search that finds the cheapest, lowest carbon schedule from start times that are within valid windows. the cost function: electricity bill and carbon priced at 0.000083 euro per gram along with a 10 euro pentaly for any or each rule broken. Neighbour generation, steepest-descent hill climbing, random-restart hill climbing and simulated annealing for comparison ([src/localsearch.py](https://github.com/SeanneDSAI/smart-home-energy-management-system/blob/main/src/localsearch.py)). On the example scenario it reaches a cost of 9.816 from a random start. Agreed the shared problem format with the CSP scheduler. | [AshACxx](https://github.com/AshACxx) |
| Karl Ypil | Testing & Evaluation | Created unit tests for the CSP and local search algorithms, expanded the controller tests and added integration tests across all four scenarios. Created three additional household scenarios and developed the evaluation script to compare algorithm performance, schedule validity, electricity costs, carbon emissions and optimality using exhaustive search. | [Kpil06](https://github.com/Kpil06) |
| Allen Lapitan | Integration & Documentation | Joined the parts into a working system: the menu ([main_cli.py](main_cli.py)), the scheduler ([src/scheduler.py](src/scheduler.py)), the charts and dashboard ([src/visualisation.py](src/visualisation.py)) and the evaluation charts ([src/evaluation_charts.py](src/evaluation_charts.py)), with their tests. Wrote this README and co-wrote the proposal. | [lentenamen](https://github.com/lentenamen) |

## Use of Generative AI Tools

As the assignment allows, generative AI tools were used and are acknowledged here. Each member is responsible for, and can explain, their own part.

| Student | AI tools and what they were used for |
|---|---|
| Allen Lapitan | Claude Code was used to assist in integration, visualisations, debugging, writing tests, documentation and as a learning aid for explaining code, algorithms and advice for improving the project. |
| Alex Rolff | Claude Code was used as a learning aid for explaining algorithms and an assistance in fixing bugs and optimising code
| Seanne Oriemo | Claude was used to assist in drafting and reviewing the rule-based controller and its rules ([src/rules.py](src/rules.py), [src/controller.py](src/controller.py)), writing tests, debugging, Git and GitHub workflows and as a learning aid for explaining forward chaining, constraint satisfaction and local search. |
| Karl Ypil | ChatGPT was used to assist with developing unit and integration tests, planning household scenarios, writing the evaluation script and debugging. It was also used as a learning aid to explain algorithms, interpret evaluation results and provide guidance on Git and GitHub workflows. |
| Arshdip Chera | Claude was used to explain concepts i struggled with such as annealing, suggested the structure of the cost function and helped to debug major errors and fix git problems. Used as a learning aid for algorithms as well and evaluate if the code met certain requirements|
| Dillon Thornton | Claude was used to help create an example scenario and assist with the tests. It also helped me optimise and debug my code, review it against other team roles, fix Git problems, and learn about knowledge representation. |
