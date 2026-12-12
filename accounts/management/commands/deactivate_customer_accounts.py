from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        'Deactivate (is_active=False) non-staff customer accounts. '
        'Accounts are kept for order history; nothing is deleted.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Report what would change without writing to the database.',
        )

    def handle(self, *args, **options):
        User = get_user_model()
        targets = User.objects.filter(
            is_staff=False,
            is_superuser=False,
            is_active=True,
        ).order_by('pk')
        count = targets.count()

        if options['dry_run']:
            self.stdout.write(
                f'[dry-run] Would deactivate {count} non-staff customer account(s).'
            )
            for email in targets.values_list('email', flat=True)[:20]:
                self.stdout.write(f'  - {email}')
            if count > 20:
                self.stdout.write(f'  ... and {count - 20} more')
            return

        updated = targets.update(is_active=False)
        self.stdout.write(
            self.style.SUCCESS(f'Deactivated {updated} non-staff customer account(s).')
        )
