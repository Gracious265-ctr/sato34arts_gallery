# Generated manually for Phase 1: normalize reference codes then enforce SAT-XXXX format.

import re
from django.db import migrations, models

SAT_RE = re.compile(r'^SAT-\d{4,}$')


def normalize_reference_codes(apps, schema_editor):
    Artwork = apps.get_model('artworks', 'Artwork')
    used = set()
    # First pass: keep valid unique codes
    for art in Artwork.objects.all().order_by('id'):
        code = (art.reference_code or '').strip().upper()
        if SAT_RE.match(code) and code not in used:
            used.add(code)

    def next_code():
        n = 0
        for code in used:
            if code.startswith('SAT-'):
                try:
                    n = max(n, int(code.split('-')[-1]))
                except Exception:
                    pass
        while True:
            n += 1
            candidate = f"SAT-{n:04d}"
            if candidate not in used:
                used.add(candidate)
                return candidate

    for art in Artwork.objects.all().order_by('id'):
        original = art.reference_code or ''
        code = original.strip().upper()
        if SAT_RE.match(code) and code not in {a.reference_code for a in []}:
            # if this exact normalized value is already reserved by another row in used-set logic,
            # we need to detect duplicates; handle below
            pass
        # Determine if needs change
        needs_change = False
        if not SAT_RE.match(code):
            needs_change = True
        else:
            # duplicate normalized code?
            # Count how many with this normalized code appear before/including? we'll assign sequentially.
            pass
        # Simpler: assign normalized if unique valid and different; else new code.
    # Second pass with explicit duplicate handling
    seen = set()
    for art in Artwork.objects.all().order_by('id'):
        code = (art.reference_code or '').strip().upper()
        if SAT_RE.match(code) and code not in seen:
            # normalize formatting/case only
            seen.add(code)
            if art.reference_code != code:
                art.reference_code = code
                art.save(update_fields=['reference_code'])
        else:
            new_code = next_code()
            seen.add(new_code)
            art.reference_code = new_code
            art.save(update_fields=['reference_code'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('artworks', '0005_add_resized_image_fields'),
    ]

    operations = [
        migrations.RunPython(normalize_reference_codes, noop),
        migrations.AddConstraint(
            model_name='artwork',
            constraint=models.CheckConstraint(
                condition=models.Q(reference_code__regex=r'^SAT-\d{4,}$'),
                name='artworks_reference_code_sat_format',
            ),
        ),
    ]
