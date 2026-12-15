from django.contrib import admin

from .models import UserKYC


@admin.register(UserKYC)
class UserKYCAdmin(admin.ModelAdmin):
    list_display = ("user", "document_type", "document_number_masked", "status", "created_at")
    list_filter = ("status", "document_type")
