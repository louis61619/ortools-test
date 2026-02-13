# schedule_example.py
# 執行失敗
import pulp
import random

# -----------------------
# Sample data generator
# -----------------------
def generate_sample_data():
    E = [f"E{i}" for i in range(8)]   # 8 employees
    D = [f"Day{d}" for d in range(7)] # 7 days
    S = ["Morning", "Evening"]        # 2 shifts per day
    hours = {"Morning":8, "Evening":8}

    # demand: 每班至少人數（優先級1）
    demand = {(d,s): 3 if s=="Morning" else 2 for d in D for s in S}

    # availability: 大部分可上，但少數不可上
    avail = {}
    for e in E:
        for d in D:
            for s in S:
                avail[(e,d,s)] = 1 if random.random() > 0.08 else 0

    # max hours per week (優先級2)
    max_hours_week = {e: 40 for e in E}

    # target hours (優先級4) - we try to keep near this
    target_hours = {e: 35 for e in E}

    # preferences: +1 表示願意， -1 表示不願意
    pref_pos = {}
    pref_neg = {}
    for e in E:
        for d in D:
            for s in S:
                r = random.random()
                pref_pos[(e,d,s)] = 1 if r>0.7 else 0
                pref_neg[(e,d,s)] = 1 if r<0.05 else 0

    return E,D,S,hours,demand,avail,max_hours_week,target_hours,pref_pos,pref_neg

# -----------------------
# Build model
# -----------------------
def build_and_solve():
    E,D,S,hours,demand,avail,max_hours_week,target_hours,pref_pos,pref_neg = generate_sample_data()

    prob = pulp.LpProblem("Scheduling", pulp.LpMinimize)

    # decision vars
    x = pulp.LpVariable.dicts("x", (E,D,S), lowBound=0, upBound=1, cat="Binary")

    # slack variables for soft constraints
    under = pulp.LpVariable.dicts("under", E, lowBound=0)
    over  = pulp.LpVariable.dicts("over", E, lowBound=0)

    # violation counts for prefs (we'll count number of undesired assignments)
    undesired = pulp.LpVariable.dicts("undesired", (E,D,S), lowBound=0, upBound=1, cat="Binary")
    missing_pref = pulp.LpVariable.dicts("missing_pref", (E,D,S), lowBound=0, upBound=1, cat="Binary")

    # -----------------------
    # Hard constraints (priority 1 & 2)
    # -----------------------
    # priority 1: meet demand (最低人力需求)  --> make as hard constraint
    for d in D:
        for s in S:
            prob += pulp.lpSum(x[e][d][s] for e in E) >= demand[(d,s)], f"demand_{d}_{s}"

    # availability (cannot assign if not available)
    for e in E:
        for d in D:
            for s in S:
                if avail[(e,d,s)] == 0:
                    prob += x[e][d][s] == 0, f"avail_{e}_{d}_{s}"

    # each employee at most 1 shift per day (example hard rule)
    for e in E:
        for d in D:
            prob += pulp.lpSum(x[e][d][s] for s in S) <= 1, f"one_shift_day_{e}_{d}"

    # max hours per week (hard)
    for e in E:
        prob += pulp.lpSum(hours[s]*x[e][d][s] for d in D for s in S) <= max_hours_week[e], f"max_hours_{e}"

    # -----------------------
    # Soft constraints (priority 4,5,6)
    #  We'll minimize violations with weights
    # -----------------------
    # link under/over to reach target_hours
    for e in E:
        total_hours = pulp.lpSum(hours[s]*x[e][d][s] for d in D for s in S)
        prob += total_hours + under[e] - over[e] == target_hours[e], f"target_hours_{e}"

    # preferences: if pref_neg==1 and assigned => undesired = 1
    for e in E:
        for d in D:
            for s in S:
                # undesired >= x + pref_neg - 1
                prob += undesired[(e,d,s)] >= x[e][d][s] + pref_neg[(e,d,s)] - 1
                # missing_pref >= pref_pos - x (if pref_pos=1 and not assigned => missing_pref=1)
                prob += missing_pref[(e,d,s)] >= pref_pos[(e,d,s)] - x[e][d][s]

    # -----------------------
    # Objective: weighted sum of violations
    # Priority mapping (higher number = worse)
    # We'll set weights so that higher priority dominates.
    # -----------------------
    # Example weights: choose base large enough
    base = 1000
    W = {
        1: base**5,  # demand (but we have demand as hard constraint already)
        2: base**4,  # labour rules (hard)
        3: base**3,  # avoid assigning on store holiday / unavailability (we enforced)
        4: base**2,  # target hours deviation
        5: base**1,  # missing preferred shift
        6: base**0   # undesired assigned
    }

    obj = pulp.lpSum(W[4]*(under[e]+over[e]) for e in E) \
        + pulp.lpSum(W[5]*missing_pref[(e,d,s)] for e in E for d in D for s in S) \
        + pulp.lpSum(W[6]*undesired[(e,d,s)] for e in E for d in D for s in S)

    prob += obj

    # -----------------------
    # Solve
    # -----------------------
    prob.solve(pulp.PULP_CBC_CMD(msg=1, timeLimit=30))

    # -----------------------
    # Output
    # -----------------------
    assignments = []
    for e in E:
        for d in D:
            for s in S:
                if pulp.value(x[e][d][s]) > 0.5:
                    assignments.append((e,d,s))
    print("Assignments:", assignments)
    # show violations summary
    print("Total under/over hours:")
    for e in E:
        print(e, pulp.value(under[e]), pulp.value(over[e]))
    return prob

if __name__ == "__main__":
    build_and_solve()
