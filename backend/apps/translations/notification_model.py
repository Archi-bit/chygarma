import uuid

from django.conf import settings
from django.db import models


class TranslationNotification(models.Model):
    class Event(models.TextChoices):
        REQUEST = "request"
        APPLY = "apply"
        SUBMIT = "submit"
        CANCEL = "cancel"
        AUTHORIZE = "authorize"
        REJECT = "reject"
        REQUEST_CHANGES = "request_changes"
        APPROVE = "approve"
        REVOKE = "revoke"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    event = models.CharField(max_length=20, choices=Event.choices)
    request = models.ForeignKey("TranslationRequest", on_delete=models.CASCADE)
    translation = models.ForeignKey("Translation", on_delete=models.CASCADE, null=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["read", "-created_at", "-id"]
        indexes = [models.Index(fields=["recipient", "read", "-created_at", "-id"])]
