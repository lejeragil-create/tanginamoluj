from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from .views import (DashboardLoginView, dashboard_redirect, logout_view,
                    manager_dashboard, ops_manager_dashboard,
                    super_manager_dashboard, worker_dashboard)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/login/', DashboardLoginView.as_view(), name='login'),
    path('accounts/logout/', logout_view, name='logout'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('dashboard/', dashboard_redirect, name='dashboard'),
    path('dashboard/worker/', worker_dashboard, name='worker_dashboard'),
    path('dashboard/manager/', manager_dashboard, name='manager_dashboard'),
    path('dashboard/ops-manager/', ops_manager_dashboard, name='ops_manager_dashboard'),
    path('dashboard/super-manager/', super_manager_dashboard, name='super_manager_dashboard'),
    path('', RedirectView.as_view(url='/employees/', permanent=False)),
    path('employees/', include('employees.urls')),
    path('attendance/', include('attendance.urls')),
    path('payroll/', include('payroll.urls')),
]
