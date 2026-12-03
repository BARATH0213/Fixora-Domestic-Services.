from django.urls import path

from . import views

app_name = 'employees'

urlpatterns = [
    path('login/', views.employee_login_view, name='login'),
    path('dashboard/', views.employee_dashboard_view, name='dashboard'),
    path('jobs/', views.employee_jobs_view, name='jobs'),
    path('jobs/<int:pk>/', views.employee_job_detail_view, name='job_detail'),
    path('jobs/<int:pk>/status/', views.update_job_status_view, name='update_status'),
]
