from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .home import get_home_layout


class HomeLayoutView(APIView):
    """
    GET /api/home/layout/  -> all 9 homepage sections (public, Redis-cached for 60 s).
    """

    permission_classes = [AllowAny]
    # No authentication at all on public endpoints: if the frontend sends an EXPIRED token,
    # JWT authentication would answer 401 even though the page is public. Skipping it avoids that.
    authentication_classes = []

    def get(self, request):
        return Response(get_home_layout(request))
