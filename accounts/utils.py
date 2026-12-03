from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect

from employees.models import Employee


def is_admin_user(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def is_employee_user(user):
    if not user or not user.is_authenticated or is_admin_user(user):
        return False
    return Employee.objects.filter(user=user).exists()


def is_customer_user(user):
    return bool(
        user
        and user.is_authenticated
        and not is_admin_user(user)
        and not is_employee_user(user)
    )


def get_user_role(user):
    if not user or not user.is_authenticated:
        return 'anonymous'
    if is_admin_user(user):
        return 'admin'
    if is_employee_user(user):
        return 'employee'
    return 'customer'


def customer_required(view_func):
    """Allow only authenticated customer accounts."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not is_customer_user(request.user):
            messages.info(request, 'Please log in with your customer credentials to continue.')
            return redirect_to_login(request.get_full_path(), login_url='accounts:login')
        return view_func(request, *args, **kwargs)

    return _wrapped


def employee_required(view_func):
    """Allow only authenticated employee accounts."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not is_employee_user(request.user):
            messages.info(request, 'Please log in with your employee credentials to continue.')
            return redirect_to_login(request.get_full_path(), login_url='employees:login')
        return view_func(request, *args, **kwargs)

    return _wrapped


def admin_required(view_func):
    """Allow only authenticated staff or superuser administrators."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not is_admin_user(request.user):
            messages.info(request, 'Please log in with administrator credentials to continue.')
            return redirect_to_login(request.get_full_path(), login_url='accounts:admin_login')
        return view_func(request, *args, **kwargs)

    return _wrapped
