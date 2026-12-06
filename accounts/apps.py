from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _create_default_groups(sender, **kwargs):
    from .permissions import ensure_role_groups
    ensure_role_groups()


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        post_migrate.connect(_create_default_groups, sender=self)
