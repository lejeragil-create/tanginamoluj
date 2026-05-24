from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.forms import modelformset_factory
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Sum

from employees.utils import get_accessible_employees, is_operational_manager, is_super_manager
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from .forms import GeneratePayrollForm, RejectPayrollForm
from .models import DeductionRule, Payroll, SSSBracket, TaxBracket
from .utils import compute_payroll


def _authorize_ops_manager(request):
    if not is_operational_manager(request.user) and not is_super_manager(request.user):
        messages.error(request, 'You are not authorized to perform that payroll action.')
        return redirect('dashboard')
    return None


def _authorize_super_manager(request):
    if not is_super_manager(request.user):
        messages.error(request, 'You are not authorized to perform that payroll action.')
        return redirect('dashboard')
    return None


def _payroll_for_user(request, pk):
    return get_object_or_404(
        Payroll.objects.select_related('employee').filter(employee__in=get_accessible_employees(request.user)),
        pk=pk,
    )


@login_required
def payroll_list(request):
    employee_name = request.GET.get('employee', '').strip()
    selected_date = request.GET.get('date', '').strip()
    status_filter = request.GET.get('status', '').strip()
    payrolls = Payroll.objects.select_related('employee').filter(employee__in=get_accessible_employees(request.user)).order_by('-period_start')
    if employee_name:
        payrolls = payrolls.filter(employee__name__icontains=employee_name)
    if selected_date:
        payrolls = payrolls.filter(period_start__lte=selected_date, period_end__gte=selected_date)
    if status_filter:
        payrolls = payrolls.filter(status=status_filter)

    can_manage_payroll = is_operational_manager(request.user) or is_super_manager(request.user)
    can_edit_deductions = is_super_manager(request.user)

    return render(request, 'payroll/payroll_list.html', {
        'payrolls': payrolls,
        'employee_name': employee_name,
        'selected_date': selected_date,
        'status_filter': status_filter,
        'can_manage_payroll': can_manage_payroll,
        'can_edit_deductions': can_edit_deductions,
    })


@login_required
def generate_payroll(request):
    if not (is_operational_manager(request.user) or is_super_manager(request.user)):
        messages.error(request, 'You are not authorized to generate payroll.')
        return redirect('dashboard')

    if request.method == 'POST':
        form = GeneratePayrollForm(request.POST, user=request.user)
        if form.is_valid():
            employee = form.cleaned_data['employee']
            period_start = form.cleaned_data['period_start']
            period_end = form.cleaned_data['period_end']
            if period_start > period_end:
                form.add_error('period_end', 'End date must be the same or later than start date.')
            elif Payroll.objects.filter(employee=employee, period_start=period_start, period_end=period_end).exists():
                form.add_error(None, 'Payroll for this employee and period already exists.')
            else:
                payroll_data = compute_payroll(employee, period_start, period_end)
                payroll = Payroll.objects.create(
                    employee=employee,
                    period_start=period_start,
                    period_end=period_end,
                    basic_pay=payroll_data['basic_pay'],
                    overtime_pay=payroll_data['overtime_pay'],
                    allowance=payroll_data['allowance'],
                    night_diff=payroll_data['night_diff'],
                    holiday_pay=payroll_data['holiday_pay'],
                    sss=payroll_data['sss'],
                    philhealth=payroll_data['philhealth'],
                    pagibig=payroll_data['pagibig'],
                    tax=payroll_data['tax'],
                    net_pay=payroll_data['net_pay'],
                    status='draft',
                    generated_by=request.user,
                )
                messages.success(request, 'Payroll generated successfully.')
                return redirect('payroll:payroll_detail', payroll.pk)
    else:
        form = GeneratePayrollForm(user=request.user)
    return render(request, 'payroll/generate_payroll.html', {'form': form})


@login_required
def deduction_settings(request):
    redirect_response = _authorize_super_manager(request)
    if redirect_response:
        return redirect_response

    DeductionRuleFormSet = modelformset_factory(DeductionRule, fields=('code', 'label', 'value', 'description'), extra=1, can_delete=True)
    SSSBracketFormSet = modelformset_factory(SSSBracket, fields=('min_salary', 'max_salary', 'employee_share', 'sort_order'), extra=1, can_delete=True)
    TaxBracketFormSet = modelformset_factory(TaxBracket, fields=('range_label', 'min_income', 'max_income', 'base_tax', 'percent_over', 'sort_order'), extra=1, can_delete=True)

    if request.method == 'POST':
        deduction_formset = DeductionRuleFormSet(request.POST, queryset=DeductionRule.objects.order_by('code'))
        sss_formset = SSSBracketFormSet(request.POST, queryset=SSSBracket.objects.order_by('sort_order'))
        tax_formset = TaxBracketFormSet(request.POST, queryset=TaxBracket.objects.order_by('sort_order'))
        if deduction_formset.is_valid() and sss_formset.is_valid() and tax_formset.is_valid():
            deduction_formset.save()
            sss_formset.save()
            tax_formset.save()
            messages.success(request, 'Payroll deduction settings have been updated.')
            return redirect('payroll:deduction_settings')
    else:
        deduction_formset = DeductionRuleFormSet(queryset=DeductionRule.objects.order_by('code'))
        sss_formset = SSSBracketFormSet(queryset=SSSBracket.objects.order_by('sort_order'))
        tax_formset = TaxBracketFormSet(queryset=TaxBracket.objects.order_by('sort_order'))

    return render(request, 'payroll/deduction_settings.html', {
        'deduction_formset': deduction_formset,
        'sss_formset': sss_formset,
        'tax_formset': tax_formset,
    })


@login_required
def submit_payroll(request, pk):
    redirect_response = _authorize_ops_manager(request)
    if redirect_response:
        return redirect_response

    payroll = _payroll_for_user(request, pk)
    if payroll.status != 'draft':
        messages.warning(request, 'Only draft payrolls can be submitted for review.')
        return redirect('payroll:payroll_detail', payroll.pk)

    payroll.status = 'for_review'
    payroll.save()
    messages.success(request, 'Payroll submitted for review.')
    return redirect('payroll:payroll_detail', payroll.pk)


@login_required
def approve_payroll(request, pk):
    redirect_response = _authorize_super_manager(request)
    if redirect_response:
        return redirect_response

    payroll = _payroll_for_user(request, pk)
    if payroll.status != 'for_review':
        messages.warning(request, 'Only payrolls that are for review can be approved.')
        return redirect('payroll:payroll_detail', payroll.pk)

    payroll.status = 'approved'
    payroll.approved_by = request.user
    payroll.approved_at = timezone.now()
    payroll.save()
    messages.success(request, 'Payroll approved successfully.')
    return redirect('payroll:payroll_detail', payroll.pk)


@login_required
def reject_payroll(request, pk):
    redirect_response = _authorize_super_manager(request)
    if redirect_response:
        return redirect_response

    payroll = _payroll_for_user(request, pk)
    if payroll.status != 'for_review':
        messages.warning(request, 'Only payrolls that are for review can be rejected.')
        return redirect('payroll:payroll_detail', payroll.pk)

    if request.method == 'POST':
        form = RejectPayrollForm(request.POST)
        if form.is_valid():
            payroll.status = 'rejected'
            payroll.remarks = form.cleaned_data['remarks']
            payroll.save()
            messages.success(request, 'Payroll rejected with remarks.')
            return redirect('payroll:payroll_detail', payroll.pk)
    messages.warning(request, 'Please submit rejection remarks to reject the payroll.')
    return redirect('payroll:payroll_detail', payroll.pk)


@login_required
def release_payroll(request, pk):
    redirect_response = _authorize_super_manager(request)
    if redirect_response:
        return redirect_response

    payroll = _payroll_for_user(request, pk)
    if payroll.status != 'approved':
        messages.warning(request, 'Only approved payrolls can be released.')
        return redirect('payroll:payroll_detail', payroll.pk)

    payroll.status = 'released'
    payroll.released_by = request.user
    payroll.released_at = timezone.now()
    payroll.save()
    messages.success(request, 'Payroll released successfully.')
    return redirect('payroll:payroll_detail', payroll.pk)


@login_required
def payroll_detail(request, pk):
    payroll = _payroll_for_user(request, pk)
    gross_pay = payroll.basic_pay + payroll.overtime_pay + payroll.allowance + payroll.night_diff
    total_deductions = payroll.sss + payroll.philhealth + payroll.pagibig + payroll.tax
    reject_form = RejectPayrollForm()
    return render(request, 'payroll/payroll_detail.html', {
        'payroll': payroll,
        'gross_pay': gross_pay,
        'total_deductions': total_deductions,
        'reject_form': reject_form,
    })


@login_required
def payslip_pdf(request, pk):
    payroll = _payroll_for_user(request, pk)

    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=letter)
    page.setTitle(f"Payslip - {payroll.employee.name}")
    width, height = letter
    margin = inch
    line_height = 18
    y = height - margin

    page.setFont('Helvetica-Bold', 16)
    page.drawString(margin, y, 'Payslip')
    y -= line_height * 2

    page.setFont('Helvetica', 11)
    page.drawString(margin, y, f'Employee: {payroll.employee.name}')
    y -= line_height
    page.drawString(margin, y, f'Email: {payroll.employee.email}')
    y -= line_height
    page.drawString(margin, y, f'Position: {payroll.employee.position}')
    y -= line_height
    page.drawString(margin, y, f'Period: {payroll.period_start} - {payroll.period_end}')
    y -= line_height * 2

    page.setFont('Helvetica-Bold', 12)
    page.drawString(margin, y, 'Earnings')
    y -= line_height
    page.setFont('Helvetica', 11)
    page.drawString(margin, y, f'Basic Pay: ₱{payroll.basic_pay}')
    y -= line_height
    page.drawString(margin, y, f'Overtime Pay: ₱{payroll.overtime_pay}')
    y -= line_height
    page.drawString(margin, y, f'Allowance: ₱{payroll.allowance}')
    y -= line_height
    page.drawString(margin, y, f'Night Differential: ₱{payroll.night_diff}')
    y -= line_height
    page.drawString(margin, y, f'Holiday Pay: ₱{payroll.holiday_pay}')
    y -= line_height * 2

    page.setFont('Helvetica-Bold', 12)
    page.drawString(margin, y, 'Deductions')
    y -= line_height
    page.setFont('Helvetica', 11)
    page.drawString(margin, y, f'SSS: ₱{payroll.sss}')
    y -= line_height
    page.drawString(margin, y, f'PhilHealth: ₱{payroll.philhealth}')
    y -= line_height
    page.drawString(margin, y, f'Pag-IBIG: ₱{payroll.pagibig}')
    y -= line_height
    page.drawString(margin, y, f'Tax: ₱{payroll.tax}')
    y -= line_height * 2

    gross_pay = payroll.basic_pay + payroll.overtime_pay + payroll.allowance + payroll.night_diff + payroll.holiday_pay
    total_deductions = payroll.sss + payroll.philhealth + payroll.pagibig + payroll.tax

    page.setFont('Helvetica-Bold', 12)
    page.drawString(margin, y, 'Summary')
    y -= line_height
    page.setFont('Helvetica', 11)
    page.drawString(margin, y, f'Gross Pay: ₱{gross_pay}')
    y -= line_height
    page.drawString(margin, y, f'Total Deductions: ₱{total_deductions}')
    y -= line_height
    page.setFont('Helvetica-Bold', 12)
    page.drawString(margin, y, f'Net Pay: ₱{payroll.net_pay}')

    page.showPage()
    page.save()

    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    filename = payroll.employee.user_name or payroll.employee.name.replace(' ', '_')
    response['Content-Disposition'] = f'attachment; filename="payslip_{filename}.pdf"'
    return response


@login_required
def delete_payroll(request, pk):
    if not (is_operational_manager(request.user) or is_super_manager(request.user)):
        messages.error(request, 'You are not authorized to delete payroll records.')
        return redirect('dashboard')

    payroll = _payroll_for_user(request, pk)
    if payroll.status not in ['draft', 'rejected']:
        messages.warning(request, 'Only draft or rejected payrolls can be deleted.')
        return redirect('payroll:payroll_detail', payroll.pk)

    if request.method == 'POST':
        payroll.delete()
        messages.success(request, 'Payroll record deleted successfully.')
        return redirect('payroll:payroll_list')
    return render(request, 'payroll/payroll_confirm_delete.html', {'payroll': payroll})
