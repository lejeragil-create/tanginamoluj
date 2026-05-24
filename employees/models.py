from django.contrib.auth import get_user_model
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=128)

    def __str__(self):
        return self.name


class Employee(models.Model):
    PAY_TYPE_CHOICES = [
        ('daily', 'Daily'),
        ('monthly', 'Monthly'),
        ('hourly', 'Hourly'),
    ]

    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30)
    position = models.CharField(max_length=120)
    user = models.OneToOneField(
        get_user_model(),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='employee_profile',
    )
    role = models.CharField(
        max_length=24,
        choices=[
            ('employee', 'Employee'),
            ('manager', 'Manager'),
            ('senior_manager', 'Operational Manager'),
            ('super_manager', 'Superior Manager'),
        ],
        default='employee',
    )
    manager = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='subordinates',
    )
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='employees')
    pay_type = models.CharField(max_length=10, choices=PAY_TYPE_CHOICES)
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    date_hired = models.DateField()
    is_active = models.BooleanField(default=True)

    ROLE_LABELS = {
        'employee': 'Employee',
        'manager': 'Manager',
        'senior_manager': 'Operational Manager',
        'super_manager': 'Superior Manager',
    }

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.role == 'super_manager':
            if self.manager is not None:
                raise ValidationError({'manager': 'A Superior Manager cannot report to another manager.'})
        else:
            if self.manager is None:
                raise ValidationError({'manager': 'This role requires a manager assignment.'})
            if self.manager_id == self.pk:
                raise ValidationError({'manager': 'An employee cannot be their own manager.'})

            if self.role == 'employee' and self.manager.role != 'manager':
                raise ValidationError({'manager': 'An employee must report to a Manager.'})
            if self.role == 'manager' and self.manager.role != 'senior_manager':
                raise ValidationError({'manager': 'A Manager must report to an Operational Manager.'})
            if self.role == 'senior_manager' and self.manager.role != 'super_manager':
                raise ValidationError({'manager': 'An Operational Manager must report to a Superior Manager.'})

    @property
    def manager_name(self):
        return self.manager.name if self.manager else '—'

    @property
    def role_label(self):
        return self.ROLE_LABELS.get(self.role, self.role)

    @property
    def is_employee(self):
        return self.role == 'employee'

    @property
    def is_manager(self):
        return self.role == 'manager'

    @property
    def is_operational_manager(self):
        return self.role == 'senior_manager'

    @property
    def is_superior_manager(self):
        return self.role == 'super_manager'

    @property
    def user_name(self):
        return self.user.username if self.user else None

    def __str__(self):
        return self.name
