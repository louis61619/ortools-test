from ortools.sat.python import cp_model

# 這個 class 單純是為了列出前 5 個解而已
# 這段程式定義了一個「callback 類別」：當求解器找到一個可行解就會呼叫 on_solution_callback()。
# self.value(var) 用來取得目前解中某個變數的值（0 或 1）。
# self.stop_search() 可用來提前停止列舉（在印出 5 個解後就停）。
# solutionCount() 則回傳已列出的解數量。
class NursesPartialSolutionPrinter(cp_model.CpSolverSolutionCallback):
    """Print intermediate solutions."""

    def __init__(self, shifts, num_nurses, num_days, num_shifts, limit):
        cp_model.CpSolverSolutionCallback.__init__(self)
        self._shifts = shifts
        self._num_nurses = num_nurses
        self._num_days = num_days
        self._num_shifts = num_shifts
        self._solution_count = 0
        self._solution_limit = limit

    # 每找到一個解就會被呼叫
    # 這邊印出哪天哪個護理師上哪個班，並在達到限制數量時停止 stop_search()
    def on_solution_callback(self):
        self._solution_count += 1
        print(f"Solution {self._solution_count}")
        for d in range(self._num_days):
            print(f"Day {d + 1}")
            for n in range(self._num_nurses):
                is_working = False
                for s in range(self._num_shifts):
                    if self.value(self._shifts[(n, d, s)]):
                        is_working = True
                        print(f"  Nurse {n + 1} works shift {s + 1}")
                if not is_working:
                    print(f"  Nurse {n + 1} does not work")
        if self._solution_count >= self._solution_limit:
            print(f"Stop search after {self._solution_limit} solutions")
            self.stop_search()

    def solutionCount(self):
        return self._solution_count