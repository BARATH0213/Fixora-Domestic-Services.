from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.forms import StyledAuthenticationForm
from accounts.utils import employee_required, is_employee_user
from accounts.views import _safe_next_url
from bookings.models import Booking


def employee_login_view(request):
    """Authenticate an employee account; prompts credentials when switching roles."""
    if request.method == 'GET' and is_employee_user(request.user):
        return redirect('employees:dashboard')

    if request.method == 'POST':
        form = StyledAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not is_employee_user(user):
                messages.error(request, 'This account is not registered as an employee.')
            else:
                if request.user.is_authenticated and request.user != user:
                    logout(request)
                login(request, user)
                messages.success(request, f'Welcome, {user.get_full_name() or user.username}!')
                next_url = _safe_next_url(request)
                if next_url:
                    return redirect(next_url)
                return redirect('employees:dashboard')
        else:
            messages.error(request, 'Invalid employee username or password.')
    else:
        form = StyledAuthenticationForm(request)

    return render(request, 'auth/employee_login.html', {'form': form, 'next': request.GET.get('next', '')})


def _get_employee_jobs_context(employee, status_filter):
    jobs_qs = Booking.objects.filter(employee=employee).select_related('service', 'customer')
    stats = {
        'total': jobs_qs.count(),
        'assigned': jobs_qs.filter(status=Booking.STATUS_ASSIGNED).count(),
        'in_progress': jobs_qs.filter(status=Booking.STATUS_IN_PROGRESS).count(),
        'completed': jobs_qs.filter(status=Booking.STATUS_COMPLETED).count(),
    }

    valid_statuses = {
        Booking.STATUS_ASSIGNED,
        Booking.STATUS_IN_PROGRESS,
        Booking.STATUS_COMPLETED,
    }
    if status_filter in valid_statuses:
        jobs = jobs_qs.filter(status=status_filter)
    else:
        status_filter = ''
        jobs = jobs_qs

    heading_map = {
        '': 'Total Assigned Jobs',
        Booking.STATUS_ASSIGNED: 'Assigned Jobs (Pending Start)',
        Booking.STATUS_IN_PROGRESS: 'Jobs In Progress',
        Booking.STATUS_COMPLETED: 'Completed Jobs',
    }
    return {
        'employee': employee,
        'jobs': jobs,
        'stats': stats,
        'status_filter': status_filter,
        'page_heading': heading_map[status_filter],
    }


@employee_required
def employee_dashboard_view(request):
    """Show summary stats and assigned jobs for the logged-in employee."""
    employee = request.user.employee_profile
    status_filter = request.GET.get('status', '').strip()
    context = _get_employee_jobs_context(employee, status_filter)
    return render(request, 'employee/dashboard.html', context)


@employee_required
def employee_jobs_view(request):
    """Dedicated page showing filtered job details and status actions for the employee."""
    employee = request.user.employee_profile
    status_filter = request.GET.get('status', '').strip()
    context = _get_employee_jobs_context(employee, status_filter)
    return render(request, 'employee/jobs.html', context)


@employee_required
def employee_job_detail_view(request, pk):
    """Display full customer, address, and service details for an assigned job."""
    employee = request.user.employee_profile
    job = get_object_or_404(
        Booking.objects.select_related('service', 'customer'),
        pk=pk,
        employee=employee,
    )
    return render(
        request,
        'employee/job_detail.html',
        {
            'employee': employee,
            'job': job,
            'can_mark_in_progress': job.can_employee_mark_in_progress(),
            'can_mark_completed': job.can_employee_mark_completed(),
        },
    )


@employee_required
@require_POST
def update_job_status_view(request, pk):
    """Allow an assigned employee to mark a job In Progress or mark their work Completed."""
    employee = request.user.employee_profile
    job = get_object_or_404(Booking, pk=pk, employee=employee)
    new_status = request.POST.get('status', '').strip()

    if new_status == Booking.STATUS_IN_PROGRESS:
        if not job.can_employee_mark_in_progress():
            messages.error(
                request,
                f'Cannot change job #{job.pk} status from "{job.status}" to "{new_status}".',
            )
            return redirect('employees:job_detail', pk=job.pk)
        job.status = Booking.STATUS_IN_PROGRESS
        job.save(update_fields=['status', 'updated_at'])
        messages.success(request, f'Job #{job.pk} status updated to In Progress.')

    elif new_status == Booking.STATUS_COMPLETED:
        if not job.can_employee_mark_completed():
            messages.error(
                request,
                f'Job #{job.pk} cannot be marked completed right now (current status: "{job.status}").',
            )
            return redirect('employees:job_detail', pk=job.pk)

        job.employee_completed = True
        if job.customer_confirmed:
            job.status = Booking.STATUS_COMPLETED
            messages.success(request, f'Job #{job.pk} is now Completed.')
        else:
            job.status = Booking.STATUS_IN_PROGRESS
            messages.success(
                request,
                f'Job #{job.pk} marked completed by you. It will become Completed once the customer confirms.',
            )
        job.save(update_fields=['employee_completed', 'status', 'updated_at'])

    else:
        messages.error(request, 'Invalid status action.')
        return redirect('employees:job_detail', pk=job.pk)

    next_page = request.POST.get('next')
    if next_page == 'dashboard':
        return redirect('employees:dashboard')
    if next_page == 'jobs':
        return redirect('employees:jobs')
    return redirect('employees:job_detail', pk=job.pk)
