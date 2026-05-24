from django.urls import path
from . import views

app_name = 'payroll'

urlpatterns = [
    path('', views.payroll_list, name='payroll_list'),
    path('generate/', views.generate_payroll, name='generate_payroll'),
    path('submit/<int:pk>/', views.submit_payroll, name='submit_payroll'),
    path('approve/<int:pk>/', views.approve_payroll, name='approve_payroll'),
    path('reject/<int:pk>/', views.reject_payroll, name='reject_payroll'),
    path('release/<int:pk>/', views.release_payroll, name='release_payroll'),
    path('detail/<int:pk>/', views.payroll_detail, name='payroll_detail'),
    path('detail/<int:pk>/pdf/', views.payslip_pdf, name='payslip_pdf'),
    path('delete/<int:pk>/', views.delete_payroll, name='delete_payroll'),
    path('settings/', views.deduction_settings, name='deduction_settings'),
]
