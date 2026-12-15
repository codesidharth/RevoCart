"use client";

import { AnimatePresence, motion } from "framer-motion";
import { usePathname } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Toaster } from "sonner";

import { KycModal } from "@/components/kyc/KycModal";
import { useAuth } from "@/hooks/useAuth";

import { Footer } from "./Footer";
import { Navbar } from "./Navbar";

/**
 * Wraps EVERY page (mounted once in app/layout.tsx):
 * navbar, footer, page transition, global toasts, the KYC gatekeeper modal,
 * and the one-time session restore (init()).
 * Auth pages (/login, /register) hide the navbar/footer for a focused full-screen experience.
 */
const BARE_ROUTES = ["/login", "/register", "/verify-otp"];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const init = useAuth((s) => s.init);
  const bare = BARE_ROUTES.some((r) => pathname.startsWith(r));

  useEffect(() => {
    init();
  }, [init]);

  return (
    <>
      {!bare && <Navbar />}
      <AnimatePresence mode="wait">
        <motion.main
          key={pathname}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25, ease: "easeOut" }}
          className={bare ? "" : "min-h-screen pt-24"}
        >
          {children}
        </motion.main>
      </AnimatePresence>
      {!bare && <Footer />}
      <KycModal />
      <Toaster theme="dark" position="top-right" richColors closeButton />
    </>
  );
}
