import re

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.pagination import CursorPagination
from rest_framework.permissions import IsAuthenticated

from apps.kyc.permissions import IsKYCApproved

from .models import Message, Negotiation


EMAIL_PATTERN = re.compile(
    r"[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)+",
    re.IGNORECASE,
)

INDIAN_MOBILE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?91[ .-]?|0[ .-]?)?[6-9](?:[ .-]?\d){9}(?!\w)"
)


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "sender", "body", "created_at"]
        read_only_fields = ["id", "sender", "created_at"]

    def validate_body(self, body):
        body = EMAIL_PATTERN.sub("[hidden]", body)
        return INDIAN_MOBILE_PATTERN.sub("[hidden]", body)


class MessagePagination(CursorPagination):
    page_size = 50
    ordering = "-id"


class NegotiationMessagesView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsKYCApproved]
    serializer_class = MessageSerializer
    pagination_class = MessagePagination

    def get_negotiation(self):
        user = self.request.user
        negotiations = Negotiation.objects.filter(
            Q(buyer=user) | Q(listing__seller=user)
        )
        return get_object_or_404(negotiations, pk=self.kwargs["pk"])

    def get_queryset(self):
        return self.get_negotiation().messages.all()

    def create(self, request, *args, **kwargs):
        self.negotiation = self.get_negotiation()
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(
            negotiation=self.negotiation,
            sender=self.request.user,
        )
