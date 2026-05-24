from django.contrib import admin
from .models import Attendance, Holiday


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('employee', 'date', 'time_in', 'time_out', 'is_absent', 'is_late', 'overtime_hours')
    list_filter = ('date', 'is_absent', 'is_late')
    search_fields = ('employee__name',)


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'is_double_pay')
    list_filter = ('is_double_pay',)
    search_fields = ('name',)
