"""Nurse scheduling that minimizes the number of daily-hour violations."""
from ortools.sat.python import cp_model

# 此範例在基本護士排班問題上，增加了每位護士的每日工時上限，
# 同時允許違反該上限。目標是最小化所有護士的違規天數總和。
# 當護士在某一天的工作時數超過允許的時數時，即發生違規。

# 若沒有可行解（約束衝突過多），求解器會回傳 INFEASIBLE 或 UNKNOWN；但因為我們允許 violation = 1，通常會有可行解，且 solver 會嘗試把違規天數降到最低。

# 保留了「每個班恰好一人」與「平均分配班次（min/max per nurse）」等約束，若要先放寬平均分配可把那段註解掉。

def main() -> None:
    # --------------------
    # Data
    # --------------------
    num_nurses = 4
    num_shifts = 4  # e.g., 0: 08-12, 1:12-16, 2:16-20, 3:11-14
    num_days = 3
    all_nurses = range(num_nurses)
    all_shifts = range(num_shifts)
    all_days = range(num_days)

    # Define shift times (start_hour, end_hour) and durations (hours).
    shift_times = {
        0: (8, 12),   # 4h
        1: (12, 16),  # 4h
        2: (16, 20),  # 4h
        3: (11, 14),  # 3h, overlaps with 0 & 1
    }
    shift_durations = {s: shift_times[s][1] - shift_times[s][0] for s in all_shifts}

    max_hours_per_day = 8  # daily hours limit (hard unless violation=1)
    # --------------------
    # Model
    # --------------------
    model = cp_model.CpModel()

    # shift boolean variables: shifts[(n,d,s)] == 1 if nurse n works shift s on day d.
    shifts = {}
    for n in all_nurses:
        for d in all_days:
            for s in all_shifts:
                shifts[(n, d, s)] = model.new_bool_var(f"shift_n{n}_d{d}_s{s}")

    # Each shift (for each day) must be assigned to exactly one nurse.
    for d in all_days:
        for s in all_shifts:
            model.add_exactly_one(shifts[(n, d, s)] for n in all_nurses)

    # 限制條件：防止同一位護士在同一天被分配到重疊的班次
    # 
    # 說明：
    # 1. 這個限制確保每位護士在同一天內不會同時被安排兩個或多個班次
    # 2. 採用成對比較(pairwise)的方式，檢查所有可能的班次組合
    # 3. 例如：如果護士A在某天已被安排早班(8:00-16:00)，
    #    就不能再被安排與之重疊的中班(12:00-20:00)或晚班(16:00-24:00)
    # 4. 這是排班系統中的硬性限制(hard constraint)，必須嚴格遵守
    # 5. 實作方式通常是：對於每位護士的每一天，檢查所有班次對，
    #    確保同一時間最多只被分配一個班次
    def overlap(a, b):
        return not (a[1] <= b[0] or b[1] <= a[0])

    for n in all_nurses:
        for d in all_days:
            for s1 in all_shifts:
                for s2 in all_shifts:
                    if s1 < s2 and overlap(shift_times[s1], shift_times[s2]):
                        model.add(shifts[(n, d, s1)] + shifts[(n, d, s2)] <= 1)

    # --------------------
    # Violation variables (one per nurse per day): 1 if that day exceeds max_hours_per_day
    # --------------------
    violation = {}
    # 用大 M（Big-M）技巧把「若 violation = 0 則必須 ≤ 上限」這個邏輯寫成線性約束，最後把 sum(violation) 當作目標最小化
    M = sum(shift_durations.values())
    for n in all_nurses:
        for d in all_days:
            violation[(n, d)] = model.new_bool_var(f"violation_n{n}_d{d}")

    # 使用 Big-M 技巧連結 sum_hours 與 violation：
    # Big-M 技巧是將「條件約束」轉換為線性約束的常用方法
    # 
    # 約束式：sum( durations * shifts ) - max_hours_per_day <= M * violation
    # 
    # 當 violation = 0 時（沒有違規）：
    #   => sum_hours - max_hours_per_day <= M * 0
    #   => sum_hours - max_hours_per_day <= 0
    #   => sum_hours <= max_hours_per_day  ← 強制遵守工時上限
    # 
    # 當 violation = 1 時（允許違規）：
    #   => sum_hours - max_hours_per_day <= M * 1
    #   => sum_hours - max_hours_per_day <= M
    #   => sum_hours <= max_hours_per_day + M  ← M 夠大時，此約束形同虛設
    # 
    # M 的選擇：需要大於「最大可能超過量」，這裡用所有班次時數總和即可保證足夠大
    for n in all_nurses:
        for d in all_days:
            sum_hours = sum(shift_durations[s] * shifts[(n, d, s)] for s in all_shifts)
            model.add(sum_hours - max_hours_per_day <= M * violation[(n, d)])

    # Optionally: you can still limit number of segments per day, or other rules.
    # (Not added here so we allow multiple non-overlapping segments as long as hours ok or counted as violation.)

    # --------------------
    # Keep average distribution of total shifts (same as original)
    # --------------------
    total_shifts = num_shifts * num_days
    min_shifts_per_nurse = total_shifts // num_nurses
    if total_shifts % num_nurses == 0:
        max_shifts_per_nurse = min_shifts_per_nurse
    else:
        max_shifts_per_nurse = min_shifts_per_nurse + 1

    for n in all_nurses:
        shifts_worked = []
        for d in all_days:
            for s in all_shifts:
                shifts_worked.append(shifts[(n, d, s)])
        model.add(min_shifts_per_nurse <= sum(shifts_worked))
        model.add(sum(shifts_worked) <= max_shifts_per_nurse)

    # --------------------
    # Objective: minimize total number of violation days
    # --------------------
    total_violations = model.new_int_var(0, num_nurses * num_days, "total_violations")
    model.add(total_violations == sum(violation[(n, d)] for n in all_nurses for d in all_days))
    model.minimize(total_violations)

    # --------------------
    # Solve
    # --------------------
    solver = cp_model.CpSolver()
    solver.parameters.linearization_level = 0
    solver.parameters.max_time_in_seconds = 30  # optional time limit
    solver.parameters.num_search_workers = 8

    status = solver.solve(model)

    # --------------------
    # Output
    # --------------------
    status_name = {cp_model.OPTIMAL: "OPTIMAL", cp_model.FEASIBLE: "FEASIBLE",
                   cp_model.INFEASIBLE: "INFEASIBLE", cp_model.UNKNOWN: "UNKNOWN"}
    print("Status:", status_name.get(status, status))

    if status == cp_model.INFEASIBLE:
        print("模型不可行（INFEASIBLE）。請檢查約束或放寬條件。")
        return
    if status == cp_model.UNKNOWN:
        print("求解器回傳 UNKNOWN，可能時間不足或遇到困難。以下列出目前找到的解（若有）。")

    # Print schedule and violation summary
    print(f"\nTotal violation days (minimized): {solver.value(total_violations)}\n")
    for d in all_days:
        print(f"Day {d}:")
        for n in all_nurses:
            # collect shifts this nurse works that day
            worked = []
            total_hours = 0
            for s in all_shifts:
                if solver.value(shifts[(n, d, s)]):
                    worked.append(s)
                    total_hours += shift_durations[s]
            if worked:
                shifts_str = ", ".join(
                    f"{s}({shift_times[s][0]}-{shift_times[s][1]}h,{shift_durations[s]}h)"
                    for s in worked
                )
                vio = solver.value(violation[(n, d)])
                vio_text = "VIOLATION" if vio else "OK"
                print(f"  Nurse {n}: {shifts_str}  -> total {total_hours}h  [{vio_text}]")
            else:
                print(f"  Nurse {n}: does not work")

    # Per-nurse total shifts
    print("\nPer-nurse total shifts in period:")
    for n in all_nurses:
        cnt = sum(solver.value(shifts[(n, d, s)]) for d in all_days for s in all_shifts)
        print(f"  Nurse {n}: {int(cnt)} shifts")

    # Stats
    print("\nStatistics")
    print(f"  - conflicts      : {solver.num_conflicts}")
    print(f"  - branches       : {solver.num_branches}")
    print(f"  - wall time      : {solver.wall_time} s")
    print(f"  - objective value : {solver.objective_value if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else 'N/A'}")


if __name__ == "__main__":
    main()
