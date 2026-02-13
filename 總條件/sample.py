from ortools.sat.python import cp_model
import random

employees = [f"E{i}" for i in range(8)]
days = list(range(7))        # 0..6
shifts = ["M", "E"]          # Morning / Evening
shift_hours = {"M": 8, "E": 8}

# 優先級 1：最低人力需求
demand = {(d,s): (3 if s=="M" else 2) for d in days for s in shifts}

# 優先級 3：可上班與否
availability = {
    (e,d,s): 1 if random.random() > 0.1 else 0
    for e in employees for d in days for s in shifts
}

# 優先級 2：工時規則
max_week_hours = {e: 40 for e in employees}

# 優先級 4：目標工時
target_hours = {e: 36 for e in employees}

# 優先級 5 / 6：偏好
prefer = {(e,d,s): 1 if random.random() > 0.7 else 0
          for e in employees for d in days for s in shifts}

avoid = {(e,d,s): 1 if random.random() < 0.05 else 0
         for e in employees for d in days for s in shifts}


model = cp_model.CpModel()

# x[e,d,s] = 1 表示員工 e 被排到 d,s
x = {}
for e in employees:
    for d in days:
        for s in shifts:
            x[(e,d,s)] = model.NewBoolVar(f"x_{e}_{d}_{s}")


for d in days:
    for s in shifts:
        model.Add(
            sum(x[(e,d,s)] for e in employees) >= demand[(d,s)]
        )

for e,d,s in availability:
    if availability[(e,d,s)] == 0:
        model.Add(x[(e,d,s)] == 0)

# 每日最多一班
for e in employees:
    for d in days:
        model.Add(sum(x[(e,d,s)] for s in shifts) <= 1)

# 每週工時上限
for e in employees:
    model.Add(
        sum(shift_hours[s] * x[(e,d,s)]
            for d in days for s in shifts)
        <= max_week_hours[e]
    )

under = {}
over = {}

for e in employees:
    under[e] = model.NewIntVar(0, 100, f"under_{e}")
    over[e]  = model.NewIntVar(0, 100, f"over_{e}")

    total_hours = sum(
        shift_hours[s] * x[(e,d,s)]
        for d in days for s in shifts
    )

    model.Add(total_hours + under[e] - over[e] == target_hours[e])

missing_prefer = []
for e,d,s in prefer:
    if prefer[(e,d,s)] == 1:
        miss = model.NewBoolVar(f"miss_pref_{e}_{d}_{s}")
        model.Add(x[(e,d,s)] == 0).OnlyEnforceIf(miss)
        model.Add(x[(e,d,s)] == 1).OnlyEnforceIf(miss.Not())
        missing_prefer.append(miss)

undesired = []
for e,d,s in avoid:
    if avoid[(e,d,s)] == 1:
        u = model.NewBoolVar(f"undesired_{e}_{d}_{s}")
        model.Add(x[(e,d,s)] == 1).OnlyEnforceIf(u)
        model.Add(x[(e,d,s)] == 0).OnlyEnforceIf(u.Not())
        undesired.append(u)


W4 = 100     # 工時偏差
W5 = 10      # 沒滿足想上班
W6 = 1       # 排到不想上班

model.Minimize(
    W4 * sum(under[e] + over[e] for e in employees)
    + W5 * sum(missing_prefer)
    + W6 * sum(undesired)
)


solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 30
status = solver.Solve(model)

if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
    for d in days:
        for s in shifts:
            assigned = [e for e in employees if solver.Value(x[(e,d,s)]) == 1]
            print(f"Day {d} Shift {s}: {assigned}")
else:
    print("No feasible solution")
