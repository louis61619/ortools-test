# from ortools.sat.python import cp_model


# model = cp_model.CpModel()

num_shifts = 4 
# range(0, 4) 可迭代物件，產生 0,1,2,3
all_shifts = range(num_shifts)

shift_times = {
    0: (8, 12),
    1: (12, 16),
    2: (16, 20),
    3: (11, 14),
}
shift_durations = {s: shift_times[s][1] - shift_times[s][0] for s in all_shifts}

print(all_shifts)
print("\nStatistics",  shift_durations)

