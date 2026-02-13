"""Example of a simple nurse scheduling problem."""
from ortools.sat.python import cp_model
from lib.printer import NursesPartialSolutionPrinter

# 問題：有 4 個護理師、3 個班次、3 天，程式要分配誰在哪天哪個班次工作，滿足每個班次正好一個人、每個人每天最多上 1 班，並盡量把班次在護理師間平均分配。最後列出前 5 個可行解

def main() -> None:
    # Data.
    # num_nurses、num_shifts、num_days 分別是護理師數、每天的班次數、總天數。
    num_nurses = 4
    num_shifts = 3
    num_days = 3
    # range(...) 產生一個從 0 到 n-1 的整數序列，方便做 for 迴圈
    all_nurses = range(num_nurses)
    all_shifts = range(num_shifts)
    all_days = range(num_days)

    # 建一個 CP-SAT 模型容器，接下來把變數、約束放進這個 model
    model = cp_model.CpModel()

    # Creates shift variables.
    # shifts[(n, d, s)]: 護理師 n 在第 d 天上第 s 個班.
    # model.new_bool_var(f"shift_n{n}_d{d}_s{s}") 會產生布林決策變數寫入 ortools 模型，透過 shifts[(n, d, s)] 可以取得這個變數，shifts 是一個字典（物件）
    shifts = {}
    for n in all_nurses:
        for d in all_days:
            for s in all_shifts:
                shifts[(n, d, s)] = model.new_bool_var(f"shift_n{n}_d{d}_s{s}")

    # add_exactly_one(...) 表示在指定集合中的布林變數恰好有一個為 1（True）。
    # 這裡的集合是所有護理師 n 的 shifts[(n,d,s)]。所以：對於固定的「某一天 d 的某班 s」，恰好一個護理師被分配到這個班。
    # exactly_one 意味著「不能 0 人，也不能 2 人以上」，剛好 1 人
    for d in all_days:
        for s in all_shifts:
            model.add_exactly_one(shifts[(n, d, s)] for n in all_nurses)

    # add_at_most_one(...) 表示指定集合中最多一個為 1。
    # 這裡對每個 (護理師 n, 天 d) 的所有班次做約束，保證某護理師同一天不會被安排上多個班（例如同一天既上早班又上晚班的情況被禁止）
    for n in all_nurses:
        for d in all_days:
            model.add_at_most_one(shifts[(n, d, s)] for s in all_shifts)

    # 先算出每人的最小／最大班數
    # 對每個護理師 n，把他所有 shifts[(n,d,s)] 加起來（sum），分別加兩個不等式：
    # sum >= min_shifts_per_nurse
    # sum <= max_shifts_per_nurse
    # 因為 sum 是布林變數的和，這等於該護理師在整個期間被分配到的班次數。
    # 效果：每位護理師被限制在 2 到 3 班之間
    min_shifts_per_nurse = (num_shifts * num_days) // num_nurses
    if num_shifts * num_days % num_nurses == 0:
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

    # 建立求解器並設定參數
    solver = cp_model.CpSolver()
    # linearization_level：一個進階參數，影響內部如何把某些約束線性化，預設值是 1，這裡設成 0 以加快求解速度
    solver.parameters.linearization_level = 0
    # enumerate_all_solutions 設成 True，表示要求解器列出所有可行解（而不只是找到一個解就停止）
    solver.parameters.enumerate_all_solutions = True
   

    # 建立 NursesPartialSolutionPrinter 物件，並設定只列出前 5 個解
    solution_limit = 3
    solution_printer = NursesPartialSolutionPrinter(
        shifts, num_nurses, num_days, num_shifts, solution_limit
    )

    # solver.solve(model, solution_printer) 開始求解，把前面定義的 callback 傳入，求解器在找到每個解時會呼叫它
    solver.solve(model, solution_printer)

    # 最後印出統計數據
    print("\nStatistics")
    # 衝突數、分支數、耗費時間、找到的解數量
    print(f"  - conflicts      : {solver.num_conflicts}")
    print(f"  - branches       : {solver.num_branches}")
    print(f"  - wall time      : {solver.wall_time} s")
    print(f"  - solutions found: {solution_printer.solutionCount()}")


if __name__ == "__main__":
    main()

# 後續需要處理班表時間、排班偏好、薪資等複雜條件時，可以在這個基礎上增加更多變數和約束條件
# 在此基礎上要做成一個通用函數，接受班別時間、多段班、人數、天數、偏好、薪資、國定假日、最低工時等參數，最後封裝成 api 供外部呼叫