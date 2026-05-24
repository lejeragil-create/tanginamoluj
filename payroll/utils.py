from decimal import Decimal, ROUND_HALF_UP

from django.db import models

from attendance.models import Attendance, Holiday
from employees.models import Employee
from .models import DeductionRule, SSSBracket, TaxBracket

SSS_BRACKETS = [
    (Decimal('3250'), Decimal('135')),
    (Decimal('3750'), Decimal('157.50')),
    (Decimal('4250'), Decimal('180')),
    (Decimal('4750'), Decimal('202.50')),
    (Decimal('5250'), Decimal('225')),
    (Decimal('5750'), Decimal('247.50')),
    (Decimal('6250'), Decimal('270')),
    (Decimal('6750'), Decimal('292.50')),
    (Decimal('7250'), Decimal('315')),
    (Decimal('7750'), Decimal('337.50')),
    (Decimal('8250'), Decimal('360')),
    (Decimal('8750'), Decimal('382.50')),
    (Decimal('9250'), Decimal('405')),
    (Decimal('9750'), Decimal('427.50')),
    (Decimal('10250'), Decimal('450')),
    (Decimal('10750'), Decimal('472.50')),
    (Decimal('11250'), Decimal('495')),
    (Decimal('11750'), Decimal('517.50')),
    (Decimal('12250'), Decimal('540')),
    (Decimal('12750'), Decimal('562.50')),
    (Decimal('13250'), Decimal('585')),
    (Decimal('13750'), Decimal('607.50')),
    (Decimal('14250'), Decimal('630')),
    (Decimal('14750'), Decimal('652.50')),
    (Decimal('15250'), Decimal('675')),
    (Decimal('15750'), Decimal('697.50')),
    (Decimal('16250'), Decimal('720')),
    (Decimal('16750'), Decimal('742.50')),
    (Decimal('17250'), Decimal('765')),
    (Decimal('17750'), Decimal('787.50')),
]
MAX_SSS_EMPLOYEE_SHARE = Decimal('800')


def _round(value):
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def get_deduction_rule_value(code, default):
    try:
        return DeductionRule.objects.get(code=code).value
    except DeductionRule.DoesNotExist:
        return default


def get_philhealth_rate():
    return get_deduction_rule_value(DeductionRule.PHILHEALTH_RATE, Decimal('0.025'))


def get_pagibig_rate():
    return get_deduction_rule_value(DeductionRule.PAGIBIG_RATE, Decimal('0.01'))


def get_sss_bracket(monthly_salary: Decimal):
    bracket = SSSBracket.objects.filter(
        min_salary__lte=monthly_salary,
    ).filter(
        models.Q(max_salary__gte=monthly_salary) | models.Q(max_salary__isnull=True)
    ).order_by('min_salary').first()
    return bracket


def calculate_sss(monthly_equivalent: Decimal, adjusted_basic: Decimal) -> Decimal:
    if monthly_equivalent <= 0:
        return Decimal('0')

    bracket = get_sss_bracket(monthly_equivalent)
    if bracket is not None:
        share = bracket.employee_share
    else:
        share = get_sss_employee_share(monthly_equivalent)

    if monthly_equivalent != 0:
        share = _round(share * (adjusted_basic / monthly_equivalent))
    return _round(share)


def calculate_philhealth(gross_pay: Decimal) -> Decimal:
    rate = get_philhealth_rate()
    return _round(gross_pay * rate)


def calculate_pagibig(gross_pay: Decimal) -> Decimal:
    rate = get_pagibig_rate()
    return _round(gross_pay * rate)


def get_tax_bracket(monthly_income: Decimal):
    return TaxBracket.objects.filter(
        min_income__lte=monthly_income,
    ).filter(
        models.Q(max_income__gte=monthly_income) | models.Q(max_income__isnull=True)
    ).order_by('min_income').first()


def calculate_withholding_tax(monthly_income: Decimal) -> Decimal:
    bracket = get_tax_bracket(monthly_income)
    if bracket is None:
        return Decimal('0')

    excess = monthly_income - bracket.min_income
    if excess < 0:
        excess = Decimal('0')
    return _round(bracket.base_tax + excess * bracket.percent_over)


def get_sss_employee_share(monthly_salary: Decimal) -> Decimal:
    if monthly_salary <= SSS_BRACKETS[0][0]:
        return SSS_BRACKETS[0][1]
    for threshold, share in SSS_BRACKETS:
        if monthly_salary <= threshold:
            return share
    return MAX_SSS_EMPLOYEE_SHARE


def _total_work_hours(records):
    total = Decimal('0')
    for record in records:
        if record.is_absent:
            continue
        if record.time_in and record.time_out:
            duration = (record.time_out.hour + record.time_out.minute / 60) - (record.time_in.hour + record.time_in.minute / 60)
            if duration > 0:
                total += Decimal(duration)
            else:
                total += Decimal('8')
        else:
            total += Decimal('8')
    return total


def compute_payroll(employee: Employee, period_start, period_end, allowance=Decimal('0'), night_diff=Decimal('0')):
    records = Attendance.objects.filter(employee=employee, date__range=(period_start, period_end))
    absent_count = records.filter(is_absent=True).count()
    late_count = records.filter(is_late=True, is_absent=False).count()
    overtime_hours = records.aggregate(total_overtime=models.Sum('overtime_hours'))['total_overtime'] or Decimal('0')

    holidays = Holiday.objects.filter(date__range=(period_start, period_end))
    holiday_dates = {holiday.date for holiday in holidays}
    holiday_records = records.filter(date__in=holiday_dates)
    holiday_work_count = holiday_records.filter(is_absent=False).count()
    holiday_absence_count = holiday_records.filter(is_absent=True).count()

    if employee.pay_type == 'daily':
        daily_rate = employee.rate
        work_units = records.count()
        basic_pay = daily_rate * Decimal(work_units)
        hourly_rate = daily_rate / Decimal('8')
    elif employee.pay_type == 'monthly':
        daily_rate = employee.rate / Decimal('22')
        work_units = records.count()
        basic_pay = daily_rate * Decimal(work_units)
        hourly_rate = daily_rate / Decimal('8')
    else:
        work_hours = _total_work_hours(records)
        basic_pay = employee.rate * work_hours
        hourly_rate = employee.rate
        daily_rate = hourly_rate * Decimal('8')

    absence_deduction = daily_rate * Decimal(absent_count - holiday_absence_count)
    if absence_deduction < 0:
        absence_deduction = Decimal('0')

    late_deduction = hourly_rate * Decimal(late_count)
    adjusted_basic = basic_pay - absence_deduction - late_deduction
    if adjusted_basic < 0:
        adjusted_basic = Decimal('0')

    holiday_pay = Decimal('0')
    for holiday in holidays:
        if holiday.is_double_pay and holiday.date in holiday_dates:
            record = holiday_records.filter(date=holiday.date, is_absent=False).first()
            if record:
                holiday_pay += daily_rate

    overtime_pay = hourly_rate * Decimal(overtime_hours) * Decimal('1.25')
    gross_pay = adjusted_basic + overtime_pay + allowance + night_diff + holiday_pay
    philhealth = calculate_philhealth(gross_pay)
    pagibig = calculate_pagibig(gross_pay)

    monthly_equivalent = None
    if employee.pay_type == 'monthly':
        monthly_equivalent = employee.rate
    elif employee.pay_type == 'daily':
        monthly_equivalent = daily_rate * Decimal('22')
    else:
        monthly_equivalent = hourly_rate * Decimal('8') * Decimal('22')

    sss = calculate_sss(monthly_equivalent, adjusted_basic)
    tax = calculate_withholding_tax(monthly_equivalent)
    net_pay = adjusted_basic + overtime_pay + allowance + night_diff + holiday_pay - sss - philhealth - pagibig - tax

    return {
        'basic_pay': _round(adjusted_basic),
        'overtime_pay': _round(overtime_pay),
        'allowance': _round(allowance),
        'night_diff': _round(night_diff),
        'holiday_pay': _round(holiday_pay),
        'sss': _round(sss),
        'philhealth': _round(philhealth),
        'pagibig': _round(pagibig),
        'tax': _round(tax),
        'net_pay': _round(net_pay),
        'absent_count': absent_count,
        'late_count': late_count,
        'overtime_hours': _round(overtime_hours),
        'gross_pay': _round(adjusted_basic + overtime_pay + allowance + night_diff + holiday_pay),
    }
