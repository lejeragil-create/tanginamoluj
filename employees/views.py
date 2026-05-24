from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from .forms import EmployeeForm, EmployeeUserForm
from .models import Employee
from .utils import get_accessible_employees, get_employee_profile, is_super_manager


@login_required
def employee_list(request):
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'all')
    employees = get_accessible_employees(request.user).select_related('department', 'manager').order_by('name')

    if query:
        employees = employees.filter(name__icontains=query)

    if status == 'active':
        employees = employees.filter(is_active=True)
    elif status == 'inactive':
        employees = employees.filter(is_active=False)

    paginator = Paginator(employees, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    profile = get_employee_profile(request.user)
    can_create_account = request.user.is_superuser or (profile and profile.role == 'super_manager')
    can_add_employee = is_super_manager(request.user)
    can_manage_employees = is_super_manager(request.user)

    return render(request, 'employees/employee_list.html', {
        'employees': page_obj,
        'page_obj': page_obj,
        'query': query,
        'status': status,
        'can_create_account': can_create_account,
        'can_add_employee': can_add_employee,
        'can_manage_employees': can_manage_employees,
    })


@login_required
def add_employee(request):
    if not is_super_manager(request.user):
        return redirect('employees:employee_list')

    if request.method == 'POST':
        form = EmployeeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('employees:employee_list')
    else:
        form = EmployeeForm()
    return render(request, 'employees/employee_form.html', {
        'form': form,
        'title': 'Add Employee',
        'submit_text': 'Create Employee',
    })


@login_required
def edit_employee(request, pk):
    if not is_super_manager(request.user):
        return redirect('employees:employee_list')

    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        form = EmployeeForm(request.POST, instance=employee)
        if form.is_valid():
            form.save()
            return redirect('employees:employee_list')
    else:
        form = EmployeeForm(instance=employee)
    return render(request, 'employees/employee_form.html', {
        'form': form,
        'title': 'Edit Employee',
        'submit_text': 'Update Employee',
        'employee': employee,
    })


@login_required
def delete_employee(request, pk):
    if not is_super_manager(request.user):
        return redirect('employees:employee_list')

    employee = get_object_or_404(Employee, pk=pk)
    if request.method == 'POST':
        employee.delete()
        return redirect('employees:employee_list')
    return render(request, 'employees/employee_confirm_delete.html', {
        'employee': employee,
    })


@login_required
def create_employee_user(request):
    profile = get_employee_profile(request.user)
    if not (request.user.is_superuser or (profile and profile.role == 'super_manager')):
        return redirect('employees:employee_list')

    if request.method == 'POST':
        form = EmployeeUserForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('employees:employee_list')
    else:
        form = EmployeeUserForm()

    return render(request, 'employees/employee_create_account.html', {
        'form': form,
        'title': 'Create Employee Login Account',
    })
