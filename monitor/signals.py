from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Record


@receiver(post_delete, sender=Record)
def delete_photo(instance, **kwargs):
    """Remove the picture with its record, however the record was deleted."""
    if instance.photo:
        storage, name = instance.photo.storage, instance.photo.name
        transaction.on_commit(lambda: storage.delete(name))
