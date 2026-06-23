import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { resolve } from 'path'
import { readFileSync } from 'fs'

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  // Load .env file from project root directly
  const projectRoot = resolve(__dirname, '..')
  let apiPort = '8080'
  let pathPrefix = ''
  
  try {
    const envPath = resolve(projectRoot, '.env')
    const envContent = readFileSync(envPath, 'utf-8')
    // Simple .env parser
    envContent.split('\n').forEach((line) => {
      const trimmed = line.trim()
      if (!trimmed || trimmed.startsWith('#')) return
      const [key, ...valueParts] = trimmed.split('=')
      const value = valueParts.join('=').trim()
      if (key === 'API_PORT') apiPort = value
      if (key === 'APP_PATH_PREFIX') pathPrefix = value
    })
  } catch (e) {
    console.warn('Could not read .env file, using defaults')
  }

  return {
    base: mode === 'production' && pathPrefix ? `${pathPrefix}/` : '/',
    plugins: [react()],
    server: {
      proxy: {
        '/api': {
          target: `http://localhost:${apiPort}`,
          changeOrigin: true,
          rewrite: (path) => {
            // In dev mode, prepend the pathPrefix to API calls so they reach the backend
            // Example: /api/v1/auth/login → /kef/api/v1/auth/login
            return pathPrefix ? `${pathPrefix}${path}` : path;
          },
        },
      },
    },
  }
})
