import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#0b0e13", 900: "#10141b", 800: "#161b24", 700: "#1e2530", 600: "#2a3342" },
        slate2: { 300: "#c7cfdb", 500: "#5b6b82" },
      },
      fontFamily: {
        display: ["var(--font-display)", "ui-sans-serif", "system-ui", "sans-serif"],
        body: ["var(--font-body)", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      keyframes: {
        pop: {
          "0%": { opacity: "0", transform: "translate(-50%, -8px) scale(0.96)" },
          "100%": { opacity: "1", transform: "translate(-50%, 0) scale(1)" },
        },
        slidein: {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        pop: "pop 220ms ease-out both",
        slidein: "slidein 180ms ease-out both",
      },
    },
  },
  plugins: [],
};

export default config;
