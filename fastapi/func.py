from ortools.sat.python import cp_model
import json

def main(num_nurses: int, num_shifts: int, num_days: int, shift_times: dict) -> None:
    # Data.
    all_nurses = range(num_nurses)
    all_shifts = range(num_shifts)
    all_days = range(num_days)
    shift_durations = {s: shift_times[s][1] - shift_times[s][0] for s in all_shifts}

    max_hours_per_day = 8  # 每人每天最多 8 小時
    # Optionally you may also want to limit "段數" per day; 留空表示不用
    max_segments_per_day = None  # e.g., set to 2 to限制每天最多 2 段班

    # Creates the model.
    model = cp_model.CpModel()

    # Creates shift variables.
    # shifts[(n, d, s)]: nurse 'n' works shift 's' on day 'd'.
    shifts = {}
    for n in all_nurses:
        for d in all_days:
            for s in all_shifts:
                shifts[(n, d, s)] = model.new_bool_var(f"shift_n{n}_d{d}_s{s}")

    # Each shift is assigned to exactly one nurse in the schedule period (per day).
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
        # a, b = (start, end)
        return not (a[1] <= b[0] or b[1] <= a[0])

    for n in all_nurses:
        for d in all_days:
            for s1 in all_shifts:
                for s2 in all_shifts:
                    if s1 < s2 and overlap(shift_times[s1], shift_times[s2]):
                        # 如果 s1 與 s2 時間互相重疊，禁止同日同人同時上兩班
                        model.add(shifts[(n, d, s1)] + shifts[(n, d, s2)] <= 1)

    # Limit daily total hours per nurse
    for n in all_nurses:
        for d in all_days:
            model.add(
                sum(shift_durations[s] * shifts[(n, d, s)] for s in all_shifts)
                <= max_hours_per_day
            )
            # 如果也想限制每人每天最多幾段班（可選）
            if max_segments_per_day is not None:
                model.add(sum(shifts[(n, d, s)] for s in all_shifts) <= max_segments_per_day)

    # Try to distribute the shifts evenly, so that each nurse works
    # min_shifts_per_nurse shifts. If this is not possible, some nurses will
    # be assigned one more shift.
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

    # Creates the solver and solve.
    solver = cp_model.CpSolver()
    solver.parameters.linearization_level = 0
    # Enumerate all solutions
    solver.parameters.enumerate_all_solutions = False

    status = solver.Solve(model)
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        schedule = []
        for d in all_days:
            for s in all_shifts:
                for n in all_nurses:
                    if solver.Value(shifts[(n, d, s)]) == 1:
                        schedule.append({
                            "day": d,
                            "shift": s,
                            "nurse": n,
                            "shift_start": shift_times[s][0],
                            "shift_end": shift_times[s][1],
                        })
        return schedule
    else:
        return None

# if __name__ == "__main__":
  
#   num_nurses = 4
#   num_shifts = 3
#   num_days = 3
#   # Define shift times as (start_hour, end_hour)
#   shift_times = {
#     "0": [8, 16],   # 早班 8:00-16:00
#     "1": [12, 20],  # 中班 12:00-20:00
#     "2": [16, 24],  # 晚班 16:00-24:00
#   }

#   schedule = main(num_nurses, num_shifts, num_days, shift_times)
#   if schedule:
#     print(json.dumps(schedule, indent=2))
#   else:
#     print(json.dumps([]))
