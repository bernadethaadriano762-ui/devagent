export const fileApi = {
  getFiles: async (projectId?: string) => {
    try {
      const url = projectId ? `/api/projects/${projectId}/files` : '/api/files';
      const response = await fetch(url, {
        headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
      });
      if (!response.ok) throw new Error('Failed to fetch files');
      return await response.json();
    } catch (error) {
      console.error('File fetch error:', error);
      throw error;
    }
  },
  saveFile: async (projectId: string, fileId: string, content: string) => {
    try {
      const response = await fetch(`/api/projects/${projectId}/files/${fileId}`, {
        method: 'PUT',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}` 
        },
        body: JSON.stringify({ content }),
      });
      if (!response.ok) throw new Error('Failed to save file');
      return await response.json();
    } catch (error) {
      console.error('File save error:', error);
      throw error;
    }
  },
  createFile: async (projectId: string, name: string, content: string = '') => {
    try {
      const response = await fetch(`/api/projects/${projectId}/files`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}` 
        },
        body: JSON.stringify({ name, content }),
      });
      if (!response.ok) throw new Error('Failed to create file');
      return await response.json();
    } catch (error) {
      console.error('File create error:', error);
      throw error;
    }
  },
};
