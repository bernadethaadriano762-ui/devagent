import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import federation from '@originjs/vite-plugin-federation'

export default defineConfig({
  plugins: [
    react(),
    federation({
      name: 'devagent_auth',
      filename: 'remoteEntry.js',
      exposes: {
        './Auth': './src/Auth.tsx',
      },
      shared: [
        'react',
        'react-dom',
        'react-router-dom',
        'zustand',
        'lucide-react',
        '@monaco-editor/react',
        'framer-motion',
        'react-hook-form',
        '@hookform/resolvers',
        'class-variance-authority',
        'clsx',
        'tailwind-merge',
        '@radix-ui/react-slot',
      ],
    }),
  ],
  server: {
    port: 3007,
    host: true,
    strictPort: true,
  },
  build: {
    target: 'esnext',
    cssCodeSplit: false,
  },
  resolve: {
    alias: {
      '@': '/src',
    },
  },
})
