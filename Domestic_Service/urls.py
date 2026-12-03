"""
URL configuration for Domestic_Service project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import include, path

from accounts.forms import ContactForm
from services.models import Service
from services.seed import ensure_default_services


def home(request):
    ensure_default_services()
    services = Service.objects.filter(is_available=True)[:6]
    return render(request, 'home.html', {'services': services})


def about_page(request):
    ensure_default_services()
    services_count = Service.objects.filter(is_available=True).count()
    return render(request, 'pages/about.html', {'services_count': services_count})


def contact_page(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            messages.success(
                request,
                'Thank you for contacting Fixora! Our support team will get back to you soon.',
            )
            return redirect('contact')
        messages.error(request, 'Please correct the errors in the contact form.')
    else:
        form = ContactForm()
    return render(request, 'pages/contact.html', {'form': form})


urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('about/', about_page, name='about'),
    path('contact/', contact_page, name='contact'),
    path('', include('accounts.urls')),
    path('admin-panel/', include('accounts.admin_urls')),
    path('services/', include('services.urls')),
    path('bookings/', include('bookings.urls')),
    path('employees/', include('employees.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
