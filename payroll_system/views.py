from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q, Sum
from django.shortcuts import redirect, render

from attendance.models import Attendance, LeaveRequest
from employees.models import Employee
from employees.utils import get_accessible_employees, get_employee_profile
from payroll.models import Payroll

ROLE_ROUTE = {
    'worker': '/dashboard/worker/',
    'manager': '/dashboard/manager/',
    'ops_manager': '/dashboard/ops-manager/',
    'super_manager': '/dashboard/super-manager/',
}


def resolve_user_role(user):
    profile = get_employee_profile(user)
    if user.is_superuser or (profile and profile.role == 'super_manager'):
        return 'super_manager'
    if profile and profile.role == 'senior_manager':
        return 'ops_manager'
    if profile and profile.role == 'manager':
        return 'manager'
    return 'worker'


def dashboard_url_for_user(user):
    return ROLE_ROUTE.get(resolve_user_role(user), ROLE_ROUTE['worker'])


class DashboardLoginView(LoginView):
    template_name = 'registration/login.html'

    def get_success_url(self):
        redirect_to = self.get_redirect_url()
        if redirect_to:
            return redirect_to
        return dashboard_url_for_user(self.request.user)


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard_redirect(request):
    return redirect(dashboard_url_for_user(request.user))


def _redirect_to_role_dashboard(request, expected_role):
    actual_role = resolve_user_role(request.user)
    if actual_role != expected_role:
        messages.warning(request, 'You are being redirected to your own dashboard.')
        return redirect(dashboard_url_for_user(request.user))
    return None


@login_required
def worker_dashboard(request):
    mismatch = _redirect_to_role_dashboard(request, 'worker')
    if mismatch:
        return mismatch

    profile = get_employee_profile(request.user)
    if not profile:
        return redirect(dashboard_url_for_user(request.user))

    today = date.today()
    month_start = today.replace(day=1)

    attendance_records = Attendance.objects.filter(employee=profile, date__range=(month_start, today))
    days_present = attendance_records.filter(is_absent=False).count()
    days_absent = attendance_records.filter(is_absent=True).count()
    days_late = attendance_records.filter(is_late=True, is_absent=False).count()

    latest_payroll = Payroll.objects.filter(employee=profile, status='released').order_by('-period_end').first()
    pending_leave_requests = LeaveRequest.objects.filter(employee=profile, status=LeaveRequest.STATUS_PENDING).count()

    return render(request, 'dashboard/worker_dashboard.html', {
        'employee_name': profile.name,
        'days_present': days_present,
        'days_absent': days_absent,
        'days_late': days_late,
        'latest_payroll': latest_payroll,
        'month_start': month_start,
        'today': today,
        'pending_leave_requests': pending_leave_requests,
    })


@login_required
def manager_dashboard(request):
    mismatch = _redirect_to_role_dashboard(request, 'manager')
    if mismatch:
        return mismatch

    accessible_employees = get_accessible_employees(request.user)
    today = date.today()

    todays_attendance = Attendance.objects.filter(employee__in=accessible_employees, date=today)
    present_count = todays_attendance.filter(is_absent=False).count()
    absent_count = todays_attendance.filter(is_absent=True).count()
    late_count = todays_attendance.filter(is_late=True, is_absent=False).count()

    missing_attendance = accessible_employees.exclude(
        id__in=todays_attendance.values_list('employee_id', flat=True)
    ).order_by('name')

    pending_leave_requests = LeaveRequest.objects.filter(employee__in=accessible_employees, status=LeaveRequest.STATUS_PENDING).count()

    return render(request, 'dashboard/manager_dashboard.html', {
        'total_workers': accessible_employees.count(),
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'missing_attendance': missing_attendance,
        'today': today,
        'pending_leave_requests': pending_leave_requests,
    })


@login_required
def ops_manager_dashboard(request):
    mismatch = _redirect_to_role_dashboard(request, 'ops_manager')
    if mismatch:
        return mismatch

    profile = get_employee_profile(request.user)
    accessible_employees = get_accessible_employees(request.user)
    today = date.today()
    month_start = today.replace(day=1)

    total_managers = Employee.objects.filter(role='manager', manager=profile, is_active=True).count()

    todays_attendance = Attendance.objects.filter(employee__in=accessible_employees, date=today)
    present_count = todays_attendance.filter(is_absent=False).count()
    absent_count = todays_attendance.filter(is_absent=True).count()
    late_count = todays_attendance.filter(is_late=True, is_absent=False).count()

    missing_attendance = accessible_employees.exclude(
        id__in=todays_attendance.values_list('employee_id', flat=True)
    ).order_by('name')

    payroll_period = Payroll.objects.filter(
        employee__in=accessible_employees,
        period_start__lte=today,
        period_end__gte=month_start,
    )
    total_generated = payroll_period.count()
    draft_count = payroll_period.filter(status='draft').count()
    review_count = payroll_period.filter(status='for_review').count()
    rejected_count = payroll_period.filter(status='rejected').count()
    employees_with_payroll = payroll_period.values_list('employee_id', flat=True).distinct()
    no_payroll_employees = accessible_employees.exclude(id__in=employees_with_payroll).order_by('name')
    total_pending = no_payroll_employees.count()
    total_released = payroll_period.filter(status='released').count()

    pending_leave_requests = LeaveRequest.objects.filter(employee__in=accessible_employees, status=LeaveRequest.STATUS_PENDING).count()

    return render(request, 'dashboard/ops_manager_dashboard.html', {
        'total_workers': accessible_employees.count(),
        'total_managers': total_managers,
        'present_count': present_count,
        'absent_count': absent_count,
        'late_count': late_count,
        'missing_attendance': missing_attendance,
        'total_generated': total_generated,
        'draft_count': draft_count,
        'review_count': review_count,
        'rejected_count': rejected_count,
        'total_pending': total_pending,
        'total_released': total_released,
        'no_payroll_employees': no_payroll_employees,
        'month_start': month_start,
        'today': today,
        'pending_leave_requests': pending_leave_requests,
    })


@login_required
def super_manager_dashboard(request):
    mismatch = _redirect_to_role_dashboard(request, 'super_manager')
    if mismatch:
        return mismatch

    accessible_employees = get_accessible_employees(request.user)
    today = date.today()
    month_start = today.replace(day=1)

    payroll_period = Payroll.objects.filter(
        employee__in=accessible_employees,
        period_start__lte=today,
        period_end__gte=month_start,
    )
    total_payroll_cost = payroll_period.aggregate(total=Sum('net_pay'))['total'] or Decimal('0')
    total_generated = payroll_period.count()
    review_count = payroll_period.filter(status='for_review').count()
    employees_with_payroll = payroll_period.values_list('employee_id', flat=True).distinct()
    no_payroll_employees = accessible_employees.exclude(id__in=employees_with_payroll).order_by('name')
    total_pending = no_payroll_employees.count()
    total_released = payroll_period.filter(status='released').count()

    total_absences = Attendance.objects.filter(
        employee__in=accessible_employees,
        date__range=(month_start, today),
        is_absent=True,
    ).count()

    recent_payrolls = Payroll.objects.select_related('employee').filter(
        employee__in=accessible_employees
    ).order_by('-created_at')[:10]

    return render(request, 'dashboard/super_manager_dashboard.html', {
        'total_active_employees': accessible_employees.count(),
        'total_payroll_cost': total_payroll_cost,
        'total_absences': total_absences,
        'total_generated': total_generated,
        'review_count': review_count,
        'total_pending': total_pending,
        'total_released': total_released,
        'no_payroll_employees': no_payroll_employees,
        'recent_payrolls': recent_payrolls,
        'month_start': month_start,
        'today': today,
    })
