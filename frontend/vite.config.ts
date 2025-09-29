import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import federation from '@originjs/vite-plugin-federation'

export default defineConfig({
  plugins: [
    react(),
    federation({
      name: 'devagent_shell',
      filename: 'remoteEntry.js',
      remotes: {
        auth: 'http://localhost:3000/assets/remoteEntry.js',
        dashboard: 'http://localhost:3002/assets/remoteEntry.js',
        chat: 'http://localhost:3003/assets/remoteEntry.js',
        editor: 'http://localhost:3004/assets/remoteEntry.js',
        preview: 'http://localhost:3005/assets/remoteEntry.js',
        sidebar: 'http://localhost:3006/assets/remoteEntry.js',
      },
      exposes: {},
      shared: {
        react: { singleton: true, eager: true, requiredVersion: '^18.3.1' },
        'react-dom': { singleton: true, eager: true, requiredVersion: '^18.3.1' },
        'react-router-dom': { singleton: true, eager: true, requiredVersion: '^6.26.1' },
        'zustand': { singleton: true, eager: true, requiredVersion: '^4.5.2' },
        'lucide-react': { singleton: true, eager: true, requiredVersion: '^0.441.0' },
        '@monaco-editor/react': { singleton: true, eager: true, requiredVersion: '^4.6.0' },
        'framer-motion': { singleton: true, eager: true, requiredVersion: '^11.2.13' },
        'react-hook-form': { singleton: true, eager: true, requiredVersion: '^7.51.5' },
        '@hookform/resolvers': { singleton: true, eager: true, requiredVersion: '^3.9.0' },
        'class-variance-authority': { singleton: true, eager: true, requiredVersion: '^0.7.0' },
        'clsx': { singleton: true, eager: true, requiredVersion: '^2.1.1' },
        'tailwind-merge': { singleton: true, eager: true, requiredVersion: '^2.3.0' },
        '@radix-ui/react-slot': { singleton: true, eager: true, requiredVersion: '^1.1.0' },
      },
    }),
  ],


  server: {
    host: true,
    port: 5173,
        strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8080',
        changeOrigin: true,
      }
    }
  },
  build: {
    target: 'esnext',
    cssCodeSplit: false,
  },
})
