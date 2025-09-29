# DevAgent Frontend

A state-of-the-art AI-powered development environment built with React, Vite, and Module Federation microfrontends.

## Features
- Microfrontend architecture (host + remotes for auth, dashboard, chat, editor, preview, sidebar)
- Monaco Editor with real-time collaboration via WebSockets
- AI Chat integration with streaming responses
- Responsive design with Tailwind CSS and shadcn/ui
- Theme support (light/dark) with Zustand
- Protected routes with JWT auth
- Landing page and full navigation (dashboard, projects, templates, settings, help, share)

## Setup
1. Install dependencies: `npm install --legacy-peer-deps`
2. Start remotes (in separate terminals):
   - cd remotes/auth && npm run dev (port 3001)
   - cd remotes/dashboard && npm run dev (port 3002)
   - cd remotes/chat && npm run dev (port 3003)
   - cd remotes/editor && npm run dev (port 3004)
   - cd remotes/preview && npm run dev (port 3005)
   - cd remotes/sidebar && npm run dev (port 3006)
3. Start host: `npm run dev` (port 5173)
4. Backend: Ensure gateway at localhost:8080 (auth, generate, files, ws/collab)

## Structure
- **Host**: App.tsx (routing, lazy remotes, AuthProvider, Layout)
- **Remotes**: Stub to full components (e.g., Editor with Monaco + WS, Chat with streaming)
- **Shared**: React, Router, Zustand, Monaco, shadcn/ui via federation singleton

## Backend Integration
- /api proxy to localhost:8080
- Auth: JWT in localStorage
- Generate: POST /api/generate {prompt, context}
- Files/Projects: GET/POST /api/files, /api/projects
- WS: ws://localhost:8080/ws/collab?project=id

## Testing
- Run dev servers
- Test federation: Visit http://localhost:5173
- Auth: /login -> dashboard
- Editor: /app/projects/:id (mock data)
- Responsive: Mobile menu, collapsible sidebar

Built with ❤️ using OpenHands.
