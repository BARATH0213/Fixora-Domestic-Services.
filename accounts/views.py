import json

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from bookings.models import Booking
from services.models import Service
from services.seed import ensure_default_services

from .assistant import build_assistant_reply
from .forms import CustomerProfileForm, CustomerRegistrationForm, StyledAuthenticationForm
from .models import CustomerProfile
from .utils import customer_required, is_admin_user, is_customer_user, is_employee_user


def _safe_next_url(request):
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return None


def register_view(request):
    """Register a new customer account."""
    if request.user.is_authenticated:
        return redirect('accounts:dashboard_redirect')

    if request.method == 'POST':
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Registration successful! Please log in with your new account.')
            return redirect('accounts:login')
        messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomerRegistrationForm()

    return render(request, 'register.html', {'form': form})


def login_view(request):
    """Authenticate a user and redirect to the appropriate role dashboard."""
    if request.method == 'GET' and is_customer_user(request.user):
        return redirect('accounts:customer_dashboard')

    if request.method == 'POST':
        form = StyledAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if request.user.is_authenticated and request.user != user:
                logout(request)
            login(request, user)
            messages.success(request, f'Welcome back, {user.get_full_name() or user.username}!')
            next_url = _safe_next_url(request)
            if next_url:
                return redirect(next_url)
            return redirect('accounts:dashboard_redirect')
        messages.error(request, 'Invalid username or password.')
    else:
        form = StyledAuthenticationForm(request)

    return render(request, 'login.html', {'form': form, 'next': request.GET.get('next', '')})


def admin_login_view(request):
    """Dedicated administrator login view; prompts credentials when switching roles."""
    if request.method == 'GET' and is_admin_user(request.user):
        return redirect('admin_panel:dashboard')

    if request.method == 'POST':
        form = StyledAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if not is_admin_user(user):
                messages.error(request, 'This account does not have administrator privileges.')
            else:
                if request.user.is_authenticated and request.user != user:
                    logout(request)
                login(request, user)
                messages.success(request, f'Welcome, Administrator {user.get_full_name() or user.username}!')
                next_url = _safe_next_url(request)
                if next_url:
                    return redirect(next_url)
                return redirect('admin_panel:dashboard')
        else:
            messages.error(request, 'Invalid administrator username or password.')
    else:
        form = StyledAuthenticationForm(request)

    return render(request, 'auth/admin_login.html', {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    """Log out the authenticated user safely via POST."""
    logout(request)
    messages.info(request, 'You have been logged out successfully.')
    return redirect('home')


@login_required
def dashboard_redirect(request):
    """Send authenticated users to the dashboard matching their role."""
    if is_admin_user(request.user):
        return redirect('admin_panel:dashboard')
    if is_employee_user(request.user):
        return redirect('employees:dashboard')
    return redirect('accounts:customer_dashboard')


@customer_required
def customer_dashboard(request):
    """Customer overview showing booking stats, recent bookings, and services."""
    ensure_default_services()
    profile, _ = CustomerProfile.objects.get_or_create(
        user=request.user,
        defaults={'phone': '', 'address': ''},
    )
    bookings_qs = Booking.objects.filter(customer=request.user).select_related('service', 'employee__user')

    stats = {
        'total': bookings_qs.count(),
        'active': bookings_qs.filter(
            status__in=[
                Booking.STATUS_PENDING,
                Booking.STATUS_ACCEPTED,
                Booking.STATUS_ASSIGNED,
                Booking.STATUS_IN_PROGRESS,
            ]
        ).count(),
        'completed': bookings_qs.filter(status=Booking.STATUS_COMPLETED).count(),
        'cancelled': bookings_qs.filter(
            status__in=[Booking.STATUS_CANCELLED, Booking.STATUS_REJECTED]
        ).count(),
    }

    recent_bookings = bookings_qs[:6]
    available_services = Service.objects.filter(is_available=True)[:6]

    return render(
        request,
        'customer/dashboard.html',
        {
            'profile': profile,
            'stats': stats,
            'recent_bookings': recent_bookings,
            'available_services': available_services,
        },
    )


@customer_required
def customer_profile_view(request):
    """Allow customers to view and update their contact details and default address."""
    profile, _ = CustomerProfile.objects.get_or_create(
        user=request.user,
        defaults={'phone': '', 'address': ''},
    )

    if request.method == 'POST':
        form = CustomerProfileForm(request.POST, user=request.user)
        if form.is_valid():
            request.user.first_name = form.cleaned_data['first_name'].strip()
            request.user.last_name = form.cleaned_data['last_name'].strip()
            request.user.email = form.cleaned_data['email']
            request.user.save()

            profile.phone = form.cleaned_data['phone']
            profile.address = form.cleaned_data['address'].strip()
            profile.save()

            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
        messages.error(request, 'Please fix the errors in your profile details.')
    else:
        form = CustomerProfileForm(
            user=request.user,
            initial={
                'first_name': request.user.first_name,
                'last_name': request.user.last_name,
                'email': request.user.email,
                'phone': profile.phone,
                'address': profile.address,
            },
        )

    return render(request, 'customer/profile.html', {'form': form, 'profile': profile})


@require_POST
def assistant_ask_view(request):
    """Answer customer/visitor questions about Fixora via JSON for the AI guide widget."""
    question = ''
    if request.content_type and 'application/json' in request.content_type:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
            question = payload.get('question', '')
        except (ValueError, UnicodeDecodeError):
            return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)
    else:
        question = request.POST.get('question', '')

    if not (question or '').strip():
        return JsonResponse({'error': 'Please enter a question.'}, status=400)

    data = build_assistant_reply(question, user=request.user)
    return JsonResponse(data)
