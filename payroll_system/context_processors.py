from employees.utils import get_employee_profile


def role_context(request):
    current_role = None
    profile = None
    if request.user.is_authenticated:
        profile = get_employee_profile(request.user)
        if request.user.is_superuser or (profile and profile.role == 'super_manager'):
            current_role = 'super_manager'
        elif profile and profile.role == 'senior_manager':
            current_role = 'ops_manager'
        elif profile and profile.role == 'manager':
            current_role = 'manager'
        elif profile:
            current_role = 'worker'
    return {
        'current_role': current_role,
        'employee_profile': profile,
    }
