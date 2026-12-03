from django.contrib.auth.models import User
from django.db import models

from services.models import Service


class Employee(models.Model):
    """Represents a service technician who handles assigned bookings."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='employee_profile',
    )
    phone = models.CharField(max_length=20)
    specialization = models.CharField(max_length=120)
    service = models.ForeignKey(
        Service,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employees',
    )
    address = models.TextField(blank=True)
    is_available = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']

    def __str__(self):
        full_name = self.user.get_full_name() or self.user.username
        return f"{full_name} ({self.specialization})"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username
