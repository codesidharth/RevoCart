# RevoCart - Day-0 Skeleton (Module 1 backend + Frontend F1)

Frontend instructions: see `frontend/README.md`.

Owner: Sidharth. Everyone else: read "Rules for teammates" below.

## 1. First-time setup (Windows, Docker Desktop running)

Open PowerShell inside this folder:

```powershell
copy .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py createsuperuser
```

Then open:
- API root checks: http://localhost:8000/api/users/profile/ (401 until you log in - that is correct)
- Django dev admin: http://localhost:8000/django-admin/
- Mailpit (all OTP emails land here): http://localhost:8025

Run the tests:

```powershell
docker compose exec backend python manage.py test apps
```

## 2. Try the flow (ThunderClient / Postman)

1. `POST /api/auth/register/` `{ "email", "phone", "full_name", "password" }` -> OTP email appears in Mailpit
2. `POST /api/auth/verify-otp/` `{ "email", "otp" }`
3. `POST /api/auth/token/` `{ "email", "password" }` -> `access` in JSON, `refresh_token` HttpOnly cookie
4. Send `Authorization: Bearer <access>` on later calls
5. `POST /api/kyc/submit/` (multipart: `document_type`, `document_number`, `document_file`)
6. As superuser: `GET /api/admin/kyc/queue/`, then `POST /api/admin/kyc/queue/` `{ "kyc_id", "action": "approve" }`
7. `POST /api/admin/reports/export/` `{ "report_type": "USERS" }` then `GET /api/admin/reports/<id>/`
8. `GET /api/admin/reports/audit-logs/`

## 3. Rules for teammates (backend)

- Foreign keys to users: `settings.AUTH_USER_MODEL` (never create your own User/Profile).
- Protect a view for verified users only:

```python
from rest_framework.permissions import IsAuthenticated
from apps.kyc.permissions import IsKYCApproved

permission_classes = [IsAuthenticated, IsKYCApproved]
```

  Unverified users get HTTP 403 - the frontend then shows the KYC modal.
- Admin-only views: `from apps.authentication.permissions import IsStaffSuperuser`
- Log every admin action: `from apps.analytics.utils import log_admin_action`
- Your app already exists as an empty folder in `backend/apps/`. Add your routes by sending Sidharth the `include()` line for `backend/config/urls.py`.
- Only the owner of an app runs `makemigrations` for it.

## 4. Known gaps (deliberate, tracked for later sprints)

- KYC files are not yet AES-256 encrypted at rest (spec Section 8), and `/media/` is served openly in DEBUG only. Before production, serve KYC documents through an admin-only view.
- OCR (`apps/kyc/tasks.py`) is a placeholder; pytesseract comes later.
- Saved addresses on the profile are not built (not listed in the M1 contract).
- OpenSearch and Ollama are not in docker-compose yet (Sprint 2 / 4) to keep laptops fast.
- Sales/commission CSV reports need Bhavesh's orders app; USERS, KYC and AUDIT exports work now.
- Spec conflicts resolved: reports route is `/api/admin/reports/export/` (alias `/csv/` also works); KYC queue is GET + POST on one route.
