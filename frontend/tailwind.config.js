/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { DEFAULT: "#1e2a4a", dark: "#16203a" },
        accent: { DEFAULT: "#2563eb", light: "#eff6ff" },
      },
    },
  },
  plugins: [],
};
