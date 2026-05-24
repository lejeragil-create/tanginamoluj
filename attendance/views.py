from calendar import monthrange, Calendar
from datetime import date as datetime_date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from employees.models import Employee
from employees.utils import (
    get_accessible_employees,
    get_employee_profile,
    is_manager,
    is_operational_manager,
    is_super_manager,
)
from .forms import AttendanceForm, LeaveRequestForm
from .models import Attendance, Holiday, LeaveRequest


@login_required
def attendance_list(request):
    employee_query = request.GET.get('employee', '').strip()
    selected_date = request.GET.get('date', '').strip()

    accessible_employees = get_accessible_employees(request.user)
    records = Attendance.objects.select_related('employee').filter(employee__in=accessible_employees).order_by('-date', 'employee__name')
    if selected_date:
        records = records.filter(date=selected_date)
    if employee_query:
        records = records.filter(employee__name__icontains=employee_query)

    paginator = Paginator(records, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    can_manage_attendance = is_manager(request.user) or is_operational_manager(request.user) or is_super_manager(request.user)

    return render(request, 'attendance/attendance_list.html', {
        'records': page_obj,
        'page_obj': page_obj,
        'employee_query': employee_query,
        'selected_date': selected_date,
        'can_manage_attendance': can_manage_attendance,
    })


def _build_leave_calendar(year, month, leave_requests, holidays):
    first_day = datetime_date(year, month, 1)
    last_day = datetime_date(year, month, monthrange(year, month)[1])
    day_map = {}
    holiday_map = {holiday.date: holiday for holiday in holidays}

    for leave in leave_requests:
        current = max(leave.start_date, first_day)
        final = min(leave.end_date, last_day)
        while current <= final:
            day_map.setdefault(current, []).append(leave)
            current += timedelta(days=1)

    calendar_rows = []
    for week in Calendar().monthdatescalendar(year, month):
        week_row = []
        for day in week:
            leaves = day_map.get(day, [])
            holiday = holiday_map.get(day)
            badge_label = None
            badge_class = 'secondary'
            if holiday:
                badge_label = f"Holiday: {holiday.name}"
                badge_class = 'info'
            elif leaves:
                statuses = [leave.status for leave in leaves]
                if 'pending' in statuses:
                    badge_label = 'Pending'
                    badge_class = 'warning'
                elif 'approved' in statuses:
                    badge_label = 'Approved'
                    badge_class = 'success'
                elif 'rejected' in statuses:
                    badge_label = 'Rejected'
                    badge_class = 'danger'
                elif 'cancelled' in statuses:
                    badge_label = 'Cancelled'
                    badge_class = 'secondary'
            week_row.append({
                'date': day,
                'is_current_month': day.month == month,
                'leaves': leaves,
                'holiday': holiday,
                'badge_label': badge_label,
                'badge_class': badge_class,
            })
        calendar_rows.append(week_row)
    return calendar_rows


@login_required
def leave_requests(request):
    profile = get_employee_profile(request.user)
    if not profile and not request.user.is_superuser:
        return redirect('attendance:attendance_list')

    accessible_employees = get_accessible_employees(request.user)
    start_month = request.GET.get('month')
    today = datetime_date.today()
    try:
        year, month = map(int, start_month.split('-')) if start_month else (today.year, today.month)
    except (TypeError, ValueError):
        year, month = today.year, today.month

    can_submit = profile is not None
    leave_filter = {} if request.user.is_superuser else {'employee': profile}

    calendar_start = datetime_date(year, month, 1)
    calendar_end = datetime_date(year, month, monthrange(year, month)[1])

    calendar_leaves = LeaveRequest.objects.filter(
        **leave_filter,
        start_date__lte=calendar_end,
        end_date__gte=calendar_start,
    )
    holidays = Holiday.objects.filter(date__range=(calendar_start, calendar_end))
    calendar_rows = _build_leave_calendar(year, month, calendar_leaves, holidays)
    month_label = calendar_start.strftime('%B %Y')

    current_month_start = datetime_date(year, month, 1)
    previous_month = (current_month_start.replace(day=1) - timedelta(days=1)).replace(day=1)
    next_month = (current_month_start.replace(day=28) + timedelta(days=4)).replace(day=1)

    if request.user.is_superuser:
        pending_count = LeaveRequest.objects.filter(status=LeaveRequest.STATUS_PENDING).count()
        approved_count = LeaveRequest.objects.filter(status=LeaveRequest.STATUS_APPROVED).count()
        rejected_count = LeaveRequest.objects.filter(status=LeaveRequest.STATUS_REJECTED).count()
        cancelled_count = LeaveRequest.objects.filter(status=LeaveRequest.STATUS_CANCELLED).count()
    else:
        pending_count = LeaveRequest.objects.filter(employee=profile, status=LeaveRequest.STATUS_PENDING).count()
        approved_count = LeaveRequest.objects.filter(employee=profile, status=LeaveRequest.STATUS_APPROVED).count()
        rejected_count = LeaveRequest.objects.filter(employee=profile, status=LeaveRequest.STATUS_REJECTED).count()
        cancelled_count = LeaveRequest.objects.filter(employee=profile, status=LeaveRequest.STATUS_CANCELLED).count()

    review_requests = LeaveRequest.objects.none()
    can_review = is_manager(request.user) or is_operational_manager(request.user) or is_super_manager(request.user)
    if can_review:
        review_requests = LeaveRequest.objects.filter(
            employee__in=accessible_employees,
            status=LeaveRequest.STATUS_PENDING,
        )
        if profile is not None:
            review_requests = review_requests.exclude(employee=profile)
        review_requests = review_requests.select_related('employee').order_by('-submitted_at')

    if request.method == 'POST' and can_submit:
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.employee = profile
            leave.status = LeaveRequest.STATUS_PENDING
            leave.save()
            messages.success(request, 'Your leave request has been submitted.')
            return redirect('attendance:leave_requests')
    else:
        form = LeaveRequestForm(initial={'start_date': today, 'end_date': today}) if can_submit else None

    own_requests = LeaveRequest.objects.filter(employee=profile).order_by('-submitted_at') if profile else LeaveRequest.objects.none()

    return render(request, 'attendance/leave_requests.html', {
        'form': form,
        'own_requests': own_requests,
        'review_requests': review_requests,
        'can_review': can_review,
        'calendar_rows': calendar_rows,
        'month_label': month_label,
        'selected_month': f'{year:04d}-{month:02d}',
        'previous_month': previous_month.strftime('%Y-%m'),
        'next_month': next_month.strftime('%Y-%m'),
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'cancelled_count': cancelled_count,
    })


@login_required
def approve_leave(request, pk):
    profile = get_employee_profile(request.user)
    if not (profile or request.user.is_superuser):
        return redirect('attendance:attendance_list')

    leave = get_object_or_404(LeaveRequest, pk=pk)
    accessible_employees = get_accessible_employees(request.user)
    if not accessible_employees.filter(pk=leave.employee_id).exists() or (profile is not None and leave.employee == profile):
        return redirect('attendance:leave_requests')

    if request.method == 'POST' and leave.status == LeaveRequest.STATUS_PENDING:
        leave.status = LeaveRequest.STATUS_APPROVED
        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        leave.review_comments = request.POST.get('review_comments', '')
        leave.save()
        messages.success(request, 'Leave request approved successfully.')

    return redirect('attendance:leave_requests')


@login_required
def reject_leave(request, pk):
    profile = get_employee_profile(request.user)
    if not (profile or request.user.is_superuser):
        return redirect('attendance:attendance_list')

    leave = get_object_or_404(LeaveRequest, pk=pk)
    accessible_employees = get_accessible_employees(request.user)
    if not accessible_employees.filter(pk=leave.employee_id).exists() or (profile is not None and leave.employee == profile):
        return redirect('attendance:leave_requests')

    if request.method == 'POST' and leave.status == LeaveRequest.STATUS_PENDING:
        leave.status = LeaveRequest.STATUS_REJECTED
        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        leave.review_comments = request.POST.get('review_comments', 'Rejected by reviewer.')
        leave.save()
        messages.success(request, 'Leave request rejected.')

    return redirect('attendance:leave_requests')


@login_required
def cancel_leave(request, pk):
    profile = get_employee_profile(request.user)
    if not profile:
        return redirect('attendance:attendance_list')

    leave = get_object_or_404(LeaveRequest, pk=pk, employee=profile)
    if request.method == 'POST' and leave.status == LeaveRequest.STATUS_PENDING:
        leave.status = LeaveRequest.STATUS_CANCELLED
        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        leave.review_comments = 'Cancelled by requester.'
        leave.save()
        messages.success(request, 'Leave request cancelled.')

    return redirect('attendance:leave_requests')


@login_required
def mark_attendance(request):
    if not (is_manager(request.user) or is_operational_manager(request.user) or is_super_manager(request.user)):
        return redirect('attendance:attendance_list')

    selected_date = request.GET.get('date', datetime_date.today().isoformat())
    active_employees = get_accessible_employees(request.user).order_by('name')
    attendance_rows = []

    existing = Attendance.objects.filter(date=selected_date, employee__in=active_employees)
    attendance_map = {attendance.employee_id: attendance for attendance in existing}

    for employee in active_employees:
        attendance_rows.append({
            'employee': employee,
            'attendance': attendance_map.get(employee.id),
        })

    if request.method == 'POST':
        selected_date = request.POST.get('attendance_date', selected_date)
        employee_ids = request.POST.getlist('employee_id')

        accessible_employees = get_accessible_employees(request.user)
        for employee_id in employee_ids:
            try:
                employee = accessible_employees.get(pk=employee_id)
            except Employee.DoesNotExist:
                continue

            is_absent = request.POST.get(f'is_absent_{employee_id}') == 'on'
            is_late = request.POST.get(f'is_late_{employee_id}') == 'on'
            time_in = request.POST.get(f'time_in_{employee_id}') or None
            time_out = request.POST.get(f'time_out_{employee_id}') or None
            overtime_hours = request.POST.get(f'overtime_hours_{employee_id}') or '0'

            if is_absent:
                time_in = None
                time_out = None
                overtime_hours = 0

            attendance, created = Attendance.objects.get_or_create(
                employee=employee,
                date=selected_date,
                defaults={
                    'is_absent': is_absent,
                    'is_late': is_late,
                    'time_in': time_in,
                    'time_out': time_out,
                    'overtime_hours': overtime_hours,
                }
            )
            if not created:
                attendance.is_absent = is_absent
                attendance.is_late = is_late
                attendance.time_in = time_in
                attendance.time_out = time_out
                attendance.overtime_hours = overtime_hours
                attendance.save()

        messages.success(request, 'Attendance records were saved successfully.')
        return redirect('attendance:attendance_list')

    return render(request, 'attendance/mark_attendance.html', {
        'attendance_rows': attendance_rows,
        'selected_date': selected_date,
    })


@login_required
def edit_attendance(request, pk):
    if not (is_manager(request.user) or is_operational_manager(request.user) or is_super_manager(request.user)):
        return redirect('attendance:attendance_list')

    accessible_employees = get_accessible_employees(request.user)
    attendance = get_object_or_404(Attendance, pk=pk, employee__in=accessible_employees)
    if request.method == 'POST':
        form = AttendanceForm(request.POST, instance=attendance)
        if form.is_valid():
            form.save()
            messages.success(request, 'Attendance record updated successfully.')
            return redirect('attendance:attendance_list')
    else:
        form = AttendanceForm(instance=attendance)

    return render(request, 'attendance/edit_attendance.html', {
        'form': form,
        'attendance': attendance,
    })


@login_required
def delete_attendance(request, pk):
    if not (is_manager(request.user) or is_operational_manager(request.user) or is_super_manager(request.user)):
        return redirect('attendance:attendance_list')

    accessible_employees = get_accessible_employees(request.user)
    attendance = get_object_or_404(Attendance, pk=pk, employee__in=accessible_employees)
    if request.method == 'POST':
        attendance.delete()
        messages.success(request, 'Attendance record deleted successfully.')
        return redirect('attendance:attendance_list')

    return render(request, 'attendance/attendance_confirm_delete.html', {
        'attendance': attendance,
    })
