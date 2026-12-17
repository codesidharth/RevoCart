from django.db.models import Q
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from apps.kyc.permissions import IsKYCApproved

from . import services
from .models import Listing, Negotiation
from .serializers import BidSerializer, ListingSerializer, NegotiationSerializer

VERIFIED = [IsAuthenticated, IsKYCApproved]


class ListingList(generics.ListAPIView):
    serializer_class = ListingSerializer
    queryset = Listing.objects.filter(status="ACTIVE")


class ListingCreate(generics.CreateAPIView):
    serializer_class = ListingSerializer
    permission_classes = VERIFIED

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)


class ListingDetail(generics.RetrieveAPIView):
    serializer_class = ListingSerializer
    queryset = Listing.objects.exclude(status="DELISTED")


class ListingDelist(APIView):
    permission_classes = VERIFIED

    def post(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk, seller=request.user, status="ACTIVE")
        listing.status = "DELISTED"
        listing.save(update_fields=["status"])
        return Response(ListingSerializer(listing).data)


class MyNegotiations(generics.ListAPIView):
    serializer_class = NegotiationSerializer
    permission_classes = VERIFIED

    def get_queryset(self):
        user = self.request.user
        qs = Negotiation.objects.filter(Q(buyer=user) | Q(listing__seller=user))
        services.expire_old(qs)
        return qs.prefetch_related("offers")


class NegotiationDetail(MyNegotiations, generics.RetrieveAPIView):
    def get(self, request, *args, **kwargs):
        return self.retrieve(request, *args, **kwargs)


class Bid(APIView):
    permission_classes = VERIFIED

    def post(self, request):
        data = BidSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        n = services.place_bid(request.user, **data.validated_data)
        return Response(NegotiationSerializer(n).data, status=201)


class Respond(APIView):
    permission_classes = VERIFIED
    accept = True

    def post(self, request, pk):
        n = services.respond(request.user, pk, self.accept)
        return Response(NegotiationSerializer(n).data)
