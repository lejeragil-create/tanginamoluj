from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.attendance_list, name='attendance_list'),
    path('mark/', views.mark_attendance, name='mark_attendance'),
    path('leaves/', views.leave_requests, name='leave_requests'),
    path('leaves/<int:pk>/approve/', views.approve_leave, name='approve_leave'),
    path('leaves/<int:pk>/reject/', views.reject_leave, name='reject_leave'),
    path('leaves/<int:pk>/cancel/', views.cancel_leave, name='cancel_leave'),
    path('edit/<int:pk>/', views.edit_attendance, name='edit_attendance'),
    path('delete/<int:pk>/', views.delete_attendance, name='delete_attendance'),
]
