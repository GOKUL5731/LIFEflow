import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#18211f",
        mist: "#eef4f1",
        trust: "#2f6f73",
        action: "#8a5a2b",
        signal: "#d9e8d5"
      }
    }
  },
  plugins: []
};

export default config;

