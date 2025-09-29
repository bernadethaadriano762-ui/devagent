import React, { useState, useEffect, useRef } from 'react'
import Editor from '@monaco-editor/react'
import { useParams, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels'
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
  const navigate = useNavigate()
  const [files, setFiles] = useState<File[]>([])
  const [currentFile, setCurrentFile] = useState<File | null>(null)
  const [code, setCode] = useState('')
  const [chatMessages, setChatMessages] = useState<{ role: 'user' | 'assistant'; content: string }[]>([])
  const [ws, setWs] = useState<WebSocket | null>(null)
  const [chatInput, setChatInput] = useState('')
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
        if (data.files && data.files.length > 0) {
          setCurrentFile(data.files[0])
          setCode(data.files[0].content)
        }
      }
    } catch (error) {
      console.error('Error fetching project:', error)
      navigate('/dashboard')
    }
  }

  const initWebSocket = () => {
    const websocket = new WebSocket(`ws://localhost:8080/ws/collab?project=${id}`)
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
    const newCode = value || ''
    setCode(newCode)
    if (ws) {
      ws.send(JSON.stringify({ type: 'code_update', content: newCode, project: id }))
    }
  }

  const handleChatSend = () => {
    if (!chatInput.trim()) return
    const message = chatInput
    setChatMessages(prev => [...prev, { role: 'user', content: message }])
    setChatInput('')
    fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token')}` },
      body: JSON.stringify({ prompt: message, context: code }),
    }).then(res => res.json()).then(data => {
      const response = data.response || 'No response'
      setChatMessages(prev => [...prev, { role: 'assistant', content: response }])
      if (ws) ws.send(JSON.stringify({ type: 'chat', role: 'assistant', content: response, project: id }))
    }).catch(error => console.error('Generate error:', error))
  }

  const handleFileSelect = (file: File) => {
    setCurrentFile(file)
    setCode(file.content)
  }

  const monacoTheme = theme === 'dark' ? 'vs-dark' : 'light'

  return (
    <div className="h-full flex flex-col">
      <PanelGroup direction="horizontal" className="h-full flex-1">
        {/* File Explorer */}
        <Panel defaultSize={20} minSize={10} className="max-h-full">
          <div className="w-full h-full bg-muted/40 p-4 overflow-y-auto">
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
        {/* Main Editor Area - Split vertically for editor and preview */}
        <Panel defaultSize={60} minSize={30} className="flex flex-col">
          <div className="flex-1 flex flex-col">
            <div className="flex justify-between p-2 border-b bg-background">
              <span className="font-medium">{currentFile?.name || 'Untitled'}</span>
              <div className="space-x-2">
                <Button size="sm" variant="outline"><Users className="mr-1 h-3 w-3" /> Collab</Button>
              </div>
            </div>
            <div className="flex-1">
              <Editor
                height="100%"
                language={currentFile?.language || 'javascript'}
                value={code}
                onChange={handleEditorChange}
                onMount={(editor) => { editorRef.current = editor }}
                theme={monacoTheme}
                options={{ minimap: { enabled: false }, fontSize: 14, wordWrap: 'on' }}
              />
            </div>
          </div>
          {/* Preview Panel - Vertical split */}
          <PanelResizeHandle className="h-1 bg-border" />
          <Panel defaultSize={30} minSize={10}>
            <div className="h-full bg-muted/40 p-4">
              <h3 className="font-semibold mb-4 flex items-center"><Play className="mr-2 h-4 w-4" /> Preview</h3>
              <iframe srcDoc={code} className="w-full h-full border rounded" title="Preview" />
            </div>
          </Panel>
        </Panel>
        <PanelResizeHandle className="w-1 bg-border" />
        {/* Chat Panel */}
        <Panel defaultSize={20} minSize={10}>
          <div className="w-full h-full bg-muted/40 flex flex-col">
            <div className="p-4 border-b">
              <h3 className="font-semibold flex items-center"><MessageCircle className="mr-2 h-4 w-4" /> AI Chat</h3>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-2">
              {chatMessages.map((msg, idx) => (
                <div key={idx} className={cn('p-2 rounded-lg max-w-xs', msg.role === 'user' ? 'bg-primary text-primary-foreground ml-auto' : 'bg-secondary text-secondary-foreground')}>
                  <p>{msg.content}</p>
                </div>
              ))}
            </div>
            <div className="p-4 border-t">
              <div className="flex space-x-2">
                <Input 
                  value={chatInput} 
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleChatSend()}
                  placeholder="Ask the AI..." 
                />
                <Button size="sm" onClick={handleChatSend}>Send</Button>
              </div>
            </div>
          </div>
        </Panel>
      </PanelGroup>
    </div>
  )
}
