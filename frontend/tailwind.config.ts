import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "var(--bg, #0a0a0a)",
          warm: "var(--bg-warm, #0b0a09)",
          cool: "var(--bg-cool, #08090c)",
        },
        panel: "var(--panel, #0d0d0e)",
        line: "var(--line, rgba(255, 255, 255, 0.09))",
        line2: "var(--line2, rgba(255, 255, 255, 0.18))",
        text: "var(--text, #f5f5f3)",
        muted: "var(--muted, #9a9a95)",
        dim: "var(--dim, #55554f)",
        accent: {
          DEFAULT: "var(--accent, #e8821a)",
          alpha: "var(--accent-a, rgba(232, 130, 26, 0.14))",
          glow: "rgba(232, 130, 26, 0.45)",
        },
        soc: {
          blue: "var(--blue, #5b8def)",
          green: "var(--green, #3fb68b)",
          warn: "var(--warn, #f2a33a)",
          red: "var(--red, #e5484d)",
        },
      },
      fontFamily: {
        display: ["'Inter Tight'", "'Inter'", "system-ui", "-apple-system", "sans-serif"],
        body: ["'Inter'", "system-ui", "-apple-system", "sans-serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      spacing: {
        nav: "var(--nav-h, 52px)",
        pad: "var(--pad, clamp(20px, 2.6vw, 40px))",
      },
      transitionTimingFunction: {
        snappy: "var(--ease, cubic-bezier(0.16, 1, 0.3, 1))",
        io: "var(--ease-io, cubic-bezier(0.65, 0, 0.35, 1))",
      },
      boxShadow: {
        amber: "0 14px 34px -12px rgba(232, 130, 26, 0.7)",
        "amber-sm": "0 8px 24px -10px rgba(232, 130, 26, 0.6)",
        radar: "0 0 0 9px rgba(232, 130, 26, 0)",
      },
      borderRadius: {
        none: "0px",
        sm: "1px",
        DEFAULT: "2px",
        md: "2px",
        lg: "4px",
        full: "9999px",
      },
    },
  },
  plugins: [],
};

export default config;
