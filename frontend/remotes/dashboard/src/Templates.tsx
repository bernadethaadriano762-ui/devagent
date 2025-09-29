import React, { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Search, Filter, Star, Download } from 'lucide-react'

interface Template {
  id: string
  name: string
  description: string
  category: string
  preview: string
  stars: number
  downloads: number
}

export const Templates = () => {
  const [templates, setTemplates] = useState<Template[]>([])
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedCategory, setSelectedCategory] = useState('all')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    // Mock templates or fetch from /api/templates
    setTemplates([
      { id: '1', name: 'React Dashboard', description: 'A modern dashboard template with charts and tables', category: 'dashboard', preview: '/previews/dashboard.png', stars: 120, downloads: 450 },
      { id: '2', name: 'E-commerce Landing', description: 'Responsive landing page for online stores', category: 'landing', preview: '/previews/ecommerce.png', stars: 89, downloads: 320 },
      { id: '3', name: 'Blog Template', description: 'Clean blog layout with markdown support', category: 'blog', preview: '/previews/blog.png', stars: 67, downloads: 210 },
      // Add more...
    ])
    setLoading(false)
  }, [])

  const filteredTemplates = templates.filter(template =>
    template.name.toLowerCase().includes(searchTerm.toLowerCase()) &&
    (selectedCategory === 'all' || template.category === selectedCategory)
  )

  const categories = ['all', 'dashboard', 'landing', 'blog', 'admin']

  const handleUseTemplate = (templateId: string) => {
    // Navigate to editor with template or download
    console.log('Use template:', templateId)
    // e.g., fetch('/api/templates/' + templateId + '/use')
  }

  if (loading) return <div className="p-6">Loading templates...</div>

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Templates Gallery</h1>
          <p className="text-muted-foreground">Browse and use pre-built templates for your projects</p>
        </div>
      </div>

      <div className="flex items-center space-x-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground h-4 w-4" />
          <Input
            placeholder="Search templates..."
            className="pl-10"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <div className="flex space-x-2">
          {categories.map(cat => (
            <Button
              key={cat}
              variant={selectedCategory === cat ? 'default' : 'outline'}
              size="sm"
              onClick={() => setSelectedCategory(cat)}
            >
              {cat}
            </Button>
          ))}
          <Button variant="outline" size="sm">
            <Filter className="mr-1 h-3 w-3" />
            More Filters
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {filteredTemplates.map((template) => (
          <Card key={template.id} className="group hover:shadow-lg transition-shadow">
            <CardHeader>
              <img src={template.preview} alt={template.name} className="w-full h-32 object-cover rounded-md" />
              <div className="flex items-center justify-between">
                <CardTitle className="text-lg">{template.name}</CardTitle>
                <Badge variant="secondary">{template.category}</Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              <CardDescription className="line-clamp-3">{template.description}</CardDescription>
              <div className="flex items-center justify-between text-sm text-muted-foreground">
                <div className="flex items-center space-x-4">
                  <div className="flex items-center">
                    <Star className="h-3 w-3 mr-1" />
                    {template.stars}
                  </div>
                  <div className="flex items-center">
                    <Download className="h-3 w-3 mr-1" />
                    {template.downloads}
                  </div>
                </div>
              </div>
              <Button className="w-full group-hover:bg-primary" onClick={() => handleUseTemplate(template.id)}>
                Use Template
              </Button>
            </CardContent>
          </Card>
        ))}
        {filteredTemplates.length === 0 && (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12">
              <Search className="h-12 w-12 text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">No templates found</h3>
              <p className="text-muted-foreground mb-4">Try adjusting your search or filters.</p>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}
