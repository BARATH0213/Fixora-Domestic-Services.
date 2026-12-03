from django.core.management.base import BaseCommand

from employees.seed import DEFAULT_EMPLOYEE_PASSWORD, ensure_default_employees


class Command(BaseCommand):
    help = 'Seed 10 employees for each of the 6 domestic services.'

    def handle(self, *args, **options):
        created = ensure_default_employees()
        if created:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Seeded {created} employees (default password: {DEFAULT_EMPLOYEE_PASSWORD}).'
                )
            )
        else:
            self.stdout.write('All sample employees already exist.')
