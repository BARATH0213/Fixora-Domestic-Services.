from decimal import Decimal

from django.db import OperationalError, ProgrammingError

from .models import Service

DEFAULT_SERVICES = [
    {
        'name': 'Plumbing',
        'description': (
            'Complete residential plumbing solutions including leak repairs, '
            'pipe fitting, tap and mixer installation, bathroom maintenance, and drain unclogging.'
        ),
        'price': Decimal('499.00'),
        'default_image': 'images/services/plumbing.svg',
        'is_available': True,
    },
    {
        'name': 'Electrical Repairs',
        'description': (
            'Certified electrical repairs covering switchboard troubleshooting, '
            'fan and light fixture installation, wiring checks, and MCB maintenance.'
        ),
        'price': Decimal('549.00'),
        'default_image': 'images/services/electrical.svg',
        'is_available': True,
    },
    {
        'name': 'House Cleaning',
        'description': (
            'Thorough home deep cleaning for kitchens, bathrooms, bedrooms, and living areas '
            'using safe, hygienic, and effective cleaning supplies.'
        ),
        'price': Decimal('999.00'),
        'default_image': 'images/services/house_cleaning.svg',
        'is_available': True,
    },
    {
        'name': 'AC Service',
        'description': (
            'Split and window AC servicing including filter cleaning, coil jet wash, '
            'cooling diagnostics, gas pressure check, and preventive maintenance.'
        ),
        'price': Decimal('699.00'),
        'default_image': 'images/services/ac_service.svg',
        'is_available': True,
    },
    {
        'name': 'Painting',
        'description': (
            'Interior and exterior wall painting with surface preparation, putty touch-ups, '
            'primer coat, and neat finishing for a refreshed home look.'
        ),
        'price': Decimal('1499.00'),
        'default_image': 'images/services/painting.svg',
        'is_available': True,
    },
    {
        'name': 'Carpentry',
        'description': (
            'Skilled carpentry services for furniture repair, door and hinge alignment, '
            'lock installation, wardrobe fixes, and custom wooden fittings.'
        ),
        'price': Decimal('599.00'),
        'default_image': 'images/services/carpentry.svg',
        'is_available': True,
    },
]


def ensure_default_services():
    """Populate the default domestic services if the Service table is empty."""
    try:
        if Service.objects.exists():
            return 0
        created = 0
        for item in DEFAULT_SERVICES:
            _, was_created = Service.objects.get_or_create(
                name=item['name'],
                defaults=item,
            )
            if was_created:
                created += 1
        return created
    except (OperationalError, ProgrammingError):
        return 0
