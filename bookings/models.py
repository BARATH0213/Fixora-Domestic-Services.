from django.contrib.auth.models import User
from django.db import models

from employees.models import Employee
from services.models import Service


class Booking(models.Model):
    """Represents a customer's service booking and its lifecycle status."""

    STATUS_PENDING = 'Pending'
    STATUS_ACCEPTED = 'Accepted'
    STATUS_ASSIGNED = 'Assigned'
    STATUS_IN_PROGRESS = 'In Progress'
    STATUS_COMPLETED = 'Completed'
    STATUS_CANCELLED = 'Cancelled'
    STATUS_REJECTED = 'Rejected'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_ACCEPTED, 'Accepted'),
        (STATUS_ASSIGNED, 'Assigned'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_CANCELLED, 'Cancelled'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    CANCELLABLE_STATUSES = {
        STATUS_PENDING,
        STATUS_ACCEPTED,
        STATUS_ASSIGNED,
    }

    STATUS_BADGE_MAP = {
        STATUS_PENDING: 'bg-warning text-dark',
        STATUS_ACCEPTED: 'bg-info text-dark',
        STATUS_ASSIGNED: 'bg-primary',
        STATUS_IN_PROGRESS: 'bg-secondary',
        STATUS_COMPLETED: 'bg-success',
        STATUS_CANCELLED: 'bg-dark',
        STATUS_REJECTED: 'bg-danger',
    }

    customer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='bookings',
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name='bookings',
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_bookings',
    )
    booking_date = models.DateField()
    booking_time = models.TimeField()
    customer_name = models.CharField(max_length=120)
    contact_phone = models.CharField(max_length=20)
    service_address = models.TextField()
    notes = models.TextField(blank=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    employee_completed = models.BooleanField(default=False)
    customer_confirmed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Booking #{self.pk} - {self.service.name} ({self.status})"

    def can_cancel(self):
        """Customers may cancel only before work has started or finished."""
        return self.status in self.CANCELLABLE_STATUSES and not self.employee_completed

    def is_awaiting_customer_confirmation(self):
        """True when the employee finished work and customer confirmation is pending."""
        return (
            self.employee_completed
            and not self.customer_confirmed
            and self.status == self.STATUS_IN_PROGRESS
        )

    def can_customer_confirm_completion(self):
        """Customer can finalize Completed status only after employee marks work done."""
        return self.is_awaiting_customer_confirmation()

    def can_employee_mark_in_progress(self):
        return self.status == self.STATUS_ASSIGNED and not self.employee_completed

    def can_employee_mark_completed(self):
        return (
            self.status in {self.STATUS_ASSIGNED, self.STATUS_IN_PROGRESS}
            and not self.employee_completed
        )

    def can_download_invoice(self):
        """Invoice becomes available only after customer confirms completion."""
        return self.status == self.STATUS_COMPLETED and self.customer_confirmed

    def status_badge_class(self):
        """Return Bootstrap badge classes corresponding to the booking status."""
        return self.STATUS_BADGE_MAP.get(self.status, 'bg-secondary')
