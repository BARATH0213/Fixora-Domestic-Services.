from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'customer',
        'service',
        'employee',
        'booking_date',
        'booking_time',
        'status',
        'employee_completed',
        'customer_confirmed',
        'total_price',
    )
    list_filter = ('status', 'employee_completed', 'customer_confirmed', 'booking_date', 'service')
    search_fields = ('customer__username', 'customer_name', 'contact_phone', 'service__name')
