from django import forms
from employees.models import Employee


class GeneratePayrollForm(forms.Form):
    employee = forms.ModelChoiceField(
        queryset=Employee.objects.filter(is_active=True).order_by('name'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    period_start = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    period_end = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            from employees.utils import get_accessible_employees
            self.fields['employee'].queryset = get_accessible_employees(user).order_by('name')


class RejectPayrollForm(forms.Form):
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Enter rejection remarks'}),
        required=True,
        label='Rejection remarks',
    )
