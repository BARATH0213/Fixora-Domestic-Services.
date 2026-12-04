from django.urls import path

from . import admin_views

app_name = 'admin_panel'

urlpatterns = [
    path('', admin_views.admin_dashboard_view, name='dashboard'),
    path('customers/', admin_views.admin_customers_view, name='customers'),
    path('bookings/', admin_views.admin_bookings_view, name='bookings'),
    path('bookings/<int:pk>/', admin_views.admin_booking_detail_view, name='booking_detail'),
    path('bookings/<int:pk>/accept/', admin_views.admin_accept_booking_view, name='accept_booking'),
    path('bookings/<int:pk>/reject/', admin_views.admin_reject_booking_view, name='reject_booking'),
    path('bookings/<int:pk>/assign/', admin_views.admin_assign_employee_view, name='assign_employee'),
    path('bookings/<int:pk>/status/', admin_views.admin_update_booking_status_view, name='update_booking_status'),
    path('services/', admin_views.admin_services_view, name='services'),
    path('services/add/', admin_views.admin_service_create_view, name='service_add'),
    path('services/<int:pk>/edit/', admin_views.admin_service_edit_view, name='service_edit'),
    path('services/<int:pk>/delete/', admin_views.admin_service_delete_view, name='service_delete'),
    path('employees/', admin_views.admin_employees_view, name='employees'),
    path('employees/add/', admin_views.admin_employee_create_view, name='employee_add'),
    path('employees/<int:pk>/edit/', admin_views.admin_employee_edit_view, name='employee_edit'),
    path('employees/<int:pk>/delete/', admin_views.admin_employee_delete_view, name='employee_delete'),
    path('messages/', admin_views.admin_messages_view, name='messages'),
    path('messages/<int:pk>/toggle-read/', admin_views.admin_toggle_message_read_view, name='toggle_message_read'),
    path('messages/<int:pk>/delete/', admin_views.admin_delete_message_view, name='delete_message'),
]
