import React, { useState, useEffect, useRef } from 'react'
import Editor from '@monaco-editor/react'
import { useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels' // Assume installed
import { MessageCircle, File, Play, Users } from 'lucide-react'
import { useThemeStore } from '@/stores/themeStore'
import { cn } from './lib/utils'

interface File {
  id: string
  name: string
  content: string
  language: string
}

export const Editor = () => {
  const { id } = useParams<{ id: string }>()
  const [files, setFiles] = useState<File[]>([])
  const [currentFile, setCurrentFile] = useState<File | null>(null)
  const [code, setCode] = useState('')
  const [preview, setPreview] = useState('')
  const [chatMessages, setChatMessages] = useState<{ role: 'user' | 'assistant'; content: string }[]>([])
  const [ws, setWs] = useState<WebSocket | null>(null)
  const editorRef = useRef<any>(null)
  const { theme } = useThemeStore()

  useEffect(() => {
    if (id) {
      fetchProject(id)
      initWebSocket()
    }
    return () => {
      if (ws) ws.close()
    }
  }, [id])

  const fetchProject = async (projectId: string) => {
    try {
      const response = await fetch(`/api/projects/${projectId}`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
      })
      if (response.ok) {
        const data = await response.json()
        setFiles(data.files || [])
        setCurrentFile(data.files?.[0] || null)
        setCode(data.files?.[0]?.content || '')
      }
    } catch (error) {
      console.error('Error fetching project:', error)
    }
  }

  const initWebSocket = () => {
    const websocket = new WebSocket('ws://localhost:8080/ws/collab?project=' + id)
    websocket.onopen = () => console.log('WebSocket connected for collab')
    websocket.onmessage = (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'code_update') {
        setCode(data.content)
        if (editorRef.current) editorRef.current.setValue(data.content)
      } else if (data.type === 'chat') {
        setChatMessages(prev => [...prev, { role: data.role, content: data.content }])
      }
    }
    websocket.onerror = (error) => console.error('WebSocket error:', error)
    setWs(websocket)
  }

  const handleEditorChange = (value: string | undefined) => {
    setCode(value || '')
    if (ws) {
      ws.send(JSON.stringify({ type: 'code_update', content: value || '', project: id }))
    }
  }

  const handleChatSend = (message: string) => {
    setChatMessages(prev => [...prev, { role: 'user', content: message }])
    fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token')}` },
      body: JSON.stringify({ prompt: message, context: code }),
    }).then(res => res.json()).then(data => {
      const response = data.response
      setChatMessages(prev => [...prev, { role: 'assistant', content: response }])
      if (ws) ws.send(JSON.stringify({ type: 'chat', role: 'assistant', content: response, project: id }))
    })
  }

  const handleFileSelect = (file: File) => {
    setCurrentFile(file)
    setCode(file.content)
  }

  const handlePreview = () => {
    // Stub preview, e.g., iframe for HTML/JS
    setPreview(code)
  }

  const monacoTheme = theme === 'dark' ? 'vs-dark' : 'vs-light'

  return (
    <PanelGroup direction="horizontal" className="h-full">
      {/* File Explorer Sidebar */}
      <Panel defaultSize={20} minSize={10}>
        <div className="w-full h-full bg-muted/40 p-4">
          <h3 className="font-semibold mb-4 flex items-center"><File className="mr-2 h-4 w-4" /> Files</h3>
          <ul className="space-y-2">
            {files.map(file => (
              <li key={file.id} className={cn('cursor-pointer p-2 rounded hover:bg-accent', currentFile?.id === file.id && 'bg-primary text-primary-foreground')} onClick={() => handleFileSelect(file)}>
                {file.name}
              </li>
            ))}
          </ul>
        </div>
      </Panel>
      <PanelResizeHandle className="w-1 bg-border" />
      {/* Main Editor */}
      <Panel defaultSize={60} minSize={30}>
        <div className="h-full flex flex-col">
          <div className="flex justify-between p-2 border-b">
            <span>{currentFile?.name || 'Untitled'}</span>
            <div className="space-x-2">
              <Button size="sm" variant="outline" onClick={handlePreview}><Play className="mr-1 h-3 w-3" /> Preview</Button>
              <Button size="sm" variant="outline"><Users className="mr-1 h-3 w-3" /> Collab</Button>
            </div>
          </div>
          <Editor
            height="100%"
            language={currentFile?.language || 'javascript'}
            value={code}
            onChange={handleEditorChange}
            onMount={(editor) => { editorRef.current = editor }}
            theme={monacoTheme}
            options={{ minimap: { enabled: false }, fontSize: 14 }}
          />
        </div>
      </Panel>
      <PanelResizeHandle className="w-1 bg-border" />
      {/* Chat Panel */}
      <Panel defaultSize={20} minSize={10}>
        <div className="w-full h-full bg-muted/40 p-4 flex flex-col">
          <h3 className="font-semibold mb-4 flex items-center"><MessageCircle className="mr-2 h-4 w-4" /> Chat</h3>
          <div className="flex-1 overflow-y-auto space-y-2 mb-4">
            {chatMessages.map((msg, idx) => (
              <div key={idx} className={cn('p-2 rounded', msg.role === 'user' ? 'bg-primary text-primary-foreground ml-auto' : 'bg-secondary')}>
                {msg.content}
              </div>
            ))}
          </div>
          <div className="flex space-x-2">
            <Input placeholder="Ask AI..." onKeyPress={(e) => e.key === 'Enter' && handleChatSend(e.currentTarget.value)} />
            <Button size="sm" onClick={() => handleChatSend('')}>Send</Button>
          </div>
        </div>
      </Panel>
      {/* Bottom Preview - but since horizontal, perhaps use vertical for preview */}
    </PanelGroup>
  )
}
