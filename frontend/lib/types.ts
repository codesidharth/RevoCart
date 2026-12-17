/**
 * SHARED API CONTRACT TYPES (Rule 5) - owned by Sidharth.
 * Backend devs: if your JSON differs from these, tell Sidharth BEFORE changing the response.
 * Sangamesh: build screens against these types with mock JSON while endpoints are in progress.
 */

// ---------- Identity (Module 1 - live) ----------
export type KycStatus = "NOT_SUBMITTED" | "PENDING" | "APPROVED" | "REJECTED";
export type KycDocType = "AADHAAR" | "PAN" | "DRIVING_LICENSE" | "VOTER_ID";
export type UserRole = "BUYER" | "SELLER" | "STORE_PARTNER" | "ADMIN";
export type ActiveView = "BUYER" | "SELLER";

export interface User {
  id: string;
  email: string;
  phone: string;
  full_name: string;
  role: UserRole;
  active_view: ActiveView;
  kyc_status: KycStatus;
  is_staff: boolean;
  is_superuser: boolean;
  date_joined: string;
}

export interface KycStatusResponse {
  status: KycStatus;
  document_type?: KycDocType;
  document_number_masked?: string;
  rejection_reason?: string;
  created_at?: string;
}

export interface AdminKycItem {
  id: string;
  user_email: string;
  user_name: string;
  document_type: KycDocType;
  document_number_masked: string;
  document_url: string;
  ocr_extracted_data: Record<string, unknown>;
  status: KycStatus;
  rejection_reason: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: string;
  created_at: string;
  actor: string | null;
  action: string;
  target_type: string;
  target_id: string;
  diff: Record<string, unknown>;
  ip_address: string | null;
}

export interface ReportExport {
  id: string;
  report_type: "USERS" | "KYC" | "AUDIT";
  status: "QUEUED" | "DONE" | "FAILED";
  download_url: string | null;
  error: string;
}

// ---------- Wallet (Module 2 - Varun; draft contract) ----------
export interface WalletSummary {
  cleared_balance: number;
  pending_escrow: number;
  transactions: Array<{
    id: string;
    kind: "CASHBACK" | "REFERRAL" | "RESALE_PAYOUT" | "REFUND" | "REDEEM";
    amount: number;
    status: "PENDING" | "CLEARED";
    created_at: string;
  }>;
}

// ---------- Catalog (Module 3 - Bhavesh; draft contract) ----------
export type DeviceCondition = "NEW" | "REFURBISHED" | "USED";
export type CosmeticGrade = "LIKE_NEW" | "EXCELLENT" | "GOOD" | "NOT_APPLICABLE";

export interface Product {
  id: string;
  title: string;
  brand: string;
  category: string;
  condition: DeviceCondition;
  grade: CosmeticGrade;
  price: number;
  mrp: number;
  warranty_months: number;
  images: string[];
  nearby_store_pickup?: { store_name: string; distance_km: number } | null;
}

// ---------- Stores (Module 5 - Sumit; draft contract) ----------
export interface Store {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  distance_km?: number;
  verified: boolean;
}

// ---------- Generic ----------
export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiErrorBody {
  detail?: string;
  code?: string;
  [field: string]: unknown;
}
