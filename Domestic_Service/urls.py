"""
URL configuration for Domestic_Service project.
"""
import logging

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib import messages
from django.core.mail import EmailMessage
from django.shortcuts import redirect, render
from django.urls import include, path

from accounts.forms import ContactForm
from accounts.models import ContactMessage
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
            name = form.cleaned_data['name'].strip()
            sender_email = form.cleaned_data['email'].strip()
            subject = form.cleaned_data['subject'].strip()
            body_text = form.cleaned_data['message'].strip()

            ContactMessage.objects.create(
                name=name,
                email=sender_email,
                subject=subject,
                message=body_text,
            )

            email_msg = EmailMessage(
                subject=f'[Fixora Contact] {subject}',
                body=(
                    f'New contact message received on Fixora:\n\n'
                    f'Name: {name}\n'
                    f'Email: {sender_email}\n'
                    f'Subject: {subject}\n\n'
                    f'Message:\n{body_text}\n'
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[settings.CONTACT_EMAIL],
                reply_to=[sender_email],
            )
            try:
                email_msg.send(fail_silently=False)
                messages.success(
                    request,
                    'Thank you for contacting Fixora! Your message has been sent to our admin support team.',
                )
            except Exception:
                logging.getLogger(__name__).exception('Failed to send contact notification email.')
                messages.success(
                    request,
                    'Thank you for contacting Fixora! Your message was saved for our admin team.',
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
