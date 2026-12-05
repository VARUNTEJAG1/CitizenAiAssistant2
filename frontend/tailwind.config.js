export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1B2A41", paper: "#F5F7F6", line: "#D9E0DE",
        river: { DEFAULT: "#0E6B6B", dark: "#0A5252", soft: "#E3F1F0" },
        sand: { bg: "#FFF3D1", text: "#6B4A00", line: "#E8CE85" },
        brick: "#B3392F", leaf: "#2F7D4F",
      },
      fontFamily: { sans: ['"Noto Sans"', '"Noto Sans Telugu"', "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
