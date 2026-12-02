import { defineConfig } from "vitest/config"
import react from "@vitejs/plugin-react"

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./tests/setup.ts",
    css: true,
    coverage: {
      provider: "v8",
      reportsDirectory: "reports/frontend-coverage",
      include: ["src/**/*.{ts,tsx}"],
      reporter: ["text", "cobertura", "json-summary", "html"]
    }
  }
})
