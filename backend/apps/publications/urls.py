from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import GenreList, LanguageList, WorkTypeList, WorkViewSet

router = SimpleRouter()
router.register("works", WorkViewSet, basename="works")
urlpatterns = [
    path("languages/", LanguageList.as_view()),
    path("genres/", GenreList.as_view()),
    path("work-types/", WorkTypeList.as_view()),
    *router.urls,
]
