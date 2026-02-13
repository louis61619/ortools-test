from ortools.sat.python import cp_model
from datetime import date, timedelta

# -----------------------------
# Sample Data
# -----------------------------
date_range = [date(2025, 3, d) for d in range(1, 8)]
holidays = {date(2025, 3, 3)}

shifts = [
    {"id": "M", "hours": 8, "time": (9, 17)},
    {"id": "E", "hours": 8, "time": (13, 21)},
]

demands = {
    (d, s["id"]): 2 if s["id"] == "M" else 1
    for d in date_range for s in shifts
}

employees = [
    {
        "id": "E1",
        "type": "monthly",
        "status": "active",
        "monthly_target_hours": 160,
        "current_month_hours": 120,
        "hourly_wage": None,
        "available_time": [(9, 21)],
        "leaves": set()
    },
    {
        "id": "E2",
        "type": "monthly",
        "status": "active",
        "monthly_target_hours": 160,
        "current_month_hours": 100,
        "hourly_wage": None,
        "available_time": [(9, 17)],
        "leaves": {date(2025, 3, 4)}
    },
    {
        "id": "E3",
        "type": "hourly",
        "status": "active",
        "hourly_wage": 190,
        "monthly_target_hours": None,
        "current_month_hours": 0,
        "available_time": [(13, 21)],
        "leaves": set()
    },
]

preferences = {
    "E1": {"avoid": {(date(2025, 3, 5), "E")}},
    "E2": {"avoid": set()},
    "E3": {"avoid": {(date(2025, 3, 2), "M")}},
}

# -----------------------------
# Helper Functions
# -----------------------------
def shift_in_available_time(shift, available):
    s_start, s_end = shift["time"]
    return any(s_start >= a and s_end <= b for a, b in available)

def filter_available_employees(employees, d, shift):
    result = []
    for e in employees:
        if e["status"] != "active":
            continue
        if d in e["leaves"]:
            continue
        if not shift_in_available_time(shift, e["available_time"]):
            continue
        result.append(e)
    return result

def sort_open_shifts(slots):
    return sorted(
        slots,
        key=lambda x: (
            0 if x["date"] in holidays else 1,
            x["date"].day,
            -demands[(x["date"], x["shift"]["id"])]
        )
    )

def sort_employees(candidates, pref_counter):
    def key(e):
        return (
            0 if e["type"] == "monthly" else 1,
            e["current_month_hours"] if e["type"] == "monthly" else e["hourly_wage"],
            -pref_counter[e["id"]]
        )
    return sorted(candidates, key=key)

def can_assign(emp, d, shift, assigned):
    model = cp_model.CpModel()
    x = model.NewBoolVar("x")

    if (emp["id"], d) in assigned:
        model.Add(x == 0)

    if emp["type"] == "monthly":
        model.Add(
            emp["current_month_hours"] + shift["hours"] * x
            <= emp["monthly_target_hours"]
        )

    solver = cp_model.CpSolver()
    return solver.Solve(model) == cp_model.FEASIBLE

def update_preference_counters(employees, d, sid, assigned_id, preferences, counter):
    for e in employees:
        if (d, sid) in preferences[e["id"]]["avoid"]:
            if e["id"] != assigned_id:
                counter[e["id"]] += 1

# -----------------------------
# Main Scheduling Function
# -----------------------------
def generate_schedule():
    schedule = {d: [] for d in date_range}
    pref_counter = {e["id"]: 0 for e in employees}
    assigned = set()

    open_slots = [
        {"date": d, "shift": s}
        for d in date_range for s in shifts
    ]

    open_slots = sort_open_shifts(open_slots)

    for slot in open_slots:
        d, shift = slot["date"], slot["shift"]
        sid = shift["id"]
        need = demands[(d, sid)]

        while need > 0:
            candidates = filter_available_employees(employees, d, shift)
            if not candidates:
                break

            candidates = sort_employees(candidates, pref_counter)
            assigned_emp = None

            for e in candidates:
                if can_assign(e, d, shift, assigned):
                    assigned_emp = e
                    break

            if not assigned_emp:
                break

            schedule[d].append((assigned_emp["id"], sid))
            assigned.add((assigned_emp["id"], d))
            assigned_emp["current_month_hours"] += shift["hours"]
            update_preference_counters(
                employees, d, sid, assigned_emp["id"], preferences, pref_counter
            )
            need -= 1

    return schedule

# -----------------------------
# Run
# -----------------------------
if __name__ == "__main__":
    result = generate_schedule()
    for d, items in result.items():
        print(d, items)
