import React from 'react'
import { useLocation, Link } from 'react-router-dom'
import { Button } from './ui/button'
import { LayoutDashboard, FileText, MessageCircle, Settings, BookOpen, Palette, Share2, Folder } from 'lucide-react'
import { useThemeStore } from '../stores/themeStore'

const Sidebar = () => {
  const location = useLocation()
  const { theme } = useThemeStore()

  const navItems = [
    { path: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
    { path: '/projects', icon: Folder, label: 'Projects' },
    { path: '/templates', icon: FileText, label: 'Templates' },
    { path: '/chat', icon: MessageCircle, label: 'Chat' },
    { path: '/settings', icon: Settings, label: 'Settings' },
    { path: '/help', icon: BookOpen, label: 'Help' },
  ]

  return (
    <div className={}>
      <div className="p-4 border-b">
        <h2 className="text-lg font-semibold">Navigation</h2>
      </div>
      <nav className="flex-1 p-2 space-y-1">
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
      <div className="p-2 border-t">
        <div className="space-y-1">
          <Button variant="ghost" className="w-full justify-start">
            <Palette className="mr-3 h-4 w-4" />
            Themes
          </Button>
          <Button variant="ghost" className="w-full justify-start">
            <Share2 className="mr-3 h-4 w-4" />
            Share
          </Button>
        </div>
      </div>
    </div>
  )
}

export default Sidebar
