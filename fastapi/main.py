from typing import Union

from fastapi import FastAPI
from pydantic import BaseModel

from .func import main

app = FastAPI()

@app.get("/")
def read_root():
    return {"Hello": "World"}


class ShiftRequest(BaseModel):
    num_employees: int
    num_shifts: int
    num_days: int
    shift_times: dict

@app.post("/getShiftSchedule")
def get_shift_schedule(shift_request: ShiftRequest) -> Union[str, dict]:

    _s = shift_request.model_dump()
    num_employees = _s["num_employees"]
    num_shifts = _s["num_shifts"]
    num_days =  _s["num_days"]
    shift_times = {int(k): tuple(v) for k, v in _s["shift_times"].items()}

    schedule = main(num_employees, num_shifts, num_days, shift_times)

    return { "schedule": schedule }