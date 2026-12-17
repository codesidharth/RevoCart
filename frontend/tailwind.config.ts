import type { Config } from "tailwindcss";

/**
 * RevoCart design system.
 * New technical-editorial tokens + legacy compatibility tokens.
 */
const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./hooks/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0a0a0b",
          900: "#0f0f11",
          800: "#151518",
          700: "#1d1d21",
          600: "#2a2a2f",
        },
        bone: {
          50: "#f6f3ec",
          100: "#ebe7df",
          300: "#b9b5ab",
          500: "#8d8b85",
          700: "#5d5c58",
        },
        volt: {
          DEFAULT: "#d4ff3a",
          dim: "#a9cc2e",
          ink: "#0a0a0b",
        },
        signal: {
          warn: "#ffb020",
          bad: "#ff6a55",
          good: "#7be0a0",
        },

        // Legacy compatibility tokens
        brand: {
          50: "#f1ecff",
          100: "#e2d8ff",
          300: "#b29bff",
          400: "#9575ff",
          500: "#7c55f7",
          600: "#6a3de8",
          700: "#5a2fcc",
        },
        accent: {
          cyan: "#22d3ee",
          pink: "#f472b6",
          lime: "#a3e635",
        },
      },
      fontFamily: {
        sans: ["var(--font-geist-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
        display: ['"Instrument Serif"', "Georgia", "serif"],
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
      borderColor: {
        DEFAULT: "rgba(255,255,255,0.08)",
      },
      letterSpacing: {
        label: "0.14em",
      },
      keyframes: {
        float: {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-12px)" },
        },
        shimmer: {
          "100%": { transform: "translateX(100%)" },
        },
        "gradient-pan": {
          "0%,100%": { backgroundPosition: "0% 50%" },
          "50%": { backgroundPosition: "100% 50%" },
        },
        shake: {
          "0%,100%": { transform: "translateX(0)" },
          "20%": { transform: "translateX(-6px)" },
          "40%": { transform: "translateX(6px)" },
          "60%": { transform: "translateX(-4px)" },
          "80%": { transform: "translateX(3px)" },
        },
        blink: {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0.2" },
        },
        marquee: {
          "0%": { transform: "translateX(0)" },
          "100%": { transform: "translateX(-50%)" },
        },
      },
      animation: {
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 1.8s infinite",
        "gradient-pan": "gradient-pan 8s ease infinite",
        shake: "shake 0.45s ease-in-out",
        blink: "blink 1.4s ease-in-out infinite",
        marquee: "marquee 40s linear infinite",
      },
    },
  },
  plugins: [],
};

export default config;
