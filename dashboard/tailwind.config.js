export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "var(--bg)",
        stage: "var(--stage)",
        panel: "var(--panel)",
        surface: "var(--surface)",
        primary: "var(--primary)",
        highlight: "var(--accent)",
        foreground: "var(--fg)",
        muted: "var(--muted)",
      },
      boxShadow: { "blue-glow": "var(--blue-glow)" },
    },
  },
  plugins: [],
};
