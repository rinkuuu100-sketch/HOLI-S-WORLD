/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ivory: "#F7F6F2",
        porcelain: "#FFFFFF",
        stoneRule: "#E2DFD7",
        ink: "#141518",
        obsidian: "#0D1117",
        panel: "#141923",
        card: "#1B2230",
        holiSaffron: "#E97817",
        holiMagenta: "#E1306C",
        holiCyan: "#0D9488",
        holiIndigo: "#4F46E5",
        holiEmerald: "#059669",
        holiAmber: "#D97706",
        holiCrimson: "#DC2626",
      },
      fontFamily: {
        sans: ["'Plus Jakarta Sans'", "'Noto Sans Devanagari'", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono'", "'Cascadia Code'", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
