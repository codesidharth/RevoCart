import type { Config } from "tailwindcss";

/**
 * RevoCart design tokens (owned by Sidharth - F1).
 * Dark-first premium look: deep ink background, violet -> cyan accent, glass surfaces.
 * Sangamesh: use these tokens (bg-ink-900, text-brand-400, shadow-glow ...) instead of raw hex colours.
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./hooks/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#05050a",
          900: "#0a0a14",
          800: "#11111f",
          700: "#1a1a2e",
          600: "#26263d",
        },
        brand: {
          50: "#f1ecff",
          100: "#e2d8ff",
          300: "#b29bff",
          400: "#9575ff",
          500: "#7c55f7",
          600: "#6a3de8",
          700: "#5a2fcc",
        },
        accent: { cyan: "#22d3ee", pink: "#f472b6", lime: "#a3e635" },
      },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      backgroundImage: {
        "brand-gradient": "linear-gradient(135deg, #7c55f7 0%, #22d3ee 100%)",
        "radial-fade": "radial-gradient(ellipse at top, rgba(124,85,247,0.25), transparent 60%)",
      },
      boxShadow: {
        glow: "0 0 40px -8px rgba(124,85,247,0.55)",
        "glow-cyan": "0 0 40px -8px rgba(34,211,238,0.45)",
        glass: "0 8px 32px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.06)",
      },
      keyframes: {
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-12px)" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        "gradient-pan": { "0%,100%": { backgroundPosition: "0% 50%" }, "50%": { backgroundPosition: "100% 50%" } },
      },
      animation: {
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 1.8s infinite",
        "gradient-pan": "gradient-pan 8s ease infinite",
      },
    },
  },
  plugins: [],
};

export default config;
