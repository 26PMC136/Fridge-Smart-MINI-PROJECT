# Python 3.14 + Django 5.0 compatibility patch for template context copying
try:
    from django.template import context as django_context

    def _fixed_base_context_copy(self):
        duplicate = self.__class__.__new__(self.__class__)
        duplicate.__dict__.update(self.__dict__)
        duplicate.dicts = self.dicts[:]
        return duplicate

    django_context.BaseContext.__copy__ = _fixed_base_context_copy
except Exception:
    pass
