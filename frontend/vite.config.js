import process from 'node:process'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ command, mode }) => {
  if (command === 'build' && mode !== 'development') {
    const { VITE_API_URL } = loadEnv(mode, process.cwd(), 'VITE_')
    let url
    try {
      url = new URL(VITE_API_URL?.trim())
    } catch {
      throw new Error('Set VITE_API_URL to the HTTPS API origin before building for production.')
    }
    const local = ['localhost', '[::1]'].includes(url.hostname) || /^127\./.test(url.hostname)
    if (url.protocol !== 'https:' || local || url.username || url.password ||
        url.pathname !== '/' || url.search || url.hash) {
      throw new Error('VITE_API_URL must be an HTTPS API origin without credentials or a path.')
    }
  }
  return { plugins: [react()] }
})
