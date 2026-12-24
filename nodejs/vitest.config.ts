import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: { "@": path.resolve(__dirname, "src") },
  },
  test: {
    include: ["test/**/*.test.ts"],
    // Placeholder values: the tests do not connect to a database or Firebase.
    env: {
      NODE_ENV: "test",
      DATABASE_URL: "postgresql://unused:unused@127.0.0.1:1/unused",
      JWT_SECRET: "test-jwt-secret",
      ADMIN_USERNAME: "test-admin",
      ADMIN_PASSWORD: "test-password",
      FIREBASE_API_KEY: "test",
      FIREBASE_AUTH_DOMAIN: "test",
      FIREBASE_PROJECT_ID: "test",
      FIREBASE_STORAGE_BUCKET: "test",
      FIREBASE_MESSAGING_SENDER_ID: "test",
      FIREBASE_APP_ID: "test",
    },
  },
});
