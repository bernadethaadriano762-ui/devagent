import React, { useState, useEffect, useCallback } from 'react';
import { Editor } from '@monaco-editor/react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { 
  Save, 
  FileText, 
  Folder, 
  FolderOpen,
  Plus,
  Trash2,
  Download,
  Upload,
  Search,
  Settings
} from 'lucide-react';

interface FileNode {
  name: string;
  path: string;
  type: 'file' | 'directory';
  size?: number;
  children?: FileNode[];
}

interface CodeEditorProps {
  projectId: number;
  onSave?: (path: string, content: string) => void;
  onFileChange?: (path: string) => void;
}

const getLanguageFromPath = (path: string): string => {
  const ext = path.split('.').pop()?.toLowerCase();
  const languageMap: Record<string, string> = {
    'js': 'javascript',
    'jsx': 'javascript',
    'ts': 'typescript',
    'tsx': 'typescript',
    'py': 'python',
    'html': 'html',
    'css': 'css',
    'scss': 'scss',
    'json': 'json',
    'md': 'markdown',
    'yml': 'yaml',
    'yaml': 'yaml',
    'xml': 'xml',
    'sql': 'sql',
    'sh': 'shell',
    'dockerfile': 'dockerfile'
  };
  return languageMap[ext || ''] || 'plaintext';
};

const getFileIcon = (path: string, type: string) => {
  if (type === 'directory') {
    return <Folder className="w-4 h-4 text-blue-500" />;
  }
  
  const ext = path.split('.').pop()?.toLowerCase();
  const iconMap: Record<string, string> = {
    'js': '🟨',
    'jsx': '⚛️',
    'ts': '🔷',
    'tsx': '⚛️',
    'py': '🐍',
    'html': '🌐',
    'css': '🎨',
    'json': '📋',
    'md': '📝',
    'yml': '⚙️',
    'yaml': '⚙️'
  };
  
  return <span className="text-sm">{iconMap[ext || ''] || '📄'}</span>;
};

export const CodeEditor: React.FC<CodeEditorProps> = ({ 
  projectId, 
  onSave, 
  onFileChange 
}) => {
  const [files, setFiles] = useState<FileNode[]>([]);
  const [currentFile, setCurrentFile] = useState<string | null>(null);
  const [currentContent, setCurrentContent] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set());
  const [searchTerm, setSearchTerm] = useState('');

  // Load project structure
  const loadProjectStructure = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await fetch(`/api/files/projects/${projectId}/files/structure`);
      const data = await response.json();
      setFiles(data.files || []);
    } catch (error) {
      console.error('Failed to load project structure:', error);
    } finally {
      setIsLoading(false);
    }
  }, [projectId]);

  // Load file content
  const loadFileContent = useCallback(async (filePath: string) => {
    setIsLoading(true);
    try {
      const response = await fetch(`/api/files/projects/${projectId}/files/${filePath}`);
      const data = await response.json();
      setCurrentContent(data.content || '');
      setCurrentFile(filePath);
      onFileChange?.(filePath);
    } catch (error) {
      console.error('Failed to load file content:', error);
      setCurrentContent('// Failed to load file content');
    } finally {
      setIsLoading(false);
    }
  }, [projectId, onFileChange]);

  // Save file content
  const saveFile = useCallback(async () => {
    if (!currentFile || !currentContent) return;
    
    setIsSaving(true);
    try {
      const pathParts = currentFile.split('/');
      const filename = pathParts.pop() || '';
      const path = pathParts.join('/') || '';
      
      const response = await fetch(`/api/files/projects/${projectId}/files`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          filename,
          path,
          content: currentContent,
          file_type: getLanguageFromPath(currentFile)
        }),
      });
      
      if (response.ok) {
        onSave?.(currentFile, currentContent);
        // Refresh file structure
        await loadProjectStructure();
      }
    } catch (error) {
      console.error('Failed to save file:', error);
    } finally {
      setIsSaving(false);
    }
  }, [currentFile, currentContent, projectId, onSave, loadProjectStructure]);

  // Toggle folder expansion
  const toggleFolder = (path: string) => {
    const newExpanded = new Set(expandedFolders);
    if (newExpanded.has(path)) {
      newExpanded.delete(path);
    } else {
      newExpanded.add(path);
    }
    setExpandedFolders(newExpanded);
  };

  // Filter files based on search
  const filteredFiles = files.filter(file => 
    file.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    file.path.toLowerCase().includes(searchTerm.toLowerCase())
  );

  useEffect(() => {
    loadProjectStructure();
  }, [loadProjectStructure]);

  // Auto-save functionality
  useEffect(() => {
    const autoSaveTimer = setTimeout(() => {
      if (currentFile && currentContent) {
        saveFile();
      }
    }, 2000);

    return () => clearTimeout(autoSaveTimer);
  }, [currentContent, currentFile, saveFile]);

  const renderFileTree = (fileList: FileNode[], level = 0) => {
    return fileList.map((file) => (
      <div key={file.path} style={{ marginLeft: `${level * 16}px` }}>
        <div
          className={`flex items-center gap-2 p-2 hover:bg-gray-100 cursor-pointer rounded ${
            currentFile === file.path ? 'bg-blue-50 border-l-2 border-blue-500' : ''
          }`}
          onClick={() => {
            if (file.type === 'directory') {
              toggleFolder(file.path);
            } else {
              loadFileContent(file.path);
            }
          }}
        >
          {file.type === 'directory' ? (
            expandedFolders.has(file.path) ? (
              <FolderOpen className="w-4 h-4 text-blue-500" />
            ) : (
              <Folder className="w-4 h-4 text-blue-500" />
            )
          ) : (
            getFileIcon(file.path, file.type)
          )}
          <span className="text-sm font-medium">{file.name}</span>
          {file.size && (
            <Badge variant="secondary" className="ml-auto text-xs">
              {Math.round(file.size / 1024)}KB
            </Badge>
          )}
        </div>
        {file.type === 'directory' && 
         expandedFolders.has(file.path) && 
         file.children && 
         renderFileTree(file.children, level + 1)}
      </div>
    ));
  };

  return (
    <div className="h-full flex">
      {/* File Explorer */}
      <Card className="w-80 mr-4 flex flex-col">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-lg">Files</CardTitle>
            <div className="flex gap-1">
              <Button size="sm" variant="outline">
                <Plus className="w-4 h-4" />
              </Button>
              <Button size="sm" variant="outline">
                <Upload className="w-4 h-4" />
              </Button>
            </div>
          </div>
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Search files..."
              className="w-full pl-10 pr-4 py-2 border rounded-md text-sm"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </CardHeader>
        <CardContent className="flex-1 overflow-auto p-0">
          {isLoading ? (
            <div className="p-4 text-center text-gray-500">Loading files...</div>
          ) : filteredFiles.length > 0 ? (
            <div className="p-2">
              {renderFileTree(filteredFiles)}
            </div>
          ) : (
            <div className="p-4 text-center text-gray-500">
              {searchTerm ? 'No files match your search' : 'No files found'}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Code Editor */}
      <Card className="flex-1 flex flex-col">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CardTitle className="text-lg">
                {currentFile ? (
                  <div className="flex items-center gap-2">
                    {getFileIcon(currentFile, 'file')}
                    {currentFile.split('/').pop()}
                  </div>
                ) : (
                  'Select a file to edit'
                )}
              </CardTitle>
              {currentFile && (
                <Badge variant="outline">
                  {getLanguageFromPath(currentFile)}
                </Badge>
              )}
            </div>
            <div className="flex gap-2">
              <Button
                onClick={saveFile}
                disabled={!currentFile || isSaving}
                size="sm"
              >
                <Save className="w-4 h-4 mr-1" />
                {isSaving ? 'Saving...' : 'Save'}
              </Button>
              <Button size="sm" variant="outline">
                <Settings className="w-4 h-4" />
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="flex-1 p-0">
          {currentFile ? (
            <Editor
              height="100%"
              language={getLanguageFromPath(currentFile)}
              value={currentContent}
              onChange={(value) => setCurrentContent(value || '')}
              theme="vs-dark"
              options={{
                minimap: { enabled: true },
                fontSize: 14,
                lineNumbers: 'on',
                roundedSelection: false,
                scrollBeyondLastLine: false,
                automaticLayout: true,
                tabSize: 2,
                insertSpaces: true,
                wordWrap: 'on',
                bracketPairColorization: { enabled: true },
                guides: {
                  bracketPairs: true,
                  indentation: true
                }
              }}
            />
          ) : (
            <div className="h-full flex items-center justify-center bg-gray-50">
              <div className="text-center">
                <FileText className="w-16 h-16 mx-auto text-gray-400 mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  No File Selected
                </h3>
                <p className="text-gray-500">
                  Choose a file from the explorer to start editing
                </p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default CodeEditor;