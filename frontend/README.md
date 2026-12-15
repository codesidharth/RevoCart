# RevoCart Frontend (Next.js 14 App Router + Tailwind + Three.js)

F1 (Sidharth) owns the shell, auth, KYC, profile and /admin. F2 (Sangamesh) owns storefront, resale, maps, repairs and /partner.

## Run it (Windows PowerShell)

```powershell
cd frontend
copy .env.example .env.local
npm install
npm run dev        # http://localhost:3000  (backend must be up on :8000)
```

Checks before every PR: `npm run lint` and `npm run typecheck` and `npm run build`.

## Stack

| Need | Library |
|---|---|
| Framework | Next.js 14 (App Router), React 18, TypeScript (strict) |
| Styling | Tailwind CSS 3 + design tokens in `tailwind.config.ts` |
| 3D | three, @react-three/fiber, @react-three/drei |
| Animation | framer-motion |
| HTTP | axios (ONE shared client: `lib/api.ts`) |
| State | zustand (`hooks/useAuth.ts`) |
| Forms | react-hook-form + zod |
| UI helpers | lucide-react icons, sonner toasts, clsx + tailwind-merge (`cn()`) |
| Font | Geist (bundled, no network needed) |

Still to add when needed (owner: Sangamesh): `leaflet` + `react-leaflet` for StoreMap.tsx.

## Shared building blocks (everyone: use these, don't reinvent)

- `import { api } from "@/lib/api"` - JWT header, auto refresh, KYC popup on 403.
- `import { useAuth } from "@/hooks/useAuth"` - `user`, `status`, `requireKYC(cb)`.
  Example: `<Button onClick={() => requireKYC(() => router.push("/checkout"))}>Buy now</Button>`
- `import type { Product, WalletSummary, ... } from "@/lib/types"` - agreed JSON shapes. Build with mock JSON first.
- `components/ui/*` (Button, Input, Modal, Card, Badge, Skeleton) - the design system.
- `components/three/Scene3D` - 3D background: `<Scene3D variant="hero" className="absolute inset-0 -z-10" />`.
- Design rules: dark theme, `glass` / `glass-strong` surfaces, `text-gradient`, brand colours `brand-*`, `ink-*`.
  Always keep `focus-ring` on interactive elements and respect `prefers-reduced-motion`.

## Notes for Sangamesh

- `app/page.tsx` is a PLACEHOLDER from Sidharth so the app builds. Overwrite it entirely.
- Navbar links `/buy /sell /repair /price` return 404 until you push those route skeletons.
- Anything you add under `components/ui` or `components/three` should go through Sidharth (shared files).
