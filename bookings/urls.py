from django.urls import path

from . import views

app_name = 'bookings'

urlpatterns = [
    path('book/<int:service_id>/', views.create_booking_view, name='create'),
    path('history/', views.booking_history_view, name='history'),
    path('<int:pk>/', views.booking_detail_view, name='detail'),
    path('<int:pk>/cancel/', views.cancel_booking_view, name='cancel'),
    path('<int:pk>/confirm-complete/', views.confirm_completion_view, name='confirm_complete'),
    path('<int:pk>/invoice/', views.booking_invoice_view, name='invoice'),
    path('<int:pk>/invoice/pdf/', views.booking_invoice_pdf_view, name='invoice_pdf'),
]
