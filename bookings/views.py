from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import CustomerProfile
from accounts.utils import customer_required
from services.models import Service

from .forms import BookingForm
from .invoice_pdf import generate_booking_invoice_pdf
from .models import Booking


@customer_required
def create_booking_view(request, service_id):
    """Allow an authenticated customer to book an available service."""
    service = get_object_or_404(Service, pk=service_id)
    if not service.is_available:
        messages.error(request, f'{service.name} is currently unavailable for booking.')
        return redirect('services:detail', pk=service.pk)

    profile = CustomerProfile.objects.filter(user=request.user).first()

    if request.method == 'POST':
        form = BookingForm(request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.customer = request.user
            booking.service = service
            booking.total_price = service.price
            booking.status = Booking.STATUS_PENDING
            booking.save()
            messages.success(
                request,
                f'Your booking (#{booking.pk}) for {service.name} has been submitted and is Pending confirmation.',
            )
            return redirect('bookings:detail', pk=booking.pk)
        messages.error(request, 'Please correct the errors in your booking form.')
    else:
        initial_data = {
            'customer_name': request.user.get_full_name() or request.user.username,
            'contact_phone': profile.phone if profile else '',
            'service_address': profile.address if profile else '',
        }
        form = BookingForm(initial=initial_data)

    return render(
        request,
        'bookings/book_service.html',
        {
            'service': service,
            'form': form,
        },
    )


@customer_required
def booking_history_view(request):
    """List all bookings owned by the logged-in customer."""
    status_filter = request.GET.get('status', '').strip()
    bookings = Booking.objects.filter(customer=request.user).select_related('service', 'employee__user')

    valid_statuses = {choice[0] for choice in Booking.STATUS_CHOICES}
    if status_filter == 'active':
        bookings = bookings.filter(
            status__in=[
                Booking.STATUS_PENDING,
                Booking.STATUS_ACCEPTED,
                Booking.STATUS_ASSIGNED,
                Booking.STATUS_IN_PROGRESS,
            ]
        )
    elif status_filter == 'cancelled':
        bookings = bookings.filter(status__in=[Booking.STATUS_CANCELLED, Booking.STATUS_REJECTED])
    elif status_filter in valid_statuses:
        bookings = bookings.filter(status=status_filter)
    else:
        status_filter = ''

    return render(
        request,
        'customer/booking_history.html',
        {
            'bookings': bookings,
            'status_filter': status_filter,
            'status_choices': Booking.STATUS_CHOICES,
        },
    )


@customer_required
def booking_detail_view(request, pk):
    """Show full details and status tracking for a customer's own booking."""
    booking = get_object_or_404(
        Booking.objects.select_related('service', 'employee__user'),
        pk=pk,
        customer=request.user,
    )
    return render(
        request,
        'customer/booking_detail.html',
        {
            'booking': booking,
        },
    )


@customer_required
@require_POST
def cancel_booking_view(request, pk):
    """Allow customers to cancel their own booking when permitted by status."""
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    if not booking.can_cancel():
        messages.error(
            request,
            f'Booking #{booking.pk} cannot be cancelled because its status is "{booking.status}".',
        )
        return redirect('bookings:detail', pk=booking.pk)

    booking.status = Booking.STATUS_CANCELLED
    booking.save(update_fields=['status', 'updated_at'])
    messages.success(request, f'Booking #{booking.pk} has been cancelled.')
    return redirect('bookings:detail', pk=booking.pk)


@customer_required
@require_POST
def confirm_completion_view(request, pk):
    """Finalize Completed status only after both employee and customer confirm."""
    booking = get_object_or_404(Booking, pk=pk, customer=request.user)
    if not booking.can_customer_confirm_completion():
        messages.error(
            request,
            'Completion can only be confirmed after the assigned employee marks the work as completed.',
        )
        return redirect('bookings:detail', pk=booking.pk)

    booking.customer_confirmed = True
    booking.status = Booking.STATUS_COMPLETED
    booking.save(update_fields=['customer_confirmed', 'status', 'updated_at'])
    messages.success(
        request,
        f'Thank you! Booking #{booking.pk} is now Completed. Your PDF invoice is ready to download.',
    )
    next_page = request.POST.get('next')
    if next_page == 'dashboard':
        return redirect('accounts:customer_dashboard')
    if next_page == 'history':
        return redirect('bookings:history')
    return redirect('bookings:detail', pk=booking.pk)


def _get_confirmed_booking_for_invoice(request, pk):
    booking = get_object_or_404(
        Booking.objects.select_related('service', 'employee__user', 'customer'),
        pk=pk,
        customer=request.user,
    )
    if not booking.can_download_invoice():
        messages.error(
            request,
            'Invoice is available only after you confirm the booking as Completed.',
        )
        return None
    return booking


@customer_required
def booking_invoice_view(request, pk):
    """Display printable invoice page for a customer-confirmed completed booking."""
    booking = _get_confirmed_booking_for_invoice(request, pk)
    if booking is None:
        return redirect('bookings:detail', pk=pk)

    return render(
        request,
        'customer/booking_invoice.html',
        {
            'booking': booking,
            'invoice_number': f'INV-{booking.pk:05d}',
        },
    )


@customer_required
def booking_invoice_pdf_view(request, pk):
    """Download a PDF invoice for a customer-confirmed completed booking."""
    booking = _get_confirmed_booking_for_invoice(request, pk)
    if booking is None:
        return redirect('bookings:detail', pk=pk)

    pdf_bytes = generate_booking_invoice_pdf(booking)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="fixora-invoice-{booking.pk:05d}.pdf"'
    return response
