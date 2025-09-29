import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import federation from '@originjs/vite-plugin-federation'

export default defineConfig({
  plugins: [
    react(),
    federation({
      name: 'devagent_chat',
      filename: 'remoteEntry.js',
      exposes: {
        './Chat': './src/Chat.tsx',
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
    host: true,
    port: 3003,
  },
  build: {
    target: 'esnext',
    cssCodeSplit: false,
  },
})
