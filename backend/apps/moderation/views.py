from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle

from apps.moderation.serializers import ReportSerializer


class ReportCreateView(generics.CreateAPIView):
    serializer_class = ReportSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = "report_write"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)
