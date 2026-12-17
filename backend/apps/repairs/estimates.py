from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RepairTicket


# Indicative MVP ranges: minimum INR, maximum INR, minimum days, maximum days.
ESTIMATE_RANGES = {
    "SCREEN": (1500, 6000, 1, 3),
    "BATTERY": (800, 3000, 1, 2),
    "WATER_DAMAGE": (1000, 5000, 2, 5),
    "MOTHERBOARD": (2000, 10000, 3, 7),
    "AUDIO": (500, 2500, 1, 3),
}


class RepairEstimateQuerySerializer(serializers.Serializer):
    issue = serializers.ChoiceField(
        choices=RepairTicket._meta.get_field("issue").choices,
    )


class RepairEstimateView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        serializer = RepairEstimateQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        issue = serializer.validated_data["issue"]

        amount_min, amount_max, days_min, days_max = ESTIMATE_RANGES[issue]

        return Response(
            {
                "issue": issue,
                "currency": "INR",
                "amount_min": amount_min,
                "amount_max": amount_max,
                "turnaround_days_min": days_min,
                "turnaround_days_max": days_max,
                "indicative": True,
            }
        )
