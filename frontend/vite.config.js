
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import federation from '@originjs/vite-plugin-federation'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [
    react(),
    federation({
      name: 'devagent-host',
      filename: 'remoteEntry.js',
      remotes: {
        'sidebar-remote': 'http://localhost:3002/assets/remoteEntry.js',
      },
      exposes: {},
      shared: {
        react: { singleton: true, eager: true, requiredVersion: '^18.3.1' },
        'react-dom': { singleton: true, eager: true, requiredVersion: '^18.3.1' },
      },
    }),
  ],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, '')
      }
    }
  },
  build: {
    target: 'esnext',
    cssCodeSplit: false,
  },
})
