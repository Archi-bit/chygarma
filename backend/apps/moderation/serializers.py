from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.moderation.models import REPORT_REASON_LIMIT, Report
from apps.publications.models import Work
from apps.reviews.models import Review


class ReportSerializer(serializers.ModelSerializer):
    work = serializers.PrimaryKeyRelatedField(
        queryset=Work.objects.filter(
            status=Work.Status.PUBLISHED, author__is_active=True
        ),
        pk_field=serializers.UUIDField(),
        required=False, allow_null=True,
    )
    review = serializers.PrimaryKeyRelatedField(
        queryset=Review.objects.visible(), required=False, allow_null=True,
    )
    profile = serializers.SlugRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        slug_field="username", required=False, allow_null=True,
    )
    reason = serializers.CharField(max_length=REPORT_REASON_LIMIT)

    class Meta:
        model = Report
        fields = ("id", "kind", "work", "review", "profile", "reason", "status", "created_at")
        read_only_fields = ("id", "status", "created_at")
        validators = []

    def validate(self, attrs):
        kind = attrs["kind"]
        target = "work" if kind == Report.Kind.COPYRIGHT else kind
        supplied = {field for field in ("work", "review", "profile")
                    if attrs.get(field) is not None}
        if supplied != {target}:
            raise serializers.ValidationError({target: "Specify only the matching target."})
        return attrs

    def create(self, validated_data):
        reason = validated_data.pop("reason")
        report, created = Report.objects.get_or_create(
            **validated_data, status=Report.Status.PENDING, defaults={"reason": reason}
        )
        if not created:
            raise serializers.ValidationError(
                {"kind": "You already have an open report for this target."}
            )
        return report
