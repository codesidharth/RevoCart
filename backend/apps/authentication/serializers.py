from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("email", "phone", "full_name", "password")

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        # Inactive until OTP is verified (see views.VerifyOTPView)
        return User.objects.create_user(is_active=False, **validated_data)


class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(min_length=6, max_length=6)


class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ProfileSerializer(serializers.ModelSerializer):
    kyc_status = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id", "email", "phone", "full_name", "role", "active_view",
            "kyc_status", "is_staff", "is_superuser", "date_joined",
        )
        read_only_fields = ("id", "email", "role", "kyc_status", "is_staff", "is_superuser", "date_joined")

    def validate_active_view(self, value):
        # Only KYC-approved users may switch to the Seller view.
        user = self.instance
        if value == User.View.SELLER and not user.is_kyc_approved:
            raise serializers.ValidationError("Complete KYC to switch to the Seller view.")
        return value
