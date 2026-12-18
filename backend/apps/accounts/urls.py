from django.urls import path

from .views import (
    AccountView, AuthorDetail, AuthorList, AvatarView, CsrfView, LoginView, LogoutView,
    RegisterView,
)

urlpatterns = [
    path("auth/csrf/", CsrfView.as_view()),
    path("auth/register/", RegisterView.as_view()),
    path("auth/login/", LoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("auth/me/", AccountView.as_view()),
    path("users/", AuthorList.as_view()),
    path("users/<str:username>/", AuthorDetail.as_view()),
    path("users/<str:username>/avatar/", AvatarView.as_view(), name="user-avatar"),
]
