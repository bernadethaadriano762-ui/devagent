export const generateApi = {
  generate: async (prompt: string, context?: string, stream = false) => {
    try {
      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('token')}` 
        },
        body: JSON.stringify({ prompt, context, stream }),
      });
      if (!response.ok) throw new Error('Generation failed');
      if (stream) {
        // Handle streaming response
        const reader = response.body?.getReader();
        const decoder = new TextDecoder();
        let result = '';
        while (true) {
          const { done, value } = await reader?.read() || { done: true, value: undefined };
          if (done) break;
          result += decoder.decode(value);
          // Yield chunks as needed
        }
        return result;
      }
      return await response.json();
    } catch (error) {
      console.error('Generation error:', error);
      throw error;
    }
  },
};
