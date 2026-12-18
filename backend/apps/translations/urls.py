from rest_framework.routers import SimpleRouter

from .notifications import NotificationViewSet
from .views import TranslationRequestViewSet, TranslationViewSet

router = SimpleRouter()
router.register("translation-notifications", NotificationViewSet, basename="translation-notification")
router.register("translation-requests", TranslationRequestViewSet, basename="translation-request")
router.register("translations", TranslationViewSet, basename="translation")
urlpatterns = router.urls
