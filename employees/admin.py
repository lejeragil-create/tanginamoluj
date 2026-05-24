from django.contrib import admin
from .models import Department, Employee


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'phone', 'position', 'role', 'manager_name', 'department', 'user_name', 'pay_type', 'rate', 'date_hired', 'is_active')
    list_filter = ('department', 'role', 'pay_type', 'is_active')
    search_fields = ('name', 'email', 'phone', 'position')
