def gallery_profile(request):
    """Expose the singleton gallery profile to every template."""
    from .models import GalleryProfile

    try:
        return {'gallery_profile': GalleryProfile.load()}
    except Exception:
        # Never break public rendering if the database is unavailable.
        return {'gallery_profile': None}
