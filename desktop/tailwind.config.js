/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: "#0B0D14",
        panel: "#121622",
        card: "#171C2B",
        holiSaffron: "#FF7A18",
        holiMagenta: "#EC4899",
        holiCyan: "#06B6D4",
        holiEmerald: "#10B981",
        holiViolet: "#8B5CF6",
      },
      fontFamily: {
        sans: ["'Segoe UI Variable'", "'Segoe UI'", "'Noto Sans Devanagari'", "Inter", "system-ui", "sans-serif"],
        mono: ["'Cascadia Code'", "'Consolas'", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
