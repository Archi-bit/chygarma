import ipaddress
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import AuthAttempt


def client_address(request):
    # The loopback-bound local proxy replaces X-Real-IP. Ignore this header for direct runs.
    from django.conf import settings

    remote = request.META.get("REMOTE_ADDR", "")
    if settings.TRUST_LOCAL_PROXY:
        remote = request.META.get("HTTP_X_REAL_IP", remote)
    try:
        return str(ipaddress.ip_address(remote))
    except ValueError:
        return "unknown"


@transaction.atomic
def consume_attempts(*rules):
    now = timezone.now()
    window = timedelta(hours=1)
    for raw_key, limit in sorted(rules):
        key = salted_hmac("chygarma.auth.rate", raw_key, algorithm="sha256").hexdigest()
        attempt, _ = AuthAttempt.objects.select_for_update().get_or_create(
            key=key, defaults={"window_start": now}
        )
        if now - attempt.window_start >= window:
            attempt.window_start = now
            attempt.count = 0
        if attempt.count >= limit:
            return False
        attempt.count += 1
        attempt.save(update_fields=["window_start", "count"])
    return True
