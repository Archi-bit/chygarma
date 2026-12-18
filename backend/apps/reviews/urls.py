from rest_framework.routers import SimpleRouter

from apps.reviews.views import ReviewViewSet

router = SimpleRouter()
router.register("reviews", ReviewViewSet, basename="review")
urlpatterns = router.urls
