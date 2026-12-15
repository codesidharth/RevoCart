from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .otp import generate_and_send_otp, verify_otp
from .serializers import (
    ProfileSerializer,
    RegisterSerializer,
    ResendOTPSerializer,
    VerifyOTPSerializer,
)

User = get_user_model()


def _set_refresh_cookie(response, refresh_token: str):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME,
        refresh_token,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        samesite="Strict",
        secure=settings.REFRESH_COOKIE_SECURE,
        path=settings.REFRESH_COOKIE_PATH,
    )


class AuthThrottledView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"  # each subclass sets its own scope so limits are per-endpoint
    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request):
        # Makes DRF answer wrong-password/invalid-token errors with 401 (not 403).
        return "Bearer"


class RegisterView(AuthThrottledView):
    """POST /api/auth/register/  -> creates inactive user + emails 6-digit OTP."""
    throttle_scope = "auth_register"

    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        generate_and_send_otp(user)
        return Response(
            {"detail": "Registered. Check your email for the 6-digit OTP.", "email": user.email},
            status=status.HTTP_201_CREATED,
        )


class VerifyOTPView(AuthThrottledView):
    """POST /api/auth/verify-otp/  {email, otp} -> activates the account."""
    throttle_scope = "auth_verify"

    def post(self, request):
        ser = VerifyOTPSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=ser.validated_data["email"]).first()
        if not user or not verify_otp(user, ser.validated_data["otp"]):
            return Response({"detail": "Invalid or expired OTP."}, status=status.HTTP_400_BAD_REQUEST)
        user.is_active = True
        user.save(update_fields=["is_active", "updated_at"])
        return Response({"detail": "Account verified. You can log in now."})


class ResendOTPView(AuthThrottledView):
    """POST /api/auth/resend-otp/  {email}"""
    throttle_scope = "auth_resend"

    def post(self, request):
        ser = ResendOTPSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=ser.validated_data["email"], is_active=False).first()
        if user:  # same answer either way, so attackers can't discover emails
            generate_and_send_otp(user)
        return Response({"detail": "If the account exists and is unverified, a new OTP was sent."})


class LoginView(AuthThrottledView):
    """POST /api/auth/token/ -> access token in JSON, refresh token in HttpOnly cookie."""
    throttle_scope = "auth_login"

    def post(self, request):
        ser = TokenObtainPairSerializer(data=request.data)
        try:
            ser.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])
        data = ser.validated_data
        response = Response({"access": data["access"], "user": ProfileSerializer(ser.user).data})
        _set_refresh_cookie(response, data["refresh"])
        return response


class RefreshView(AuthThrottledView):
    """POST /api/auth/token/refresh/ -> reads refresh cookie, rotates it, returns new access."""
    throttle_scope = "auth_refresh"

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if not raw:
            return Response({"detail": "No refresh cookie."}, status=status.HTTP_401_UNAUTHORIZED)
        from rest_framework_simplejwt.serializers import TokenRefreshSerializer

        ser = TokenRefreshSerializer(data={"refresh": raw})
        try:
            ser.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])
        response = Response({"access": ser.validated_data["access"]})
        if "refresh" in ser.validated_data:  # rotated
            _set_refresh_cookie(response, ser.validated_data["refresh"])
        return response


class LogoutView(APIView):
    """POST /api/auth/logout/ -> blacklists refresh token and clears the cookie."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        response = Response({"detail": "Logged out."})
        response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH)
        return response


class ProfileView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/users/profile/"""

    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user
