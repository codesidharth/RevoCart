import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, phone, password=None, **extra):
        if not email:
            raise ValueError("Email is required")
        if not phone:
            raise ValueError("Phone is required")
        user = self.model(email=self.normalize_email(email), phone=phone, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, phone, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", User.Role.ADMIN)
        return self.create_user(email, phone, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """
    THE one user model for all of RevoCart (Rule 1).
    Other apps must use:  settings.AUTH_USER_MODEL  in ForeignKey(...)
    """

    class Role(models.TextChoices):
        BUYER = "BUYER", "Buyer"
        SELLER = "SELLER", "Seller"
        STORE_PARTNER = "STORE_PARTNER", "Store partner"
        ADMIN = "ADMIN", "Admin"

    class View(models.TextChoices):
        BUYER = "BUYER", "Buyer"
        SELLER = "SELLER", "Seller"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=255, unique=True)
    phone = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.BUYER)
    # The Buyer/Seller header toggle. Same account, two "views".
    active_view = models.CharField(max_length=10, choices=View.choices, default=View.BUYER)

    # is_active stays False until the email OTP is verified.
    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["phone", "full_name"]

    def __str__(self):
        return self.email

    @property
    def kyc_status(self):
        """
        'NOT_SUBMITTED' | 'PENDING' | 'APPROVED' | 'REJECTED'
        Reads the reverse relation from apps.kyc (UserKYC.user, related_name="kyc"),
        so this app never has to import kyc (no circular imports).
        """
        kyc = getattr(self, "kyc", None)
        return kyc.status if kyc else "NOT_SUBMITTED"

    @property
    def is_kyc_approved(self):
        return self.kyc_status == "APPROVED"
