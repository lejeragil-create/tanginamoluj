from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from employees.models import Employee


STATUS = [
    ('draft', 'Draft'),
    ('for_review', 'For Review'),
    ('approved', 'Approved'),
    ('released', 'Released'),
    ('rejected', 'Rejected'),
]


class Payroll(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='payrolls')
    period_start = models.DateField()
    period_end = models.DateField()
    basic_pay = models.DecimalField(max_digits=12, decimal_places=2)
    overtime_pay = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    night_diff = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sss = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    philhealth = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pagibig = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    holiday_pay = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_pay = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS, default='draft')
    generated_by = models.ForeignKey(User, related_name='generated_payrolls', on_delete=models.SET_NULL, null=True)
    approved_by = models.ForeignKey(User, related_name='approved_payrolls', on_delete=models.SET_NULL, null=True, blank=True)
    released_by = models.ForeignKey(User, related_name='released_payrolls', on_delete=models.SET_NULL, null=True, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payroll for {self.employee.name} ({self.period_start} - {self.period_end})"


class DeductionRule(models.Model):
    PHILHEALTH_RATE = 'philhealth_rate'
    PAGIBIG_RATE = 'pagibig_rate'

    CODE_CHOICES = [
        (PHILHEALTH_RATE, 'PhilHealth Rate'),
        (PAGIBIG_RATE, 'Pag-IBIG Rate'),
    ]

    code = models.CharField(max_length=50, choices=CODE_CHOICES, unique=True)
    label = models.CharField(max_length=100)
    value = models.DecimalField(max_digits=6, decimal_places=4)
    description = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_code_display()} ({self.value})"


class SSSBracket(models.Model):
    min_salary = models.DecimalField(max_digits=12, decimal_places=2)
    max_salary = models.DecimalField(max_digits=12, decimal_places=2)
    employee_share = models.DecimalField(max_digits=12, decimal_places=2)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'min_salary']
        verbose_name = 'SSS Bracket'
        verbose_name_plural = 'SSS Brackets'

    def __str__(self):
        return f"₱{self.min_salary} - ₱{self.max_salary}: ₱{self.employee_share}"


class TaxBracket(models.Model):
    min_income = models.DecimalField(max_digits=12, decimal_places=2)
    max_income = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    base_tax = models.DecimalField(max_digits=12, decimal_places=2)
    percent_over = models.DecimalField(max_digits=5, decimal_places=4)
    range_label = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'min_income']
        verbose_name = 'Tax Bracket'
        verbose_name_plural = 'Tax Brackets'

    def __str__(self):
        upper = f"₱{self.max_income}" if self.max_income is not None else 'and above'
        return f"₱{self.min_income} - {upper}: ₱{self.base_tax} + {self.percent_over * 100}% over"
