from django.contrib.admin import AdminSite
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from .rate_limit import client_address, consume_attempts


class ChygarmaAdminSite(AdminSite):
    site_header = "Chygarma"

    @method_decorator(csrf_protect)
    def login(self, request, extra_context=None):
        if request.method == "POST":
            username = request.POST.get("username", "").lower()[:40]
            if not consume_attempts((f"admin:ip:{client_address(request)}", 20),
                                    (f"admin:user:{username}", 10)):
                return HttpResponse("Too many login attempts.", status=429)
        return super().login(request, extra_context)


