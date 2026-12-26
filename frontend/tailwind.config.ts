import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./hooks/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        kb: {
          bg: "#F7FAF7",
          card: "#FFFFFF",
          emerald: "#087A50",
          "emerald-hover": "#066643",
          forest: "#164B35",
          mint: "#E8F5ED",
          gold: "#C7A45B",
          champagne: "#F5EBD3",
          text: "#192B20",
          muted: "#718078",
          border: "#E5EDE7",
          success: "#168B55",
          wicket: "#D9534F",
        },
      },
      fontFamily: {
        display: ["var(--font-jakarta)", "var(--font-inter)", "system-ui", "sans-serif"],
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(22, 75, 53, 0.04), 0 10px 28px -18px rgba(22, 75, 53, 0.14)",
        "card-hover": "0 4px 10px rgba(22, 75, 53, 0.06), 0 18px 34px -18px rgba(22, 75, 53, 0.18)",
        hero: "0 20px 50px -20px rgba(22, 75, 53, 0.42)",
        float: "0 14px 34px -10px rgba(8, 122, 80, 0.35)",
      },
      keyframes: {
        "live-pulse": {
          "0%, 100%": { opacity: "1", transform: "scale(1)" },
          "50%": { opacity: "0.45", transform: "scale(0.84)" },
        },
        "float-ball": {
          "0%, 100%": { transform: "translateY(0px) rotate(0deg)" },
          "50%": { transform: "translateY(-8px) rotate(8deg)" },
        },
      },
      animation: {
        "live-pulse": "live-pulse 1.9s ease-in-out infinite",
        "float-ball": "float-ball 7s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
