"""Database router that keeps the Ajira app on its own database.

WalimuShare TZ and MwalimuConnect (Ajira) live in one Django project but in two
independent databases. The app's models always read from and write to the
``ajira`` alias, while the rest of the project keeps using ``default``.
"""

AJIRA_APP_LABEL = "ajira"
AJIRA_DB_ALIAS = "ajira"


class AjiraRouter:
    def _is_ajira(self, model):
        return model._meta.app_label == AJIRA_APP_LABEL

    def db_for_read(self, model, **hints):
        if self._is_ajira(model):
            return AJIRA_DB_ALIAS
        return None

    def db_for_write(self, model, **hints):
        if self._is_ajira(model):
            return AJIRA_DB_ALIAS
        return None

    def allow_relation(self, obj1, obj2, **hints):
        labels = {obj1._meta.app_label, obj2._meta.app_label}
        if AJIRA_APP_LABEL in labels:
            return labels == {AJIRA_APP_LABEL}
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == AJIRA_APP_LABEL:
            return db == AJIRA_DB_ALIAS
        if db == AJIRA_DB_ALIAS:
            return False
        return None
