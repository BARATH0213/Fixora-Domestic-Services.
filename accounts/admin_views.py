from django.contrib import messages
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Case, Count, IntegerField, ProtectedError, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import ContactMessage
from accounts.utils import admin_required
from bookings.models import Booking
from employees.forms import EmployeeCreateForm, EmployeeEditForm
from employees.models import Employee
from services.forms import ServiceForm
from services.models import Service
from services.seed import ensure_default_services


@admin_required
def admin_dashboard_view(request):
    """Administrator overview with platform statistics and ongoing/pending bookings."""
    ensure_default_services()
    customers_count = User.objects.filter(
        is_staff=False,
        is_superuser=False,
        employee_profile__isnull=True,
    ).count()

    stats = {
        'total_customers': customers_count,
        'total_employees': Employee.objects.count(),
        'total_services': Service.objects.count(),
        'total_bookings': Booking.objects.count(),
        'pending_bookings': Booking.objects.filter(status=Booking.STATUS_PENDING).count(),
        'completed_bookings': Booking.objects.filter(status=Booking.STATUS_COMPLETED).count(),
        'ongoing_bookings': Booking.objects.filter(
            status__in=[Booking.STATUS_ACCEPTED, Booking.STATUS_ASSIGNED, Booking.STATUS_IN_PROGRESS]
        ).count(),
        'total_messages': ContactMessage.objects.count(),
        'unread_messages': ContactMessage.objects.filter(is_read=False).count(),
    }

    pending_requests = (
        Booking.objects.filter(status=Booking.STATUS_PENDING)
        .select_related('customer', 'service', 'employee__user')[:8]
    )
    ongoing_jobs = (
        Booking.objects.filter(
            status__in=[Booking.STATUS_ACCEPTED, Booking.STATUS_ASSIGNED, Booking.STATUS_IN_PROGRESS]
        )
        .select_related('customer', 'service', 'employee__user')[:8]
    )

    return render(
        request,
        'admin_panel/dashboard.html',
        {
            'stats': stats,
            'pending_requests': pending_requests,
            'ongoing_jobs': ongoing_jobs,
        },
    )


@admin_required
def admin_customers_view(request):
    """List all registered customers and their contact/booking summary."""
    query = request.GET.get('q', '').strip()
    customers = (
        User.objects.filter(
            is_staff=False,
            is_superuser=False,
            employee_profile__isnull=True,
        )
        .select_related('customer_profile')
        .annotate(booking_count=Count('bookings'))
        .order_by('-date_joined')
    )
    if query:
        customers = customers.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
            | Q(customer_profile__phone__icontains=query)
        )

    return render(
        request,
        'admin_panel/customers.html',
        {
            'customers': customers,
            'query': query,
        },
    )


@admin_required
def admin_bookings_view(request):
    """List and filter all booking requests across the system."""
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    bookings = Booking.objects.select_related('customer', 'service', 'employee__user')
    valid_statuses = {choice[0] for choice in Booking.STATUS_CHOICES}

    if status_filter == 'ongoing':
        bookings = bookings.filter(
            status__in=[Booking.STATUS_ACCEPTED, Booking.STATUS_ASSIGNED, Booking.STATUS_IN_PROGRESS]
        )
    elif status_filter in valid_statuses:
        bookings = bookings.filter(status=status_filter)
    else:
        status_filter = ''

    if query:
        bookings = bookings.filter(
            Q(customer_name__icontains=query)
            | Q(customer__username__icontains=query)
            | Q(service__name__icontains=query)
            | Q(contact_phone__icontains=query)
        )

    return render(
        request,
        'admin_panel/bookings.html',
        {
            'bookings': bookings,
            'status_filter': status_filter,
            'query': query,
            'status_choices': Booking.STATUS_CHOICES,
        },
    )


@admin_required
def admin_booking_detail_view(request, pk):
    """Detailed booking view allowing admin to accept, reject, or assign an employee."""
    booking = get_object_or_404(
        Booking.objects.select_related('customer', 'service', 'employee__user'),
        pk=pk,
    )
    employees = (
        Employee.objects.filter(is_available=True)
        .select_related('user', 'service')
        .annotate(
            matches_service=Case(
                When(service=booking.service, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        .order_by('matches_service', 'user__first_name', 'user__last_name')
    )
    can_accept = booking.status == Booking.STATUS_PENDING
    can_reject = booking.status in {
        Booking.STATUS_PENDING,
        Booking.STATUS_ACCEPTED,
        Booking.STATUS_ASSIGNED,
    }
    can_assign = booking.status in {
        Booking.STATUS_PENDING,
        Booking.STATUS_ACCEPTED,
        Booking.STATUS_ASSIGNED,
    }
    services_list = Service.objects.order_by('name')
    default_service_filter = booking.service_id
    if booking.employee and booking.employee.service_id:
        default_service_filter = booking.employee.service_id

    return render(
        request,
        'admin_panel/booking_detail.html',
        {
            'booking': booking,
            'employees': employees,
            'services_list': services_list,
            'default_service_filter': default_service_filter,
            'can_accept': can_accept,
            'can_reject': can_reject,
            'can_assign': can_assign,
            'status_choices': Booking.STATUS_CHOICES,
        },
    )


@admin_required
@require_POST
def admin_accept_booking_view(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if booking.status != Booking.STATUS_PENDING:
        messages.error(request, f'Booking #{booking.pk} cannot be accepted from "{booking.status}".')
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    booking.status = Booking.STATUS_ACCEPTED
    booking.save(update_fields=['status', 'updated_at'])
    messages.success(request, f'Booking #{booking.pk} has been accepted.')
    return redirect('admin_panel:booking_detail', pk=booking.pk)


@admin_required
@require_POST
def admin_reject_booking_view(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if booking.status not in {Booking.STATUS_PENDING, Booking.STATUS_ACCEPTED, Booking.STATUS_ASSIGNED}:
        messages.error(request, f'Booking #{booking.pk} cannot be rejected from "{booking.status}".')
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    booking.status = Booking.STATUS_REJECTED
    booking.save(update_fields=['status', 'updated_at'])
    messages.warning(request, f'Booking #{booking.pk} has been rejected.')
    return redirect('admin_panel:booking_detail', pk=booking.pk)


@admin_required
@require_POST
def admin_assign_employee_view(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if booking.status not in {Booking.STATUS_PENDING, Booking.STATUS_ACCEPTED, Booking.STATUS_ASSIGNED}:
        messages.error(
            request,
            f'Cannot assign an employee when booking status is "{booking.status}".',
        )
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    employee_id = request.POST.get('employee_id')
    if not employee_id:
        messages.error(request, 'Please select an employee to assign.')
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    employee = get_object_or_404(Employee, pk=employee_id)
    booking.employee = employee
    booking.status = Booking.STATUS_ASSIGNED
    booking.save(update_fields=['employee', 'status', 'updated_at'])
    messages.success(
        request,
        f'Assigned {employee.full_name} to Booking #{booking.pk}. Status set to Assigned.',
    )
    return redirect('admin_panel:booking_detail', pk=booking.pk)


@admin_required
@require_POST
def admin_update_booking_status_view(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    new_status = request.POST.get('status', '').strip()
    valid_statuses = {choice[0] for choice in Booking.STATUS_CHOICES}
    if new_status not in valid_statuses:
        messages.error(request, 'Invalid booking status selected.')
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    if new_status == Booking.STATUS_ASSIGNED and not booking.employee:
        messages.error(request, 'Assign an employee before setting status to Assigned.')
        return redirect('admin_panel:booking_detail', pk=booking.pk)

    booking.status = new_status
    booking.save(update_fields=['status', 'updated_at'])
    messages.success(request, f'Booking #{booking.pk} status updated to {new_status}.')
    return redirect('admin_panel:booking_detail', pk=booking.pk)


@admin_required
def admin_services_view(request):
    ensure_default_services()
    services = Service.objects.annotate(booking_count=Count('bookings')).order_by('name')
    return render(request, 'admin_panel/services.html', {'services': services})


@admin_required
def admin_service_create_view(request):
    if request.method == 'POST':
        form = ServiceForm(request.POST, request.FILES)
        if form.is_valid():
            service = form.save()
            messages.success(request, f'Service "{service.name}" added successfully.')
            return redirect('admin_panel:services')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ServiceForm()

    return render(
        request,
        'admin_panel/service_form.html',
        {'form': form, 'page_title': 'Add New Service', 'is_edit': False},
    )


@admin_required
def admin_service_edit_view(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if request.method == 'POST':
        form = ServiceForm(request.POST, request.FILES, instance=service)
        if form.is_valid():
            service = form.save()
            messages.success(request, f'Service "{service.name}" updated successfully.')
            return redirect('admin_panel:services')
        messages.error(request, 'Please fix the errors below.')
    else:
        form = ServiceForm(instance=service)

    return render(
        request,
        'admin_panel/service_form.html',
        {'form': form, 'service': service, 'page_title': f'Edit Service: {service.name}', 'is_edit': True},
    )


@admin_required
@require_POST
def admin_service_delete_view(request, pk):
    service = get_object_or_404(Service, pk=pk)
    name = service.name
    try:
        service.delete()
        messages.success(request, f'Service "{name}" was deleted.')
    except ProtectedError:
        messages.error(
            request,
            f'Cannot delete "{name}" because existing bookings reference it. '
            'You can mark it unavailable instead.',
        )
    return redirect('admin_panel:services')


@admin_required
def admin_employees_view(request):
    service_filter = request.GET.get('service', '').strip()
    query = request.GET.get('q', '').strip()

    employees = (
        Employee.objects.select_related('user', 'service')
        .annotate(job_count=Count('assigned_bookings'))
        .order_by('service__name', 'user__first_name', 'user__username')
    )
    if service_filter.isdigit():
        employees = employees.filter(service_id=int(service_filter))
    else:
        service_filter = ''

    if query:
        employees = employees.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__username__icontains=query)
            | Q(specialization__icontains=query)
            | Q(phone__icontains=query)
        )

    services_list = Service.objects.order_by('name')
    return render(
        request,
        'admin_panel/employees.html',
        {
            'employees': employees,
            'services_list': services_list,
            'service_filter': service_filter,
            'query': query,
        },
    )


@admin_required
def admin_employee_create_view(request):
    if request.method == 'POST':
        form = EmployeeCreateForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'Employee "{user.get_full_name() or user.username}" added.')
            return redirect('admin_panel:employees')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = EmployeeCreateForm()

    return render(
        request,
        'admin_panel/employee_form.html',
        {'form': form, 'page_title': 'Add New Employee', 'is_edit': False},
    )


@admin_required
@transaction.atomic
def admin_employee_edit_view(request, pk):
    employee = get_object_or_404(Employee.objects.select_related('user'), pk=pk)
    if request.method == 'POST':
        form = EmployeeEditForm(request.POST, employee=employee)
        if form.is_valid():
            employee.user.first_name = form.cleaned_data['first_name'].strip()
            employee.user.last_name = form.cleaned_data['last_name'].strip()
            employee.user.email = form.cleaned_data['email']
            employee.user.save()

            employee.phone = form.cleaned_data['phone']
            employee.specialization = form.cleaned_data['specialization'].strip()
            employee.service = form.cleaned_data.get('service')
            employee.address = (form.cleaned_data.get('address') or '').strip()
            employee.is_available = form.cleaned_data.get('is_available', True)
            employee.save()

            messages.success(request, f'Employee "{employee.full_name}" updated.')
            return redirect('admin_panel:employees')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = EmployeeEditForm(
            employee=employee,
            initial={
                'first_name': employee.user.first_name,
                'last_name': employee.user.last_name,
                'email': employee.user.email,
                'phone': employee.phone,
                'specialization': employee.specialization,
                'service': employee.service,
                'address': employee.address,
                'is_available': employee.is_available,
            },
        )

    return render(
        request,
        'admin_panel/employee_form.html',
        {
            'form': form,
            'employee': employee,
            'page_title': f'Edit Employee: {employee.full_name}',
            'is_edit': True,
        },
    )


@admin_required
@require_POST
def admin_employee_delete_view(request, pk):
    employee = get_object_or_404(Employee.objects.select_related('user'), pk=pk)
    name = employee.full_name
    user = employee.user
    employee.delete()
    user.delete()
    messages.success(request, f'Employee "{name}" has been removed.')
    return redirect('admin_panel:employees')


@admin_required
def admin_messages_view(request):
    """Display all customer/visitor inquiries sent through the Contact Us page."""
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()

    inbox = ContactMessage.objects.all()
    if status_filter == 'unread':
        inbox = inbox.filter(is_read=False)
    elif status_filter == 'read':
        inbox = inbox.filter(is_read=True)
    else:
        status_filter = ''

    if query:
        inbox = inbox.filter(
            Q(name__icontains=query)
            | Q(email__icontains=query)
            | Q(subject__icontains=query)
            | Q(message__icontains=query)
        )

    return render(
        request,
        'admin_panel/messages.html',
        {
            'inbox': inbox,
            'status_filter': status_filter,
            'query': query,
            'total_count': ContactMessage.objects.count(),
            'unread_count': ContactMessage.objects.filter(is_read=False).count(),
        },
    )


@admin_required
@require_POST
def admin_toggle_message_read_view(request, pk):
    msg = get_object_or_404(ContactMessage, pk=pk)
    msg.is_read = not msg.is_read
    msg.save(update_fields=['is_read'])
    state = 'read' if msg.is_read else 'unread'
    messages.success(request, f'Message "{msg.subject}" marked as {state}.')
    return redirect('admin_panel:messages')


@admin_required
@require_POST
def admin_delete_message_view(request, pk):
    msg = get_object_or_404(ContactMessage, pk=pk)
    subject = msg.subject
    msg.delete()
    messages.success(request, f'Message "{subject}" deleted.')
    return redirect('admin_panel:messages')
