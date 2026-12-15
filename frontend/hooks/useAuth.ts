"use client";

/**
 * Global auth state (owned by Sidharth).  Usage anywhere in a client component:
 *
 *   const { user, status, requireKYC, switchView } = useAuth();
 *
 *   // Gate an action behind KYC (spec: "just-in-time KYC"):
 *   <button onClick={() => requireKYC(() => router.push("/checkout"))}>Buy now</button>
 *
 * requireKYC(cb): if the user is KYC-approved, runs cb(); if not logged in -> /login;
 * otherwise opens the KYC modal (and remembers cb, running it right after approval is detected).
 */
import { create } from "zustand";

import { api, getErrorMessage, registerApiHandlers, tokenStore } from "@/lib/api";
import type { ActiveView, KycStatus, User } from "@/lib/types";

type Status = "loading" | "authenticated" | "anonymous";

interface AuthState {
  user: User | null;
  status: Status;
  kycModalOpen: boolean;
  pendingAction: (() => void) | null;

  init: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (input: { email: string; phone: string; full_name: string; password: string }) => Promise<void>;
  verifyOtp: (email: string, otp: string) => Promise<void>;
  resendOtp: (email: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<User | null>;
  switchView: (view: ActiveView) => Promise<void>;
  openKycModal: () => void;
  closeKycModal: () => void;
  requireKYC: (action?: () => void) => boolean;
}

let initStarted = false;

export const useAuth = create<AuthState>((set, get) => ({
  user: null,
  status: "loading",
  kycModalOpen: false,
  pendingAction: null,

  // Called once when the app loads: try to restore the session from the refresh cookie.
  init: async () => {
    if (initStarted) return;
    initStarted = true;
    try {
      const { data } = await api.post<{ access: string }>("/api/auth/token/refresh/");
      tokenStore.set(data.access);
      const profile = await api.get<User>("/api/users/profile/");
      set({ user: profile.data, status: "authenticated" });
    } catch {
      tokenStore.set(null);
      set({ user: null, status: "anonymous" });
    }
  },

  login: async (email, password) => {
    const { data } = await api.post<{ access: string; user: User }>("/api/auth/token/", { email, password });
    tokenStore.set(data.access);
    set({ user: data.user, status: "authenticated" });
  },

  register: async (input) => {
    await api.post("/api/auth/register/", input);
  },

  verifyOtp: async (email, otp) => {
    await api.post("/api/auth/verify-otp/", { email, otp });
  },

  resendOtp: async (email) => {
    await api.post("/api/auth/resend-otp/", { email });
  },

  logout: async () => {
    try {
      await api.post("/api/auth/logout/");
    } finally {
      tokenStore.set(null);
      set({ user: null, status: "anonymous", pendingAction: null, kycModalOpen: false });
    }
  },

  refreshUser: async () => {
    try {
      const { data } = await api.get<User>("/api/users/profile/");
      set({ user: data });
      return data;
    } catch {
      return null;
    }
  },

  switchView: async (view) => {
    try {
      const { data } = await api.patch<User>("/api/users/profile/", { active_view: view });
      set({ user: data });
    } catch (err) {
      // e.g. "Complete KYC to switch to the Seller view." -> open the KYC modal instead of failing silently
      if (view === "SELLER" && get().user?.kyc_status !== "APPROVED") get().openKycModal();
      throw new Error(getErrorMessage(err));
    }
  },

  openKycModal: () => set({ kycModalOpen: true }),
  closeKycModal: () => set({ kycModalOpen: false }),

  requireKYC: (action) => {
    const { user, status } = get();
    if (status !== "authenticated" || !user) {
      if (typeof window !== "undefined") window.location.href = "/login";
      return false;
    }
    if (user.kyc_status === "APPROVED") {
      action?.();
      return true;
    }
    set({ kycModalOpen: true, pendingAction: action ?? null });
    return false;
  },
}));

// Let the Axios client talk to the store without importing it (no circular import).
registerApiHandlers({
  onSessionExpired: () => {
    tokenStore.set(null);
    useAuth.setState({ user: null, status: "anonymous" });
  },
  onKycRequired: () => useAuth.setState({ kycModalOpen: true }),
});

export const isKycApproved = (s: KycStatus | undefined) => s === "APPROVED";
