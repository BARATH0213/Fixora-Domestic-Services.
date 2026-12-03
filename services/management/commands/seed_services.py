from django.core.management.base import BaseCommand

from services.seed import ensure_default_services


class Command(BaseCommand):
    help = 'Seed default domestic services when the services table is empty.'

    def handle(self, *args, **options):
        created = ensure_default_services()
        if created:
            self.stdout.write(self.style.SUCCESS(f'Seeded {created} sample domestic services.'))
        else:
            self.stdout.write('Services already exist; no sample data added.')
