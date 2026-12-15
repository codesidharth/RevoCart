# 🛒 RevoCart
## Omnichannel Electronics Marketplace & Repair Platform — v1.0 MVP

**Repository:** [https://github.com/codesidharth/RevoCart](https://github.com/codesidharth/RevoCart)

RevoCart is an omnichannel electronics marketplace and repair platform designed to bring together electronics shopping, product grading, resale, price estimation, negotiations, repair services, and secure transactions in one platform.

### Architecture Principles

- 100% free and open-source technology stack.
- No paid third-party APIs or recurring payment gateway fees in the planned architecture.
- Modular monorepo architecture.
- Secure authentication, OTP verification, JWT-based sessions, and KYC approval.
- Shared backend models and APIs to support independent team development.

**Technology Stack**

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, Tailwind CSS |
| Backend | Django, Django REST Framework |
| Additional Services | FastAPI |
| Database | PostgreSQL, PostGIS |
| Background Tasks | Celery, Redis |
| Search | OpenSearch |
| Maps | Leaflet, OpenStreetMap |
| AI / Local Models | Ollama |
| Development | Docker, Git, GitHub |

> **Current Development Status — Day-0 Skeleton**
>
> Module 1 backend foundations (`authentication`, `kyc`, `analytics`, and `config`) and the Frontend F1 foundation are available.
>
> - Frontend instructions: [`frontend/README.md`](frontend/README.md)
> - Repository and architecture lead: **Sidharth (@codesidharth)**
> - All team members must read Section 4 before writing code.

---

# 👥 1. Team Members & Module Ownership

RevoCart follows a single-repository (monorepo) development approach.

**Important:** Do not create separate repositories or duplicate shared models. Each developer must work inside their assigned folders and feature branches.

| Team Member | Role | Module Responsibilities | Feature Branch |
|---|---|---|---|
| **Sidharth** | Frontend F1 & Repository Lead | M1 — Authentication, KYC, Admin UI, Core Configuration | `feat/m1-*` |
| **Sangamesh** | Frontend F2 Developer | M2–M5 — Storefront, Home, Price Hub, Checkout, Resale, Maps, Repairs, Partner Portal | `feat/fe-*` |
| **Bhavesh** | Backend Developer | M3 — Product Catalog, 32-Point Grading, OpenSearch, Cart, Redis Locks, Returns | `feat/m3-*` |
| **Varun** | Backend Developer | M2 — Home Sections, Flash Sales, Coupons, Escrow Wallet, Referrals | `feat/m2-*` |
| **Sumit** | Backend Developer | M4 & M5 — P2P Resale, FastAPI Price Estimator, Negotiations, Repairs, PostGIS Stores | `feat/m4-*`, `feat/m5-*` |
| **Prajwal** | QA & Testing Lead | End-to-End Testing, API Verification, Bug Tracking, PR Sign-Off | `test/*` |

### Folder Ownership

| Developer | Owned Folders |
|---|---|
| Sidharth | `frontend/app/(auth)/`, `frontend/app/kyc/`, `frontend/app/admin/`, `backend/config/`, `backend/apps/authentication/`, `backend/apps/kyc/`, `backend/apps/analytics/` |
| Sangamesh | `frontend/app/(storefront)/`, `frontend/app/buy/`, `frontend/app/sell/`, `frontend/app/repair/`, `frontend/app/price/`, `frontend/components/maps/` |
| Bhavesh | `backend/apps/products/`, `backend/apps/orders/` |
| Varun | `backend/apps/offers/`, `backend/apps/wallet/` |
| Sumit | `backend/apps/negotiations/`, `backend/apps/repairs/`, `backend/fast_api/` |
| Prajwal | `backend/tests/`, `frontend/e2e/`, `docs/postman/` |

---

# 🚀 2. First-Time Local Setup

### Prerequisites

Install the following before starting:

- [Git](https://git-scm.com/downloads)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [Node.js](https://nodejs.org/) (for running the frontend locally)
- [Visual Studio Code](https://code.visualstudio.com/) (recommended)

Make sure Docker Desktop is running before executing Docker commands.

### Step 1: Clone the Repository

Open PowerShell:

```powershell
git clone https://github.com/codesidharth/RevoCart.git
cd RevoCart
```

### Step 2: Create Your Environment File

```powershell
copy .env.example .env
```

Open `.env` and configure the required local development values.

**Important:** Never commit your actual `.env` file or share passwords and secret keys.

### Step 3: Build and Start Docker Containers

```powershell
docker compose up -d --build
```

This starts the configured development services, including:

- PostgreSQL / PostGIS
- Redis
- Django Backend
- Celery
- Mailpit

### Step 4: Create a Local Admin Account

```powershell
docker compose exec backend python manage.py createsuperuser
```

Follow the prompts to create your local superuser account.

### Step 5: Check Docker Services

```powershell
docker compose ps
```

Make sure the required containers are running.

### Verify Your Setup

| Service | Local URL | Purpose |
|---|---|---|
| Frontend | `http://localhost:3000` | Next.js application |
| Backend API | `http://localhost:8000` | Django REST API |
| Django Admin | `http://localhost:8000/django-admin/` | Administration panel |
| Mailpit | `http://localhost:8025` | Local OTP and email inbox |

**Note:** The frontend may need to be started separately using the instructions in [`frontend/README.md`](frontend/README.md).

The API endpoint `/api/users/profile/` may return `HTTP 401` when you are not logged in. This is expected for an authenticated endpoint.

### Run Backend Tests

```powershell
docker compose exec backend python manage.py test apps
```

All existing and newly added tests should pass before submitting changes.

---

# 🧪 3. Module 1 API Testing Guide

Use Thunder Client in VS Code or Postman to test the authentication and KYC workflow.

**Base URL:** `http://localhost:8000`

### Step 1: Register a New User

**Endpoint**

```http
POST /api/auth/register/
```

**JSON Body**

```json
{
  "email": "user@example.com",
  "phone": "9876543210",
  "full_name": "Test User",
  "password": "StrongPassword123!"
}
```

After registration, open Mailpit:

`http://localhost:8025`

Copy the six-digit OTP from the received email.

### Step 2: Verify OTP

**Endpoint**

```http
POST /api/auth/verify-otp/
```

**JSON Body**

```json
{
  "email": "user@example.com",
  "otp": "123456"
}
```

Replace the example OTP with the actual code received in Mailpit.

### Step 3: Login and Get JWT Tokens

**Endpoint**

```http
POST /api/auth/token/
```

**JSON Body**

```json
{
  "email": "user@example.com",
  "password": "StrongPassword123!"
}
```

The API returns an access token and sets a refresh token in an HttpOnly cookie.

### Step 4: Authenticate Subsequent Requests

Add this HTTP header:

```http
Authorization: Bearer <access_token>
```

Use the access token for protected API requests.

### Step 5: Submit KYC

**Endpoint**

```http
POST /api/kyc/submit/
```

Use `multipart/form-data` with these fields:

| Field | Description |
|---|---|
| `document_type` | `PAN`, `AADHAAR`, `DRIVING_LICENSE`, or `VOTER_ID` |
| `document_number` | Identification document number |
| `document_file` | Image or PDF of the document |

This is a lightweight KYC flow without selfie or biometric verification.

### Step 6: Admin KYC Approval

**List Pending KYC Applications**

```http
GET /api/admin/kyc/queue/
```

**Approve or Reject a Submission**

```http
POST /api/admin/kyc/queue/
```

**JSON Body**

```json
{
  "kyc_id": "<kyc-uuid>",
  "action": "approve"
}
```

Only authorized administrators should perform these actions.

### Step 7: Export Admin Reports

**Endpoint**

```http
POST /api/admin/reports/export/
```

**JSON Body**

```json
{
  "report_type": "USERS"
}
```

Currently supported report types:

- `USERS`
- `KYC`
- `AUDIT`

**Check Export Status**

```http
GET /api/admin/reports/<id>/
```

### Step 8: Inspect Admin Audit Logs

```http
GET /api/admin/reports/audit-logs/
```

This endpoint allows authorized administrators to inspect recorded administrative actions.

---

# 📜 4. Mandatory Rules for Teammates

All developers must follow these rules to maintain consistency, security, and integration across the project.

## 4.1 Backend Development Rules

### Rule 1: Use the Shared User Model

Never create a separate `User` or `Profile` model.

Always reference the shared Django user model:

```python
from django.conf import settings
from django.db import models

user = models.ForeignKey(
    settings.AUTH_USER_MODEL,
    on_delete=models.CASCADE
)
```

### Rule 2: Enforce KYC on Protected Actions

Actions such as checkout, creating resale listings, booking repairs, and redeeming wallet funds must require approved KYC.

Use:

```python
from rest_framework.permissions import IsAuthenticated
from apps.kyc.permissions import IsKYCApproved

permission_classes = [IsAuthenticated, IsKYCApproved]
```

Unverified users should receive `HTTP 403` where the permission applies. The frontend should handle the response and display the KYC prompt.

### Rule 3: Protect Admin-Only Endpoints

Use the shared admin permission:

```python
from apps.authentication.permissions import IsStaffSuperuser

permission_classes = [IsStaffSuperuser]
```

Never expose administrative operations to ordinary users.

### Rule 4: Log Administrative State Changes

Use the shared audit logging utility:

```python
from apps.analytics.utils import log_admin_action
```

Record relevant administrative state changes for audit purposes.

### Rule 5: Follow URL Routing Standards

Each developer must create their own app-level `urls.py` inside their assigned application.

For example:

```text
backend/apps/products/urls.py
```

Send Sidharth the required `include()` line so it can be integrated into:

```text
backend/config/urls.py
```

Do not directly modify the central URL configuration without coordinating with the repository lead.

### Rule 6: Database Migration Ownership

Only the owner of an application should generate its migrations.

Example:

```powershell
docker compose exec backend python manage.py makemigrations products
```

Do not generate or modify migrations for another developer's application without coordination.

## 4.2 Frontend Development Rules

Sidharth and Sangamesh must follow these standards:

1. Use the shared Axios/Fetch API client.
2. Use automatic JWT Bearer token attachment.
3. Follow the shared `401` refresh interceptor implementation.
4. Handle `403` responses for pending KYC through the shared KYC submission prompt.
5. Reuse existing components and shared layouts instead of duplicating functionality.
6. Maintain consistent UI design and responsive layouts.

---

# 🌿 5. Git & GitHub Collaboration Workflow

RevoCart uses a three-level branch structure.

```text
main
  │
  └── develop
        │
        ├── feat/m1-authentication
        ├── feat/fe-storefront
        ├── feat/m2-offers
        ├── feat/m3-product-catalog
        ├── feat/m4-resale
        └── test/api-verification
```

| Branch | Purpose |
|---|---|
| `main` | Stable, tested version |
| `develop` | Shared integration branch |
| `feat/*` | Individual feature development |
| `test/*` | Testing and QA work |

### Step 1: Clone the Repository

Each teammate must clone the same repository:

```powershell
git clone https://github.com/codesidharth/RevoCart.git
cd RevoCart
```

### Step 2: Switch to Develop

```powershell
git checkout develop
git pull origin develop
```

### Step 3: Create Your Feature Branch

Example for Bhavesh:

```powershell
git checkout -b feat/m3-product-catalog
```

Use the feature branch assigned to your module.

If you already have that branch, switch to it instead:

```powershell
git checkout feat/m3-product-catalog
```

### Step 4: Work and Commit Your Changes

```powershell
git add .
git commit -m "feat(products): add product catalog foundation"
```

Use meaningful commit messages that describe your changes.

### Step 5: Push Your Feature Branch

```powershell
git push -u origin feat/m3-product-catalog
```

For later updates:

```powershell
git push
```

### Step 6: Create a Pull Request

1. Open the [RevoCart GitHub Repository](https://github.com/codesidharth/RevoCart).
2. Select **Pull requests**.
3. Click **New pull request**.
4. Set the base branch to `develop`.
5. Set the compare branch to your feature branch.
6. Add a clear title and description.
7. Request review from Sidharth and Prajwal.
8. Wait for review and approval before merging.

### Before Every Pull Request

- Pull the latest `develop` changes into your feature branch.
- Resolve merge conflicts locally.
- Run the backend test suite.
- Check that your changes do not break existing functionality.
- Keep changes limited to your assigned folders.
- Tag Sidharth for architecture/integration review and Prajwal for QA verification.

**Important Git Rules**

- Never push directly to `main`.
- Do not push feature work directly to `develop`.
- Do not commit `.env` files or secrets.
- Do not overwrite another developer's changes.
- Coordinate shared model, API, and migration changes.
- Merge feature branches into `develop` through Pull Requests.

---

# 📂 6. Project Folder Structure

The repository follows a modular monorepo architecture.

```text
RevoCart/
│
├── docker-compose.yml
├── .env.example
├── README.md
│
├── frontend/
│   ├── README.md
│   ├── app/
│   ├── components/
│   └── ...
│
├── backend/
│   │
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   │
│   ├── apps/
│   │   ├── authentication/   # Users, OTP, JWT — Sidharth
│   │   ├── kyc/               # KYC submissions and approvals — Sidharth
│   │   ├── analytics/         # Audit logs and CSV exports — Sidharth
│   │   ├── offers/            # Home sections, offers, referrals — Varun
│   │   ├── wallet/            # Escrow and wallet ledger — Varun
│   │   ├── products/          # Product catalog and grading — Bhavesh
│   │   ├── orders/            # Cart, checkout and returns — Bhavesh
│   │   ├── negotiations/      # Resale and negotiations — Sumit
│   │   └── repairs/           # Repair tickets and stores — Sumit
│   │
│   └── fast_api/              # Price estimator — Sumit
│
├── docs/
│   └── postman/               # API collections — Prajwal
│
└── tests/                     # Shared testing resources
```

Individual folders and applications may be added as development progresses.

---

# 📌 7. Known Gaps & Future Development

The following items are intentionally scheduled for later development stages.

| Area | Current Status | Planned Work |
|---|---|---|
| KYC File Encryption | Not implemented | AES-256 encryption at rest |
| Secure Media Serving | Development-only media serving | Admin-authenticated document access |
| OCR Helper | Placeholder task | Tesseract OCR integration in Sprint 2 |
| Saved Addresses | Not implemented | Integration with M3 checkout |
| OpenSearch | Not included in Day-0 Docker setup | Sprint 2 |
| Ollama & pgvector | Not included in Day-0 Docker setup | Sprint 4 |
| Sales CSV Export | Not yet implemented | Integration after Orders module |
| Commission CSV Export | Not yet implemented | Integration after Orders module |

### Security Considerations

- KYC documents must be encrypted before production deployment.
- Development media access must not be carried over to production.
- Administrative documents must only be accessible to authorized users.
- Never commit passwords, API keys, or production credentials.
- Review authentication and authorization before exposing new endpoints.

### Resolved API Specifications

The following endpoint conventions are standardized:

**Admin CSV Export**

```http
POST /api/admin/reports/export/
```

The following alias is also supported:

```http
POST /api/admin/reports/csv/
```

**Admin KYC Queue**

```http
GET  /api/admin/kyc/queue/
POST /api/admin/kyc/queue/
```

GET lists pending applications. POST handles approval or rejection.

---

# 🎯 8. Development Roadmap

The project will be developed incrementally through independent modules and shared integration.

- **M1 — Authentication & KYC:** User registration, OTP, JWT, KYC verification, Admin and audit logs.
- **M2 — Marketplace Home & Offers:** Home sections, flash sales, coupons, wallet and referrals.
- **M3 — Product Catalog & Orders:** Product grading, catalog search, cart, checkout, inventory locks and returns.
- **M4 — Resale & Negotiations:** Peer-to-peer listings, price estimation and negotiation workflows.
- **M5 — Repairs & Partner Network:** Repair booking, partner stores, maps and location-based services.
- **QA & Integration:** API testing, frontend testing, bug fixing and release verification.

---

# 🤝 9. Contribution Guidelines

We welcome structured contributions from all assigned team members.

Before contributing:

1. Read this README completely.
2. Understand your assigned module and folder ownership.
3. Pull the latest `develop` branch.
4. Create your own feature branch.
5. Follow the shared coding and security standards.
6. Test your changes before pushing.
7. Submit a Pull Request targeting `develop`.

For architectural changes, shared models, database changes, or cross-module dependencies, coordinate with Sidharth before implementation.

---

# 📬 10. Repository & Project Links

| Resource | Link |
|---|---|
| GitHub Repository | [RevoCart](https://github.com/codesidharth/RevoCart) |
| Frontend Setup Guide | [`frontend/README.md`](frontend/README.md) |
| GitHub Issues | [Report an Issue](https://github.com/codesidharth/RevoCart/issues) |
| Pull Requests | [Review Contributions](https://github.com/codesidharth/RevoCart/pulls) |

---

**RevoCart — One Platform. Multiple Possibilities.**

*Built collaboratively with an open-source-first approach.*