import io
from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.urls import reverse
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework import serializers

from apps.translations.reviewers import verified_translator

from .models import User


class PublicUserSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("username", "display_name", "bio", "avatar")

    def get_avatar(self, user) -> str | None:
        return reverse("user-avatar", kwargs={"username": user.username}) if user.avatar else None


class AuthorDetailSerializer(PublicUserSerializer):
    verified_translator = serializers.SerializerMethodField()

    class Meta(PublicUserSerializer.Meta):
        fields = (*PublicUserSerializer.Meta.fields, "verified_translator")

    def get_verified_translator(self, user) -> bool:
        return verified_translator(user)


class AccountSerializer(PublicUserSerializer):
    class Meta(PublicUserSerializer.Meta):
        fields = (*PublicUserSerializer.Meta.fields, "email")


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("username", "email", "display_name", "password")

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already in use.")
        return value.lower()

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email is already in use.")
        return value.lower()

    def validate(self, attrs):
        user = User(**{name: value for name, value in attrs.items() if name != "password"})
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=40)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class CsrfSerializer(serializers.Serializer):
    csrf_token = serializers.CharField()


class ProfileUpdateSerializer(serializers.ModelSerializer):
    avatar = serializers.FileField(required=False, allow_null=True)

    class Meta:
        model = User
        fields = ("display_name", "bio", "avatar")

    def validate_avatar(self, uploaded):
        if uploaded is None:
            return ""
        if uploaded.size > 2 * 1024 * 1024:
            raise serializers.ValidationError("Image must be at most 2 MB.")
        try:
            with Image.open(uploaded) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"} or image.width * image.height > 12_000_000:
                    raise serializers.ValidationError("Use a JPEG, PNG or WebP image up to 12 megapixels.")
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((512, 512))
                buffer = io.BytesIO()
                image.save(buffer, "JPEG", quality=85)
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError) as exc:
            raise serializers.ValidationError("Invalid image.") from exc
        return ContentFile(buffer.getvalue(), name=f"{uuid4()}.jpg")
