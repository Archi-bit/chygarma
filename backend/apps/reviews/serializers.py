from rest_framework import serializers

from apps.accounts.serializers import PublicUserSerializer
from apps.reviews.models import REVIEW_BODY_LIMIT, Review


class ReviewReplySerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)

    class Meta:
        model = Review
        fields = ("id", "work", "author", "parent", "body", "created_at", "updated_at")
        read_only_fields = fields


class ReviewSerializer(ReviewReplySerializer):
    replies = ReviewReplySerializer(many=True, read_only=True, source="public_replies")

    class Meta(ReviewReplySerializer.Meta):
        fields = (*ReviewReplySerializer.Meta.fields, "replies")
        read_only_fields = fields


class ReviewEditSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=REVIEW_BODY_LIMIT)


class ReviewCreateSerializer(ReviewEditSerializer):
    work = serializers.UUIDField()
    parent = serializers.IntegerField(required=False, allow_null=True, min_value=1)
