import React, { useState, useEffect, useRef } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { 
  RefreshCw, 
  ExternalLink, 
  Monitor, 
  Smartphone, 
  Tablet,
  Download,
  Play,
  Square,
  AlertCircle,
  CheckCircle
} from 'lucide-react';

interface PreviewProps {
  projectId: number;
  previewUrl?: string;
  onRefresh?: () => void;
}

type DeviceType = 'desktop' | 'tablet' | 'mobile';

const deviceSizes = {
  desktop: { width: '100%', height: '100%' },
  tablet: { width: '768px', height: '1024px' },
  mobile: { width: '375px', height: '667px' }
};

export const Preview: React.FC<PreviewProps> = ({ 
  projectId, 
  previewUrl, 
  onRefresh 
}) => {
  const [device, setDevice] = useState<DeviceType>('desktop');
  const [isLoading, setIsLoading] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentUrl, setCurrentUrl] = useState(previewUrl);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    setCurrentUrl(previewUrl);
  }, [previewUrl]);

  const handleRefresh = () => {
    if (iframeRef.current) {
      iframeRef.current.src = iframeRef.current.src;
    }
    onRefresh?.();
  };

  const handleRunProject = async () => {
    setIsLoading(true);
    setError(null);
    
    try {
      const response = await fetch(`/api/files/projects/${projectId}/run`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
      });
      
      const result = await response.json();
      
      if (result.success) {
        setCurrentUrl(result.preview_url);
        setIsRunning(true);
        setError(null);
      } else {
        setError(result.error || 'Failed to run project');
      }
    } catch (err) {
      setError('Failed to start project');
      console.error('Run project error:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleStopProject = async () => {
    setIsLoading(true);
    
    try {
      // Stop the project (you'd implement this endpoint)
      const response = await fetch(`/api/files/projects/${projectId}/stop`, {
        method: 'POST',
      });
      
      if (response.ok) {
        setIsRunning(false);
        setCurrentUrl(undefined);
      }
    } catch (err) {
      console.error('Stop project error:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownload = async () => {
    try {
      const response = await fetch(`/api/files/projects/${projectId}/download`);
      const blob = await response.blob();
      
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `project_${projectId}.zip`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('Download error:', err);
    }
  };

  const handleOpenExternal = () => {
    if (currentUrl) {
      window.open(currentUrl, '_blank');
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* Preview Controls */}
      <Card className="mb-4">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg">Application Preview</CardTitle>
            <div className="flex items-center gap-2">
              <Badge variant={isRunning ? "default" : "secondary"}>
                {isRunning ? (
                  <>
                    <CheckCircle className="w-3 h-3 mr-1" />
                    Running
                  </>
                ) : (
                  <>
                    <Square className="w-3 h-3 mr-1" />
                    Stopped
                  </>
                )}
              </Badge>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between mb-4">
            {/* Device Selection */}
            <div className="flex items-center gap-2">
              <Button
                variant={device === 'desktop' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setDevice('desktop')}
              >
                <Monitor className="w-4 h-4 mr-1" />
                Desktop
              </Button>
              <Button
                variant={device === 'tablet' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setDevice('tablet')}
              >
                <Tablet className="w-4 h-4 mr-1" />
                Tablet
              </Button>
              <Button
                variant={device === 'mobile' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setDevice('mobile')}
              >
                <Smartphone className="w-4 h-4 mr-1" />
                Mobile
              </Button>
            </div>

            {/* Action Buttons */}
            <div className="flex items-center gap-2">
              {!isRunning ? (
                <Button
                  onClick={handleRunProject}
                  disabled={isLoading}
                  size="sm"
                >
                  {isLoading ? (
                    <RefreshCw className="w-4 h-4 mr-1 animate-spin" />
                  ) : (
                    <Play className="w-4 h-4 mr-1" />
                  )}
                  Run Project
                </Button>
              ) : (
                <Button
                  onClick={handleStopProject}
                  disabled={isLoading}
                  variant="destructive"
                  size="sm"
                >
                  <Square className="w-4 h-4 mr-1" />
                  Stop
                </Button>
              )}
              
              <Button
                onClick={handleRefresh}
                disabled={!currentUrl}
                variant="outline"
                size="sm"
              >
                <RefreshCw className="w-4 h-4 mr-1" />
                Refresh
              </Button>
              
              <Button
                onClick={handleOpenExternal}
                disabled={!currentUrl}
                variant="outline"
                size="sm"
              >
                <ExternalLink className="w-4 h-4 mr-1" />
                Open
              </Button>
              
              <Button
                onClick={handleDownload}
                variant="outline"
                size="sm"
              >
                <Download className="w-4 h-4 mr-1" />
                Download
              </Button>
            </div>
          </div>

          {/* URL Display */}
          {currentUrl && (
            <div className="flex items-center gap-2 text-sm text-gray-600 bg-gray-50 p-2 rounded">
              <span className="font-mono">{currentUrl}</span>
            </div>
          )}

          {/* Error Display */}
          {error && (
            <div className="flex items-center gap-2 text-sm text-red-600 bg-red-50 p-2 rounded mt-2">
              <AlertCircle className="w-4 h-4" />
              {error}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Preview Frame */}
      <Card className="flex-1 overflow-hidden">
        <CardContent className="p-0 h-full">
          <div className="h-full flex items-center justify-center bg-gray-50">
            {currentUrl ? (
              <div 
                className="bg-white shadow-lg rounded-lg overflow-hidden transition-all duration-300"
                style={{
                  width: deviceSizes[device].width,
                  height: device === 'desktop' ? '100%' : deviceSizes[device].height,
                  maxWidth: '100%',
                  maxHeight: '100%'
                }}
              >
                <iframe
                  ref={iframeRef}
                  src={currentUrl}
                  className="w-full h-full border-0"
                  title={`Project ${projectId} Preview`}
                  sandbox="allow-same-origin allow-scripts allow-forms allow-popups"
                />
              </div>
            ) : (
              <div className="text-center py-12">
                <Monitor className="w-16 h-16 mx-auto text-gray-400 mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  No Preview Available
                </h3>
                <p className="text-gray-500 mb-4">
                  Run your project to see the live preview
                </p>
                <Button onClick={handleRunProject} disabled={isLoading}>
                  {isLoading ? (
                    <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                  ) : (
                    <Play className="w-4 h-4 mr-2" />
                  )}
                  Start Preview
                </Button>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default Preview;