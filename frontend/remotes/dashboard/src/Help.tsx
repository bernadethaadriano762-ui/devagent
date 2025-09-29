import React from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Search, BookOpen, MessageCircle, Star } from 'lucide-react'
import { Input } from '@/components/ui/input'

const docsContent = `
# DevAgent Documentation

## Getting Started
DevAgent is an AI-powered development environment. Start by creating a new project from the dashboard.

### Key Features
- **AI Code Generation**: Chat with AI to generate code snippets.
- **Real-time Collaboration**: Share projects and collaborate live.
- **Monaco Editor**: Professional code editing with syntax highlighting.
- **Live Preview**: See changes in real-time.

## Using the Editor
1. Open a project from the dashboard.
2. Use the file explorer to navigate files.
3. Edit code in the Monaco editor.
4. Chat with AI for assistance.
5. Preview your work in the bottom panel.

## Templates Gallery
Browse pre-built templates for quick starts:
- React Dashboard
- E-commerce Landing
- Blog Template

## Settings
- Toggle themes (light/dark)
- Manage profile and notifications
- Change language preferences

## Support
For help, contact support@devagent.com or join our community forum.

*This is a sample markdown. In production, load from /api/docs or external MD files.*
`

export const Help = () => {
  const [searchTerm, setSearchTerm] = React.useState('')
  const [activeSection, setActiveSection] = React.useState('docs')

  const filteredContent = docsContent.split('\n').filter(line =>
    line.toLowerCase().includes(searchTerm.toLowerCase())
  )

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Help & Documentation</h1>
        <Button variant="outline">
          <MessageCircle className="mr-2 h-4 w-4" />
          Contact Support
        </Button>
      </div>

      <div className="flex space-x-4 mb-6">
        <Button
          variant={activeSection === 'docs' ? 'secondary' : 'ghost'}
          onClick={() => setActiveSection('docs')}
        >
          <BookOpen className="mr-2 h-4 w-4" />
          Docs
        </Button>
        <Button
          variant={activeSection === 'community' ? 'secondary' : 'ghost'}
          onClick={() => setActiveSection('community')}
        >
          <Star className="mr-2 h-4 w-4" />
          Community
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          {activeSection === 'docs' && (
            <Card>
              <CardHeader>
                <CardTitle>Documentation</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="mb-4">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground h-4 w-4" />
                    <Input
                      placeholder="Search docs..."
                      className="pl-10"
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                    />
                  </div>
                </div>
                <div className="prose max-w-none">
                  <pre className="bg-muted p-4 rounded overflow-auto whitespace-pre-wrap">{filteredContent.join('\n')}</pre>
                </div>
              </CardContent>
            </Card>
          )}
          {activeSection === 'community' && (
            <Card>
              <CardHeader>
                <CardTitle>Community</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground">Join our Discord or forum for discussions and support.</p>
                <Button className="mt-4">Join Discord</Button>
              </CardContent>
            </Card>
          )}
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Quick Links</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button variant="ghost" className="w-full justify-start">Getting Started</Button>
              <Button variant="ghost" className="w-full justify-start">Editor Guide</Button>
              <Button variant="ghost" className="w-full justify-start">API Reference</Button>
              <Button variant="ghost" className="w-full justify-start">Troubleshooting</Button>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Tutorials</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button variant="ghost" className="w-full justify-start">Build Your First App</Button>
              <Button variant="ghost" className="w-full justify-start">AI Integration</Button>
              <Button variant="ghost" className="w-full justify-start">Collaboration Setup</Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
