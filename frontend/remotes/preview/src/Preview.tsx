import React, { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { RefreshCw, Share2, Download } from 'lucide-react'
import { cn } from './lib/utils'

export const Preview = () => {
  const { id } = useParams<{ id: string }>()
  const [code, setCode] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const iframeRef = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (id) {
      fetchProject(id)
    }
  }, [id])

  const fetchProject = async (projectId: string) => {
    try {
      setLoading(true)
      setError('')
      const response = await fetch(`/api/projects/${projectId}/preview`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
      })
      if (response.ok) {
        const data = await response.json()
        setCode(data.html || data.code || '') // Assume backend generates previewable HTML
      } else {
        setError('Failed to load preview')
      }
    } catch (err) {
      setError('Error loading preview')
      console.error('Preview error:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleReload = () => {
    if (iframeRef.current) {
      iframeRef.current.src = iframeRef.current.src
    }
    fetchProject(id || '')
  }

  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'DevAgent Project Preview',
          url: `${window.location.origin}/preview/${id}`,
        })
      } catch (err) {
        console.error('Share failed', err)
        // Fallback to copy link
        navigator.clipboard.writeText(`${window.location.origin}/preview/${id}`)
      }
    } else {
      // Fallback copy to clipboard
      navigator.clipboard.writeText(`${window.location.origin}/preview/${id}`)
      alert('Link copied to clipboard!')
    }
  }

  const handleDownload = () => {
    const blob = new Blob([code], { type: 'text/html' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `preview-${id}.html`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-muted-foreground">Loading preview...</div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full space-y-4">
        <p className="text-destructive">{error}</p>
        <Button onClick={handleReload}>Retry</Button>
      </div>
    )
  }

  return (
    <div className="h-full flex flex-col">
      <Card className="border-b-0 rounded-b-none">
        <CardHeader className="flex flex-row items-center justify-between pb-3">
          <div>
            <CardTitle className="text-lg">Live Preview</CardTitle>
          </div>
          <div className="flex space-x-2">
            <Button variant="outline" size="sm" onClick={handleReload}>
              <RefreshCw className="mr-2 h-4 w-4" />
              Reload
            </Button>
            <Button variant="outline" size="sm" onClick={handleShare}>
              <Share2 className="mr-2 h-4 w-4" />
              Share
            </Button>
            <Button variant="outline" size="sm" onClick={handleDownload}>
              <Download className="mr-2 h-4 w-4" />
              Download
            </Button>
          </div>
        </CardHeader>
      </Card>
      <div className="flex-1 relative">
        <iframe
          ref={iframeRef}
          srcDoc={code}
          className="w-full h-full border-0"
          title="Project Preview"
          sandbox="allow-scripts allow-same-origin"
        />
      </div>
    </div>
  )
}
