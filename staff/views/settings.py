from django.contrib import messages
from django.shortcuts import redirect, render

from gallery.models import GalleryProfile
from system_audit.utils import log_audit
from staff.decorators import staff_required
from staff.forms import GallerySettingsForm


@staff_required
def gallery_settings(request):
    if request.method == 'POST':
        from django.db import transaction
        with transaction.atomic():
            profile = GalleryProfile.objects.select_for_update().get(pk=1)
            form = GallerySettingsForm(request.POST, request.FILES, instance=profile)
            if form.is_valid():
                profile = form.save()
                log_audit(request=request, user=request.user, action='settings_changed',
                          instance=profile, changed_field='profile',
                          new_value=', '.join(form.changed_data)[:500],
                          object_repr='Gallery settings updated')
                messages.success(request, 'Gallery settings saved.')
                return redirect('staff:gallery_settings')
    else:
        profile = GalleryProfile.load()
        form = GallerySettingsForm(instance=profile)
    return render(request, 'staff/settings.html', {'form': form, 'profile': profile})
