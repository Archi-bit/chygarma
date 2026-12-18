from django.contrib.admin.apps import AdminConfig


class ChygarmaAdminConfig(AdminConfig):
    default_site = "apps.accounts.admin_site.ChygarmaAdminSite"
