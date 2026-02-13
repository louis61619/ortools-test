from datetime import datetime, timedelta
# from ortools.sat.python import cp_model
from typing import List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum


class EmployeeStatus(Enum):
    """員工在職狀態"""
    ACTIVE = "在職"
    RESIGNED = "離職"
    LEAVE = "留停"
    PENDING = "錄取待報到"


class EmployeeType(Enum):
    """員工類型"""
    MONTHLY = "月薪"
    HOURLY = "時薪"


@dataclass
class Employee:
    """員工資料"""
    id: str
    name: str
    status: EmployeeStatus
    employee_type: EmployeeType
    hourly_rate: float = 0.0  # 時薪（時薪人員）
    monthly_hours: float = 0.0  # 當月應排工時（月薪人員）
    accumulated_hours: float = 0.0  # 當月累計工時
    available_time_ranges: List[Tuple[int, int]] = None  # 可上班時間範圍 (小時)
    leave_dates: List[datetime] = None  # 請假日期
    preference_satisfied_count: int = 0  # 偏好滿足計數


@dataclass
class Shift:
    """班別資料"""
    id: str
    name: str
    start_hour: int
    end_hour: int
    required_staff: int  # 人力需求數


@dataclass
class EmployeePreference:
    """員工預排偏好"""
    employee_id: str
    date: datetime
    shift_id: str
    want_to_work: bool  # True: 想上班, False: 不想上班


def is_holiday(date: datetime, holidays: List[datetime]) -> bool:
    """判斷是否為國定假日"""
    return date in holidays


def filter_available_employees(
    employees: List[Employee],
    date: datetime,
    shift: Shift
) -> List[Employee]:
    """
    過濾可用的員工
    排除：離職、留停、錄取待報到、請假、不在可上班時間內的員工
    """
    available = []
    
    for emp in employees:
        # 1. 排除不適當在職狀態的員工
        if emp.status in [EmployeeStatus.RESIGNED, EmployeeStatus.LEAVE, EmployeeStatus.PENDING]:
            continue
        
        # 2. 排除已請假的員工
        if emp.leave_dates and date in emp.leave_dates:
            continue
        
        # 3. 排除不在可上班時間內的員工
        if emp.available_time_ranges:
            is_available = False
            for start, end in emp.available_time_ranges:
                if start <= shift.start_hour < end or start < shift.end_hour <= end:
                    is_available = True
                    break
            if not is_available:
                continue
        
        available.append(emp)
    
    return available


def sort_shifts(
    shifts_schedule: List[Tuple[datetime, Shift]],
    holidays: List[datetime]
) -> List[Tuple[datetime, Shift]]:
    """
    對班次進行排序
    第一層：是否為國定假日（是 > 否）
    第二層：日期（從月初到月底）
    第三層：人力需求數（從高到低）
    """
    def sort_key(item):
        date, shift = item
        is_hol = is_holiday(date, holidays)
        return (
            not is_hol,  # False (holiday) < True (non-holiday)，所以假日優先
            date,  # 日期升序
            -shift.required_staff  # 人力需求降序
        )
    
    return sorted(shifts_schedule, key=sort_key)


def sort_employees(
    employees: List[Employee],
    date: datetime,
    shift: Shift,
    preferences: List[EmployeePreference]
) -> List[Employee]:
    """
    對員工進行排序
    優先級1：員工類型（月薪 > 時薪）
    優先級2：薪資/工時
      - 月薪：當月累計工時最少者優先
      - 時薪：時薪最低者優先
    優先級3：偏好滿足計數（越高越優先被"犧牲"）
    """
    def sort_key(emp: Employee):
        # 優先級1：員工類型（月薪=0，時薪=1，月薪優先）
        type_priority = 0 if emp.employee_type == EmployeeType.MONTHLY else 1
        
        # 優先級2：薪資/工時
        if emp.employee_type == EmployeeType.MONTHLY:
            # 月薪：累計工時越少越優先（升序）
            salary_priority = emp.accumulated_hours
        else:
            # 時薪：時薪越低越優先（升序）
            salary_priority = emp.hourly_rate
        
        # 優先級3：偏好滿足計數（越高越後面，因為要優先"犧牲"計數高的）
        preference_priority = -emp.preference_satisfied_count
        
        return (type_priority, salary_priority, preference_priority)
    
    return sorted(employees, key=sort_key)


def schedule_shifts(
    start_date: datetime,
    end_date: datetime,
    employees: List[Employee],
    shifts: List[Shift],
    holidays: List[datetime],
    preferences: List[EmployeePreference]
) -> Dict[datetime, Dict[str, List[str]]]:
    """
    排班主函數
    
    參數：
        start_date: 開始日期
        end_date: 結束日期
        employees: 員工列表
        shifts: 班別列表
        holidays: 國定假日列表
        preferences: 員工預排偏好列表
    
    回傳：
        Dict[datetime, Dict[shift_id, List[employee_id]]]
        每天每個班別排班的員工ID列表
    """
    # 建立日期列表
    dates = []
    current = start_date
    while current <= end_date:
        dates.append(current)
        current += timedelta(days=1)
    
    # 建立班次排程列表 (日期, 班別) 組合
    shifts_schedule = [(date, shift) for date in dates for shift in shifts]
    
    # 排序班次
    sorted_schedule = sort_shifts(shifts_schedule, holidays)
    
    # 初始化結果
    result = {date: {shift.id: [] for shift in shifts} for date in dates}
    
    # 員工狀態追蹤（複製一份避免修改原始資料）
    emp_states = {emp.id: Employee(
        id=emp.id,
        name=emp.name,
        status=emp.status,
        employee_type=emp.employee_type,
        hourly_rate=emp.hourly_rate,
        monthly_hours=emp.monthly_hours,
        accumulated_hours=emp.accumulated_hours,
        available_time_ranges=emp.available_time_ranges,
        leave_dates=emp.leave_dates,
        preference_satisfied_count=0
    ) for emp in employees}
    
    # 建立偏好查詢字典
    pref_dict = {}
    for pref in preferences:
        key = (pref.employee_id, pref.date, pref.shift_id)
        pref_dict[key] = pref
    
    # 逐個班次進行排班
    for date, shift in sorted_schedule:
        # 過濾可用員工
        available_emps = filter_available_employees(
            list(emp_states.values()),
            date,
            shift
        )
        
        # 進一步過濾：月薪人員不可超過當月應排工時
        shift_hours = shift.end_hour - shift.start_hour
        available_emps = [
            emp for emp in available_emps
            if emp.employee_type == EmployeeType.HOURLY or
               (emp.accumulated_hours + shift_hours <= emp.monthly_hours)
        ]
        
        # 排序員工
        sorted_emps = sort_employees(available_emps, date, shift, preferences)
        
        # 指派員工到班次
        assigned_count = 0
        for emp in sorted_emps:
            if assigned_count >= shift.required_staff:
                break
            
            # 檢查偏好
            pref_key = (emp.id, date, shift.id)
            pref = pref_dict.get(pref_key)
            
            # 指派員工
            result[date][shift.id].append(emp.id)
            assigned_count += 1
            
            # 更新累計工時
            emp_states[emp.id].accumulated_hours += shift_hours
            
            # 更新偏好滿足計數
            if pref and not pref.want_to_work:
                # 員工不想上班但被指派了，不增加計數（被犧牲）
                pass
            # 注意：想上班的情況不在規格中特別處理
        
        # 更新未被指派員工的偏好滿足計數
        assigned_ids = result[date][shift.id]
        for emp in available_emps:
            if emp.id not in assigned_ids:
                pref_key = (emp.id, date, shift.id)
                pref = pref_dict.get(pref_key)
                if pref and not pref.want_to_work:
                    # 員工不想上班，且確實沒被排到，計數+1
                    emp_states[emp.id].preference_satisfied_count += 1
    
    return result


# 使用範例
if __name__ == "__main__":
    # 建立測試資料
    employees = [
        Employee(
            id="E001",
            name="張三",
            status=EmployeeStatus.ACTIVE,
            employee_type=EmployeeType.MONTHLY,
            monthly_hours=160,
            accumulated_hours=0,
            available_time_ranges=[(0, 24)],
            leave_dates=[]
        ),
        Employee(
            id="E002",
            name="李四",
            status=EmployeeStatus.ACTIVE,
            employee_type=EmployeeType.MONTHLY,
            monthly_hours=160,
            accumulated_hours=20,
            available_time_ranges=[(0, 24)],
            leave_dates=[]
        ),
        Employee(
            id="E003",
            name="王五",
            status=EmployeeStatus.ACTIVE,
            employee_type=EmployeeType.HOURLY,
            hourly_rate=180,
            available_time_ranges=[(0, 24)],
            leave_dates=[]
        ),
    ]
    
    shifts = [
        Shift(id="S001", name="早班", start_hour=8, end_hour=16, required_staff=2),
        Shift(id="S002", name="晚班", start_hour=16, end_hour=24, required_staff=1),
    ]
    
    start_date = datetime(2026, 2, 1)
    end_date = datetime(2026, 2, 3)
    holidays = [datetime(2026, 2, 1)]  # 2/1是假日
    
    preferences = [
        EmployeePreference("E001", datetime(2026, 2, 1), "S001", want_to_work=False),
        EmployeePreference("E002", datetime(2026, 2, 2), "S002", want_to_work=False),
    ]
    
    # 執行排班
    result = schedule_shifts(start_date, end_date, employees, shifts, holidays, preferences)
    
    # 輸出結果
    print("排班結果：")
    for date in sorted(result.keys()):
        print(f"\n日期: {date.strftime('%Y-%m-%d')}")
        for shift_id, emp_ids in result[date].items():
            shift_name = next(s.name for s in shifts if s.id == shift_id)
            print(f"  {shift_name} ({shift_id}): {', '.join(emp_ids) if emp_ids else '無人排班'}")
