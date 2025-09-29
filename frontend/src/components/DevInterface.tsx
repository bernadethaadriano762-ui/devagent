import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import CodeEditor from './CodeEditor';
import Preview from './Preview';
import { 
  Wand2, 
  Code, 
  Eye, 
  MessageSquare,
  Loader2,
  CheckCircle,
  AlertCircle,
  Sparkles,
  Rocket,
  Download,
  Share
} from 'lucide-react';

interface Project {
  id: number;
  name: string;
  description?: string;
  status: 'generating' | 'ready' | 'running' | 'error';
  preview_url?: string;
  created_at: string;
}

interface GenerationProgress {
  phase: string;
  message: string;
  progress: number;
  success?: boolean;
  error?: string;
}

export const DevInterface: React.FC = () => {
  const [prompt, setPrompt] = useState('');
  const [currentProject, setCurrentProject] = useState<Project | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState<GenerationProgress | null>(null);
  const [activeTab, setActiveTab] = useState('prompt');
  const [ws, setWs] = useState<WebSocket | null>(null);

  // WebSocket connection for real-time updates
  useEffect(() => {
    if (currentProject) {
      const websocket = new WebSocket(`ws://localhost:8000/ws/${currentProject.id}`);
      
      websocket.onopen = () => {
        console.log('WebSocket connected');
        websocket.send(JSON.stringify({ type: 'subscribe' }));
      };
      
      websocket.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.type === 'progress_update') {
          setGenerationProgress(data.update);
        }
      };
      
      websocket.onclose = () => {
        console.log('WebSocket disconnected');
      };
      
      setWs(websocket);
      
      return () => {
        websocket.close();
      };
    }
  }, [currentProject]);

  const handleGenerate = async () => {
    if (!prompt.trim()) return;
    
    setIsGenerating(true);
    setGenerationProgress({ phase: 'initialization', message: 'Starting generation...', progress: 0 });
    
    try {
      // Create a new project
      const projectId = Date.now(); // Simple ID generation
      const newProject: Project = {
        id: projectId,
        name: `Generated App ${projectId}`,
        description: prompt.substring(0, 100) + '...',
        status: 'generating',
        created_at: new Date().toISOString()
      };
      
      setCurrentProject(newProject);
      setActiveTab('code');
      
      // Start generation
      const response = await fetch('/api/coordinator/generate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}` // Assuming token storage
        },
        body: JSON.stringify({
          prompt,
          project_id: projectId,
          technologies: ['React', 'TypeScript', 'FastAPI', 'SQLite'],
          complexity: 'moderate',
          enable_browser_testing: true
        })
      });
      
      const result = await response.json();
      
      if (result.success) {
        setCurrentProject(prev => prev ? {
          ...prev,
          status: 'ready',
          preview_url: result.preview_url
        } : null);
        setGenerationProgress({ 
          phase: 'complete', 
          message: 'Generation completed successfully!', 
          progress: 100,
          success: true 
        });
        setActiveTab('preview');
      } else {
        setCurrentProject(prev => prev ? { ...prev, status: 'error' } : null);
        setGenerationProgress({ 
          phase: 'error', 
          message: result.error || 'Generation failed', 
          progress: 0,
          error: result.error 
        });
      }
    } catch (error) {
      console.error('Generation error:', error);
      setCurrentProject(prev => prev ? { ...prev, status: 'error' } : null);
      setGenerationProgress({ 
        phase: 'error', 
        message: 'Failed to generate application', 
        progress: 0,
        error: String(error) 
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSaveFile = (path: string, content: string) => {
    console.log(`Saved file: ${path}`);
    // File is automatically saved by the CodeEditor component
  };

  const handleFileChange = (path: string) => {
    console.log(`Opened file: ${path}`);
  };

  const handleRefreshPreview = () => {
    if (currentProject) {
      // Refresh preview logic
      console.log('Refreshing preview...');
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'generating':
        return <Loader2 className="w-4 h-4 animate-spin text-blue-500" />;
      case 'ready':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'running':
        return <Rocket className="w-4 h-4 text-blue-500" />;
      case 'error':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return null;
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'generating':
        return 'Generating...';
      case 'ready':
        return 'Ready';
      case 'running':
        return 'Running';
      case 'error':
        return 'Error';
      default:
        return 'Unknown';
    }
  };

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
              <Sparkles className="w-6 h-6 text-blue-500" />
              DevAgent
            </h1>
            {currentProject && (
              <div className="flex items-center gap-2">
                <Badge variant="outline" className="flex items-center gap-1">
                  {getStatusIcon(currentProject.status)}
                  {getStatusText(currentProject.status)}
                </Badge>
                <span className="text-sm text-gray-500">
                  Project #{currentProject.id}
                </span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-2">
            {currentProject && (
              <>
                <Button variant="outline" size="sm">
                  <Download className="w-4 h-4 mr-1" />
                  Export
                </Button>
                <Button variant="outline" size="sm">
                  <Share className="w-4 h-4 mr-1" />
                  Share
                </Button>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 p-6">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="h-full">
          <TabsList className="grid w-full grid-cols-3 mb-6">
            <TabsTrigger value="prompt" className="flex items-center gap-2">
              <MessageSquare className="w-4 h-4" />
              Prompt
            </TabsTrigger>
            <TabsTrigger value="code" className="flex items-center gap-2">
              <Code className="w-4 h-4" />
              Code
            </TabsTrigger>
            <TabsTrigger value="preview" className="flex items-center gap-2">
              <Eye className="w-4 h-4" />
              Preview
            </TabsTrigger>
          </TabsList>

          {/* Prompt Tab */}
          <TabsContent value="prompt" className="h-full">
            <Card className="h-full">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Wand2 className="w-5 h-5" />
                  Describe Your Application
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col h-full">
                <div className="flex-1 mb-4">
                  <textarea
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="Describe the application you want to build. For example: 'Create a todo app with user authentication, the ability to add, edit, and delete tasks, and a modern UI with dark mode support.'"
                    className="w-full h-full p-4 border rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
                    disabled={isGenerating}
                  />
                </div>
                
                {/* Generation Progress */}
                {generationProgress && (
                  <Card className="mb-4">
                    <CardContent className="p-4">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium">
                          {generationProgress.phase.replace('_', ' ').toUpperCase()}
                        </span>
                        <span className="text-sm text-gray-500">
                          {Math.round(generationProgress.progress)}%
                        </span>
                      </div>
                      <div className="w-full bg-gray-200 rounded-full h-2 mb-2">
                        <div 
                          className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                          style={{ width: `${generationProgress.progress}%` }}
                        />
                      </div>
                      <p className="text-sm text-gray-600">
                        {generationProgress.message}
                      </p>
                      {generationProgress.error && (
                        <p className="text-sm text-red-600 mt-2">
                          Error: {generationProgress.error}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                )}
                
                <Button
                  onClick={handleGenerate}
                  disabled={!prompt.trim() || isGenerating}
                  size="lg"
                  className="w-full"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Generating Application...
                    </>
                  ) : (
                    <>
                      <Wand2 className="w-4 h-4 mr-2" />
                      Generate Application
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Code Tab */}
          <TabsContent value="code" className="h-full">
            {currentProject ? (
              <CodeEditor
                projectId={currentProject.id}
                onSave={handleSaveFile}
                onFileChange={handleFileChange}
              />
            ) : (
              <Card className="h-full">
                <CardContent className="h-full flex items-center justify-center">
                  <div className="text-center">
                    <Code className="w-16 h-16 mx-auto text-gray-400 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">
                      No Project Generated
                    </h3>
                    <p className="text-gray-500 mb-4">
                      Generate an application first to view and edit the code
                    </p>
                    <Button onClick={() => setActiveTab('prompt')}>
                      <Wand2 className="w-4 h-4 mr-2" />
                      Start Generating
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Preview Tab */}
          <TabsContent value="preview" className="h-full">
            {currentProject ? (
              <Preview
                projectId={currentProject.id}
                previewUrl={currentProject.preview_url}
                onRefresh={handleRefreshPreview}
              />
            ) : (
              <Card className="h-full">
                <CardContent className="h-full flex items-center justify-center">
                  <div className="text-center">
                    <Eye className="w-16 h-16 mx-auto text-gray-400 mb-4" />
                    <h3 className="text-lg font-medium text-gray-900 mb-2">
                      No Preview Available
                    </h3>
                    <p className="text-gray-500 mb-4">
                      Generate an application first to see the live preview
                    </p>
                    <Button onClick={() => setActiveTab('prompt')}>
                      <Wand2 className="w-4 h-4 mr-2" />
                      Start Generating
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
};

export default DevInterface;