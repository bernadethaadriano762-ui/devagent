import React, { useState, useEffect } from 'react'
import { useLocation, Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels'
import { LayoutDashboard, Folder, FileText, MessageCircle, Settings, BookOpen, Palette, Share2, ChevronDown, ChevronRight } from 'lucide-react'
import { useThemeStore } from '@/stores/themeStore'
import { cn } from './lib/utils'

interface FileNode {
  id: string
  name: string
  type: 'folder' | 'file'
  children?: FileNode[]
  path: string
  expanded?: boolean
}

export const Sidebar = () => {
  const location = useLocation()
  const { theme } = useThemeStore()
  const [files, setFiles] = useState<FileNode[]>([])
  const [activeTab, setActiveTab] = useState<'nav' | 'files'>('nav')
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set())

  useEffect(() => {
    fetchFiles()
  }, [])

  const fetchFiles = async () => {
    try {
      const response = await fetch('/api/files', {
        headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
      })
      if (response.ok) {
        const data = await response.json()
        setFiles(buildTree(data.files || []))
      }
    } catch (error) {
      console.error('Error fetching files:', error)
    }
  }

  const buildTree = (files: { path: string; name: string; type: 'folder' | 'file' }[]): FileNode[] => {
    const tree: FileNode[] = []
    const map = new Map<string, FileNode>()

    files.forEach(file => {
      const parts = file.path.split('/').filter(p => p)
      let current = { id: file.path, name: parts[parts.length - 1] || 'root', type: file.type as 'folder' | 'file', path: file.path, children: [] } as FileNode
      map.set(file.path, current)

      for (let i = 0; i < parts.length; i++) {
        const partialPath = parts.slice(0, i + 1).join('/')
        if (!map.has(partialPath)) {
          const node = { id: partialPath, name: parts[i], type: 'folder', path: partialPath, children: [] } as FileNode
          map.set(partialPath, node)
          if (i === 0) {
            tree.push(node)
          } else {
            const parentPath = parts.slice(0, i).join('/')
            const parent = map.get(parentPath)
            if (parent) parent.children!.push(node)
          }
        }
      }
    })

    return tree
  }

  const toggleFolder = (id: string) => {
    setExpandedFolders(prev => {
      const newSet = new Set(prev)
      if (newSet.has(id)) {
        newSet.delete(id)
      } else {
        newSet.add(id)
      }
      return newSet
    })
  }

  const renderTree = (node: FileNode) => {
    const isExpanded = expandedFolders.has(node.id)
    const Icon = node.type === 'folder' ? (isExpanded ? ChevronDown : ChevronRight) : FileText

    return (
      <div key={node.id} className="space-y-1">
        <div 
          className={cn(
            'flex items-center p-2 rounded cursor-pointer hover:bg-accent',
            location.pathname.includes(node.path) && 'bg-primary text-primary-foreground'
          )}
          onClick={() => node.type === 'folder' ? toggleFolder(node.id) : null}
        >
          <Icon className="mr-2 h-4 w-4 flex-shrink-0" />
          <span className="truncate">{node.name}</span>
        </div>
        {isExpanded && node.children && node.children.map(child => renderTree(child))}
      </div>
    )
  }

  const navItems = [
    { path: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { path: '/projects', icon: Folder, label: 'Projects' },
    { path: '/templates', icon: FileText, label: 'Templates' },
    { path: '/chat', icon: MessageCircle, label: 'Chat' },
    { path: '/settings', icon: Settings, label: 'Settings' },
    { path: '/help', icon: BookOpen, label: 'Help' },
  ]

  return (
    <PanelGroup direction="vertical" className="h-full w-64 bg-muted/40 flex flex-col">
      {/* Navigation Tabs */}
      <Panel defaultSize={30} minSize={20}>
        <div className="p-2 border-b">
          <div className="flex space-x-1 mb-2">
            <Button 
              variant={activeTab === 'nav' ? 'secondary' : 'ghost'} 
              size="sm" 
              className="flex-1" 
              onClick={() => setActiveTab('nav')}
            >
              <LayoutDashboard className="mr-1 h-3 w-3" />
              Nav
            </Button>
            <Button 
              variant={activeTab === 'files' ? 'secondary' : 'ghost'} 
              size="sm" 
              className="flex-1" 
              onClick={() => setActiveTab('files')}
            >
              <Folder className="mr-1 h-3 w-3" />
              Files
            </Button>
          </div>
          {activeTab === 'nav' && (
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon
                const isActive = location.pathname.startsWith(item.path)
                return (
                  <Button
                    key={item.path}
                    asChild
                    variant={isActive ? 'secondary' : 'ghost'}
                    className="w-full justify-start"
                  >
                    <Link to={item.path}>
                      <Icon className="mr-3 h-4 w-4" />
                      {item.label}
                    </Link>
                  </Button>
                )
              })}
            </nav>
          )}
          {activeTab === 'files' && (
            <div className="max-h-48 overflow-y-auto space-y-1">
              {files.map(node => renderTree(node))}
              {files.length === 0 && <p className="text-muted-foreground text-sm p-2">No files</p>}
            </div>
          )}
        </div>
      </Panel>
      <PanelResizeHandle className="h-1 bg-border" />
      {/* Settings/Tools Panel */}
      <Panel defaultSize={20} minSize={10}>
        <div className="p-2 space-y-1 border-t">
          <Button variant="ghost" className="w-full justify-start">
            <Palette className="mr-3 h-4 w-4" />
            Themes
          </Button>
          <Button variant="ghost" className="w-full justify-start">
            <Share2 className="mr-3 h-4 w-4" />
            Share
          </Button>
        </div>
      </Panel>
    </PanelGroup>
  )
}
