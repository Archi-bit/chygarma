from django.contrib.auth import get_user_model
from django.db.models import Case, F, Q, When
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.publications.models import Work

from .models import TranslationNotification
from .reviewers import review_filter, reviewers_for

Event = TranslationNotification.Event
REVIEW_EVENTS = (Event.REQUEST, Event.APPLY, Event.SUBMIT, Event.CANCEL)


def notify(request, event, actor, *, translation=None):
    if event in REVIEW_EVENTS:
        recipients = reviewers_for(request.work)
    elif event in Event.values:
        participants = Q(pk=translation.translator_id)
        if event == Event.APPROVE:
            participants |= Q(pk__in=request.votes.values("user_id"))
        recipients = get_user_model().objects.filter(participants)
    else:
        return

    recipients = recipients.filter(is_active=True).exclude(pk=actor.pk)
    TranslationNotification.objects.bulk_create([
        TranslationNotification(
            recipient_id=user_id, actor=actor, event=event, request=request, translation=translation
        )
        for user_id in recipients.values_list("pk", flat=True).distinct()
    ])


class NotificationSerializer(serializers.ModelSerializer):
    work = serializers.UUIDField(source="request.work_id")
    work_title = serializers.CharField(source="request.work.current_version.title")
    translation = serializers.UUIDField(source="private_translation_id", allow_null=True)

    class Meta:
        model = TranslationNotification
        fields = ["id", "event", "work_title", "work", "request", "translation", "read", "created_at"]


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer
    queryset = TranslationNotification.objects.none()
    lookup_value_regex = "[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return self.queryset
        reviewing = Q(event__in=REVIEW_EVENTS) & review_filter(user)
        translating = Q(translation__translator=user)
        published = Q(
            event=Event.APPROVE,
            translation__published_version__isnull=False,
            translation__permission__isnull=False,
            translation__permission__revoked_at__isnull=True,
        )
        return (
            TranslationNotification.objects.filter(
                reviewing | translating | published,
                Q(translation__isnull=True) | Q(translation__translator__is_active=True),
                recipient=user,
                recipient__is_active=True,
                actor__is_active=True,
                request__work__status=Work.Status.PUBLISHED,
                request__work__author__is_active=True,
            )
            .select_related("request__work__current_version")
            .defer("request__work__current_version__text")
            .annotate(private_translation_id=Case(
                When(reviewing | translating, then=F("translation_id")),
            ))
        )

    @extend_schema(request=None, responses={200: NotificationSerializer})
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        if not notification.read:
            notification.read = True
            notification.save(update_fields=["read"])
        return Response(self.get_serializer(notification).data)
