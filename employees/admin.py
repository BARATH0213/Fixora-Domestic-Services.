from django.contrib import admin

from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'specialization', 'service', 'is_available')
    list_filter = ('is_available', 'service')
    search_fields = ('user__username', 'user__first_name', 'specialization', 'phone')
