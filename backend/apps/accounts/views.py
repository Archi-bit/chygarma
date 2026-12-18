from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, status
from rest_framework.exceptions import AuthenticationFailed, Throttled, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .rate_limit import client_address, consume_attempts
from .serializers import (
    AccountSerializer, CsrfSerializer, LoginSerializer, ProfileUpdateSerializer,
    AuthorDetailSerializer, PublicUserSerializer, RegistrationSerializer,
)


class CsrfView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=CsrfSerializer)
    def get(self, request):
        response = Response({"csrf_token": get_token(request)})
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RegistrationSerializer, responses={201: AccountSerializer})
    def post(self, request):
        if not consume_attempts((f"register:ip:{client_address(request)}", 16)):
            raise Throttled(wait=3600)
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
        except IntegrityError as exc:
            raise ValidationError({"detail": "This username or email is already in use."}) from exc
        login(request, user)
        return Response(AccountSerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses=AccountSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data["username"].lower()
        if not consume_attempts((f"login:ip:{client_address(request)}", 30), (f"login:user:{username}", 12)):
            raise Throttled(wait=3600)
        user = authenticate(request, username=username, password=serializer.validated_data["password"])
        if user is None:
            raise AuthenticationFailed("Invalid username or password.")
        login(request, user)
        return Response(AccountSerializer(user).data)


class LogoutView(APIView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountView(APIView):
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    @extend_schema(responses=AccountSerializer)
    def get(self, request):
        return Response(AccountSerializer(request.user).data)

    @extend_schema(request=ProfileUpdateSerializer, responses=AccountSerializer)
    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            previous = user.avatar
            serializer.instance = user
            user = serializer.save()
            if "avatar" in serializer.validated_data and previous and previous.name != user.avatar.name:
                transaction.on_commit(lambda: previous.storage.delete(previous.name), robust=True)
        return Response(AccountSerializer(user).data)


class AuthorList(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicUserSerializer
    queryset = User.objects.filter(is_active=True, works__status="published").distinct().order_by("username")
    filter_backends = [filters.SearchFilter]
    search_fields = ["username", "display_name"]


class AuthorDetail(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = AuthorDetailSerializer
    queryset = User.objects.filter(is_active=True)
    lookup_field = "username"


class AvatarView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={(200, "image/jpeg"): OpenApiTypes.BINARY})
    def get(self, request, username):
        user = get_object_or_404(User.objects.filter(is_active=True).exclude(avatar=""), username=username)
        try:
            uploaded = user.avatar.open("rb")
        except FileNotFoundError as exc:
            raise Http404 from exc
        response = FileResponse(uploaded, content_type="image/jpeg")
        response["Content-Disposition"] = 'inline; filename="avatar.jpg"'
        response["Cache-Control"] = "no-store"
        return response
