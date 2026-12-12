from django.db import transaction

from system_audit.utils import log_audit


class ArtworkActionError(Exception):
    pass


def _locked(artwork):
    from .models import Artwork
    return Artwork.objects.select_for_update().get(pk=artwork.pk)


def publish_painting(*, artwork, actor=None, request=None):
    with transaction.atomic():
        art = _locked(artwork)
        if art.publication == 'published':
            raise ArtworkActionError('This painting is already published.')
        art.publication = 'published'
        art.save(update_fields=['publication', 'updated_at'])
        log_audit(
            request=request, user=actor, action='painting_published', instance=art,
            changed_field='publication', old_value='', new_value='published',
            object_repr=f'Painting {art.reference_code} - {art.title}',
        )
    return art


def unpublish_painting(*, artwork, actor=None, request=None):
    with transaction.atomic():
        art = _locked(artwork)
        if art.availability in ('reserved', 'sold'):
            raise ArtworkActionError(
                'A reserved or sold painting cannot be unpublished.'
            )
        if art.publication == 'draft':
            raise ArtworkActionError('This painting is already a draft.')
        old = art.publication
        art.publication = 'draft'
        art.save(update_fields=['publication', 'updated_at'])
        log_audit(
            request=request, user=actor, action='painting_unpublished', instance=art,
            changed_field='publication', old_value=old, new_value='draft',
            object_repr=f'Painting {art.reference_code} - {art.title}',
        )
    return art


def archive_painting(*, artwork, actor=None, request=None):
    with transaction.atomic():
        art = _locked(artwork)
        if art.availability == 'reserved':
            raise ArtworkActionError('A reserved painting cannot be archived.')
        if art.publication == 'archived':
            raise ArtworkActionError('This painting is already archived.')
        old = art.publication
        art.publication = 'archived'
        art.save(update_fields=['publication', 'updated_at'])
        log_audit(
            request=request, user=actor, action='painting_archived', instance=art,
            changed_field='publication', old_value=old, new_value='archived',
            object_repr=f'Painting {art.reference_code} - {art.title}',
        )
    return art
