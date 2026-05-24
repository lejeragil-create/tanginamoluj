from django.contrib.auth.hashers import make_password
from django.db import migrations


def create_role_accounts(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Department = apps.get_model('employees', 'Department')
    Employee = apps.get_model('employees', 'Employee')

    department, _ = Department.objects.get_or_create(name='General')

    role_accounts = [
        {
            'username': 'super_manager',
            'email': 'super_manager@example.com',
            'password': 'supermanager',
            'employee_defaults': {
                'name': 'Superior Manager',
                'position': 'Superior Manager',
                'role': 'super_manager',
                'department': department,
                'pay_type': 'monthly',
                'rate': '80000.00',
                'date_hired': '2024-01-01',
                'is_active': True,
            },
        },
        {
            'username': 'operational_manager',
            'email': 'operational_manager@example.com',
            'password': 'operationalmanager',
            'employee_defaults': {
                'name': 'Operational Manager',
                'position': 'Operational Manager',
                'role': 'senior_manager',
                'department': department,
                'pay_type': 'monthly',
                'rate': '60000.00',
                'date_hired': '2024-01-01',
                'is_active': True,
            },
        },
        {
            'username': 'manager',
            'email': 'manager@example.com',
            'password': 'manager123',
            'employee_defaults': {
                'name': 'Manager',
                'position': 'Manager',
                'role': 'manager',
                'department': department,
                'pay_type': 'monthly',
                'rate': '40000.00',
                'date_hired': '2024-01-01',
                'is_active': True,
            },
        },
        {
            'username': 'worker',
            'email': 'worker@example.com',
            'password': 'worker123',
            'employee_defaults': {
                'name': 'Worker',
                'position': 'Employee',
                'role': 'employee',
                'department': department,
                'pay_type': 'daily',
                'rate': '1200.00',
                'date_hired': '2024-01-01',
                'is_active': True,
            },
        },
    ]

    users = {}
    employees = {}

    for item in role_accounts:
        user, created = User.objects.get_or_create(
            username=item['username'],
            defaults={
                'email': item['email'],
                'is_staff': True,
            }
        )
        if not user.pk:
            continue
        user.email = item['email']
        user.password = make_password(item['password'])
        user.is_staff = True
        user.save()
        users[item['username']] = user

        employee, _ = Employee.objects.update_or_create(
            email=item['email'],
            defaults={
                **item['employee_defaults'],
                'phone': '09171234567',
                'user': user,
            }
        )
        employee.user = user
        employee.save()
        employees[item['username']] = employee

    # Link managers
    if 'manager' in employees and 'operational_manager' in employees:
        manager = employees['manager']
        manager.manager = employees['operational_manager']
        manager.save()

    if 'operational_manager' in employees and 'super_manager' in employees:
        om = employees['operational_manager']
        om.manager = employees['super_manager']
        om.save()

    if 'worker' in employees and 'manager' in employees:
        worker = employees['worker']
        worker.manager = employees['manager']
        worker.save()


def delete_role_accounts(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Employee = apps.get_model('employees', 'Employee')

    for username in ['super_manager', 'operational_manager', 'manager', 'worker']:
        try:
            user = User.objects.get(username=username)
            user.delete()
        except User.DoesNotExist:
            pass

    for email in [
        'super_manager@example.com',
        'operational_manager@example.com',
        'manager@example.com',
        'worker@example.com',
    ]:
        Employee.objects.filter(email=email).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('employees', '0004_employee_user_alter_employee_role'),
    ]

    operations = [
        migrations.RunPython(create_role_accounts, delete_role_accounts),
    ]
