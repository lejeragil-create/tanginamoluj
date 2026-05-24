from datetime import date

from django import forms

from .models import Attendance, LeaveRequest


class AttendanceForm(forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ['time_in', 'time_out', 'is_absent', 'is_late', 'overtime_hours']
        widgets = {
            'time_in': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'time_out': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'is_absent': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_late': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'overtime_hours': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.25', 'min': '0'}),
        }
        labels = {
            'is_absent': 'Absent',
            'is_late': 'Late',
            'overtime_hours': 'Overtime Hours',
        }


class LeaveRequestForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ['start_date', 'end_date', 'reason']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'reason': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
        }
        labels = {
            'start_date': 'Leave Start Date',
            'end_date': 'Leave End Date',
            'reason': 'Reason for Leave',
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if start_date and end_date and end_date < start_date:
            raise forms.ValidationError('End date cannot be before start date.')
        if start_date and start_date < date.today():
            self.add_error('start_date', 'Leave requests must begin today or later.')

        return cleaned_data
