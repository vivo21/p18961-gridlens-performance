import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['__verifier__/**/*.test.tsx'],
    setupFiles: ['__verifier__/setup.ts'],
    restoreMocks: true,
    testTimeout: 20000,
  },
})
