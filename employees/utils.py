from .models import Employee


def get_employee_profile(user):
    if user.is_superuser:
        return None
    try:
        return user.employee_profile
    except Employee.DoesNotExist:
        return None


def is_super_manager(user):
    profile = get_employee_profile(user)
    return user.is_superuser or (profile and profile.role == 'super_manager')


def is_operational_manager(user):
    profile = get_employee_profile(user)
    return profile and profile.role == 'senior_manager'


def is_manager(user):
    profile = get_employee_profile(user)
    return profile and profile.role == 'manager'


def get_accessible_employees(user):
    profile = get_employee_profile(user)
    if user.is_superuser or (profile and profile.role == 'super_manager'):
        return Employee.objects.filter(is_active=True)
    if not profile:
        return Employee.objects.none()

    if profile.role == 'senior_manager':
        return Employee.objects.filter(role='manager', manager=profile, is_active=True)
    if profile.role == 'manager':
        return Employee.objects.filter(role='employee', manager=profile, is_active=True)

    return Employee.objects.filter(pk=profile.pk, is_active=True)
