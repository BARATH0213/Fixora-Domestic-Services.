from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Service
from .seed import ensure_default_services


def service_list_view(request):
    """Display all domestic services with optional keyword search."""
    ensure_default_services()
    query = request.GET.get('q', '').strip()
    services = Service.objects.all()
    if query:
        services = services.filter(Q(name__icontains=query) | Q(description__icontains=query))

    return render(
        request,
        'services/service_list.html',
        {
            'services': services,
            'query': query,
        },
    )


def service_detail_view(request, pk):
    """Display details, pricing, and booking entry point for a single service."""
    ensure_default_services()
    service = get_object_or_404(Service, pk=pk)
    related_services = Service.objects.filter(is_available=True).exclude(pk=service.pk)[:3]
    return render(
        request,
        'services/service_detail.html',
        {
            'service': service,
            'related_services': related_services,
        },
    )
