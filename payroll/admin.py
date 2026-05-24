from django.contrib import admin
from .models import DeductionRule, Payroll, SSSBracket, TaxBracket


@admin.register(Payroll)
class PayrollAdmin(admin.ModelAdmin):
    list_display = ('employee', 'period_start', 'period_end', 'basic_pay', 'overtime_pay', 'holiday_pay', 'allowance', 'net_pay', 'created_at')
    list_filter = ('period_start', 'period_end')
    search_fields = ('employee__name',)


@admin.register(DeductionRule)
class DeductionRuleAdmin(admin.ModelAdmin):
    list_display = ('code', 'label', 'value', 'updated_at')
    search_fields = ('code', 'label')
    ordering = ('code',)


@admin.register(SSSBracket)
class SSSBracketAdmin(admin.ModelAdmin):
    list_display = ('min_salary', 'max_salary', 'employee_share', 'sort_order')
    ordering = ('sort_order', 'min_salary')


@admin.register(TaxBracket)
class TaxBracketAdmin(admin.ModelAdmin):
    list_display = ('range_label', 'min_income', 'max_income', 'base_tax', 'percent_over', 'sort_order')
    ordering = ('sort_order', 'min_income')
