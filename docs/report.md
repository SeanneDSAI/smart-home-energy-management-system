# SHEMS: Project Report

**Module:** AINL3001 Knowledge-Driven AI · **Group:** Dream Team Wallahi

This report explains the design decisions behind the Smart Home Energy Management System (SHEMS), how the cost function was chosen, what the evaluation shows, the challenges we met and the system's limitations. The [README](../README.md) covers installation, how to run the system and the architecture. The [proposal](../proposal/proposal.md) gives the original plan.

## 1. Problem

Irish households on time-of-use tariffs pay very different prices for the same electricity depending on when they use it: in our example tariff, €0.18/kWh at night, €0.34 during the day and €0.42 at peak. Appliances such as a dishwasher, washing machine, EV charger and immersion heater can run at many different times. Choosing those times by hand, while staying under the home's supply limit, keeping noisy appliances out of quiet hours and making use of solar and a battery, is tedious and easy to get wrong.

SHEMS models one day as 48 half-hour slots. It decides when each flexible appliance runs and what the battery does in each slot, so that cost and carbon are as low as possible while every constraint is met.

## 2. Approach

The system combines four techniques from the module:

| Technique | Role in SHEMS |
|---|---|
| Knowledge representation | A knowledge graph of appliances, the home and the battery, with an `is_a` class hierarchy, plus the tariff timetable, occupancy and hourly profiles |
| Constraint satisfaction | Appliances are variables, the start slots in each one's time window are its domain, and quiet hours and the supply limit are the constraints. Backtracking with node consistency, MRV and forward checking finds valid schedules. |
| Local search | Random-restart hill climbing and simulated annealing look for the cheapest schedule under a cost function that combines money, carbon and penalties |
| Rule-based reasoning | Forward chaining over eight rules decides the battery action in each slot and gives a written reason for every decision |

Following the AIMA approach used in the labs, `make_problem(kb)` defines the problem once, and every algorithm takes that problem as input. The README's *AIMA problem formulation* table maps the state, actions, goal and the other elements to the code.

## 3. Design decisions

Several decisions changed between the proposal and the final system. Each is explained below, with the alternative we considered and what it cost.

### 3.1 One start time per appliance

**Proposal:** an on, off or defer choice for every device in every slot.
**Final system:** each flexible appliance gets one start slot and runs for its full duration without a break.

A per-slot formulation would let an appliance run in pieces, but a dishwasher or washing machine cycle can't be paused and resumed, so most of those schedules would be meaningless. It would also make the search space far larger: four appliances over 48 slots gives 2^192 on/off patterns, against at most 24 × 19 × 13 × 20 start-time combinations in the example scenario. The single-start formulation also gave the CSP and the local search one shared schedule format, a list of start slots, so `is_valid` can check the output of either.

**Trade-off:** appliances that could genuinely be split, such as EV charging, can't be. An EV that charges partly at night and partly in the afternoon sun can't be represented.

### 3.2 The battery is run by the controller, not the search

**Proposal:** the battery's charge level as part of the search state.
**Final system:** the searches choose the appliance times, then the rule-based controller decides the battery action half hour by half hour, on top of that schedule.

Putting the battery into the search would add a continuous charge level to every state and multiply the number of states. Keeping it in the controller means every battery decision comes with a written reason (for example *"peak tariff, so importing now is costly; costly period and the battery has usable charge"*), which is the explanation the expert-system part of the module asks for. The controller adds the scheduled appliances to the demand, so grid charging leaves room for them under the supply limit.

**Trade-off:** the battery's savings never feed back into which schedule is picked. This is the system's main limitation (Section 6).

### 3.3 Every flexible appliance runs

**Proposal:** decide "when and whether" to run appliances.
**Final system:** every flexible appliance runs, and the system decides only when.

Each appliance stands for a task the household needs done: clean dishes, washed clothes, hot water, a charged car. A system that saves money by skipping one would not be useful, so "whether" was dropped.

### 3.4 Local search uses penalties

**Proposal:** local search over the schedules the CSP had already found valid.
**Final system:** the local search moves through every start time in each appliance's window, and a schedule that breaks a constraint gets a penalty in the cost (Section 4).

Restricting the search to valid schedules would mean either finding them all first, which on `high_solar` is about 1.4 million (Section 5.2), or checking every neighbour against the constraints before each move. With penalties, the search can pass through an invalid schedule on its way to a better valid one. Each result is checked with `is_valid`, and the evaluation shows every result returned by the scheduler is valid in all four scenarios.

**Trade-off:** the CSP and local search work side by side rather than CSP pruning first and local search choosing second. Backtracking is used to find valid schedules and, in the evaluation, to find the true optimum by exhaustive search.

### 3.5 The EV is scheduled, not controlled by a rule

**Proposal:** a rule "if solar surplus and EV connected, charge EV".
**Final system:** the EV charger is a flexible appliance placed by the scheduler.

Solar is part of the cost function (grid import is demand minus solar), so the search already moves the EV into sunny hours when that is cheaper. On `high_solar` it charges from 11:00 to 14:00. A separate rule would have competed with the scheduler over the same appliance. Spare solar that the appliances don't use goes to the battery through the `solar_charge` rule.

### 3.6 Discharge depends on the battery's reserve, not a 50% threshold

**Proposal:** discharge at peak when the battery is above 50%.
**Final system:** discharge in a costly period whenever the battery holds more than its minimum reserve.

A 50% threshold leaves half the stored energy unused during the most expensive hours. Using the reserve as the floor protects the battery while using more of the charge where it saves the most. Overnight grid charging stops at 70% of capacity, which leaves room for the next day's solar.

### 3.7 Plain functions instead of the AIMA lab classes

The labs build `Problem` and `Node` classes. SHEMS keeps the AIMA split between problem and algorithm, since `make_problem` defines the problem and every algorithm takes it as input, but represents the problem as a dictionary and the algorithms as plain functions. Each module can be tested on its own, and the AI code needs nothing beyond the Python standard library. The one class is `Rule` in the expert system, where a fixed record of antecedents, consequent and explanation fits well.

## 4. The cost function

```text
cost = money (EUR) + 0.000083 × carbon (g CO2) + 10 × constraint violations
```

- **Money** is the grid import (demand minus solar, never below zero) in each slot, times that slot's price.
- **Carbon** is the same grid import times the hourly carbon intensity. The weight of €0.000083 per gram is roughly the EU carbon permit price (about €83 per tonne), so carbon is valued at what it costs on the market.
- **A violation** is each kW over the supply limit in a slot, and each slot a noisy appliance runs in quiet hours. The weight of 10 makes one violation cost €10, more than moving any single appliance can save. The most is under €9: the EV charger's 21 kWh at the €0.42 peak price.

**Does the choice of weights matter?** We reran random-restart hill climbing with other weights on three scenarios:

| Change | Effect on the best schedule |
|---|---|
| Carbon weight 0 (money only) | Changes in `example` and `restricted_supply`. The washing machine and dishwasher move earlier in the evening, at the same day-rate price but higher carbon, and the immersion heater moves within the night. |
| Carbon weight ×10 or ×100 | No change in any scenario |
| Penalty weight 1 instead of 10 | No change in any scenario |

So in these scenarios carbon works as a tiebreaker: among schedules with the same price, it picks the cleaner one. At the market rate, carbon makes up about 7% of the example baseline's score (€0.95 of €13.55), which is too little to outweigh a price difference. The penalty weight has a safety margin: even a tenth of it is enough for the search to avoid violations here.

## 5. Evaluation

`src/evaluation.py` runs every algorithm on four scenarios: `example`, `no_solar_battery`, `high_solar` (a 7 kW solar array) and `restricted_supply` (an 8 kW supply limit instead of 12 kW). The local search results are averaged over 10 seeded runs. The full output is in [outputs/evaluation/data/evaluation_results.txt](../outputs/evaluation/data/evaluation_results.txt).

### 5.1 Savings against the baseline

The baseline runs every appliance as early as its time window allows.

| Scenario | Cost (EUR) baseline → optimised | CO2 (kg) | Grid import (kWh) |
|---|---|---|---|
| example | 12.61 → 9.09 (−28%) | 11.39 → 8.77 (−23%) | 38.4 → 38.4 |
| no_solar_battery | 14.47 → 10.95 (−24%) | 12.94 → 10.32 (−20%) | 43.9 → 43.9 |
| high_solar | 9.09 → 3.08 (−66%) | 8.12 → 2.65 (−67%) | 28.5 → 9.4 (−67%) |
| restricted_supply | 12.61 → 9.09 (−28%), baseline **invalid** | 11.39 → 8.79 (−23%) | 38.4 → 38.4 |

Without much solar, the savings come entirely from moving usage to cheaper times: the energy bought stays the same. The EV charger and immersion heater move onto the night rate, and the noisy appliances finish before quiet hours start at 23:00. With high solar, the appliances move into the sunny middle of the day, which cuts grid import by two thirds. In `restricted_supply` the baseline breaks the 8 kW limit. The optimised schedule keeps the same cost but moves the immersion heater from 03:00 to 05:00 so it no longer overlaps the 7 kW EV charger.

### 5.2 How close the local search gets to the optimum

Backtracking with no solution limit finds every valid schedule, and the cheapest of them is the true optimum.

| Scenario | Valid schedules | Exhaustive search time | Hill climbing gap | Random-restart gap | Annealing gap |
|---|---|---|---|---|---|
| example | 6,240 | 0.1 s | 0 | 0 | 0.002 |
| no_solar_battery | 6,240 | 0.1 s | 0 | 0 | 0.002 |
| high_solar | 1,400,320 | 30–85 s | 0.072 | 0 | 0.979 |
| restricted_supply | 2,150 | 0.1 s | 0 | 0 | 0.005 |

Random-restart hill climbing found the true optimum in every scenario, in about 0.1 s even on `high_solar`, where the exhaustive search takes 30 to 85 seconds depending on the machine. On the three smaller problems, plain hill climbing also reaches the optimum, and simulated annealing ends within a fraction of a cent of it.

`high_solar` is harder: its time windows are wider (up to 45 start slots per appliance instead of 13 to 24), and solar makes the cost uneven across the day, so there are more local minima. A single hill climb gets stuck in one of them, and 20 random restarts are enough to escape. Simulated annealing does worst here. With a start temperature of 0.5, cooling of 0.95 and a stop temperature of 0.001, it takes only 122 steps, each moving to one random neighbour, which isn't enough to explore a space this size. A slower cooling schedule would likely close the gap, at the cost of run time.

### 5.3 CSP heuristics

| Scenario | Nodes to find 100 valid schedules (all four variants) | Time without → with forward checking |
|---|---|---|
| example | 108 | 0.9 → 1.9 ms |
| no_solar_battery | 108 | 0.8 → 1.6 ms |
| high_solar | 106 | 1.2 → 2.9 ms |
| restricted_supply | 116 | 1.3 → 1.8 ms |

MRV and forward checking made no difference to the number of nodes in any scenario, and forward checking made the search slower in every scenario, by up to 2.4 times. The reason is that these problems are loosely constrained. Node consistency already removes the start times that break a constraint on their own, such as a noisy appliance in quiet hours, and after that almost every remaining combination is valid. Finding 100 schedules in about 108 nodes means the search almost never hits a dead end, so the heuristics have nothing to prune and forward checking only adds the cost of checking ahead. Even in `restricted_supply`, where the supply limit does bind, only 8 more nodes are needed. A scenario with more appliances and a tighter limit would be needed to show their benefit.

## 6. Challenges

- **Time windows that cross midnight.** Many windows wrap past midnight, for example a dishwasher that may run from 20:00 until 07:00 the next morning. Working with the window's length and wrapping slots with modular arithmetic, rather than comparing slot numbers, made domains, running slots and demand all handle this correctly. The tests check it in the knowledge base, the CSP and the charts.
- **Keeping "valid" consistent.** The CSP's supply-limit check uses the same formula as the cost function's penalty (grid import is demand minus solar), so a schedule the CSP calls valid always has no supply penalty in the local search, and the other way round.
- **Joining independently built parts.** Each member built one part. The shared knowledge base and the shared schedule format let the parts connect, and `scheduler.py` became the single place that picks the best schedule, so the menu and the charts always agree.
- **The controller and the schedule.** At first the controller worked only from the base load and fixed appliances, so it didn't know about the scheduled appliances, and grid charging could push a slot over the supply limit. It now adds the schedule to the demand, and a `supply_guard` rule blocks grid charging when there is no spare supply.
- **The cost of finding the optimum.** The exhaustive search on `high_solar` checks about 1.4 million schedules. The evaluation charts save the results to `results.json`, so later runs redraw the charts in seconds instead of repeating the search.

## 7. Limitations and future work

- **The battery doesn't affect the schedule** (Section 3.2). Searching over the appliance times and the battery together, or running the controller inside the cost function, would let the scheduler place appliances where the battery can cover them.
- **Simulated annealing is under-tuned** (Section 5.2). A slower cooling schedule or several restarts would make it competitive on `high_solar`.
- **The CSP heuristics are untested on hard problems** (Section 5.3). A scenario with more appliances and a tighter supply limit would show what MRV and forward checking save.
- **One day only.** The battery's charge doesn't carry over to the next day, and the overnight charging target of 70% is fixed rather than based on the next day's solar forecast.
- **Fixed profiles.** Solar, base load and carbon are hourly values known in advance. Real forecasts are uncertain, which the reasoning-under-uncertainty part of the module could address.
- **No export.** Solar that neither the home nor the battery can use is wasted rather than sold to the grid.
