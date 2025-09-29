export const authUtils = {
  setToken: (token: string) => {
    localStorage.setItem('token', token);
    // Set auth header for fetch if needed
  },
  removeToken: () => {
    localStorage.removeItem('token');
  },
  getToken: () => localStorage.getItem('token'),
  login: async (email: string, password: string) => {
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.message || 'Login failed');
      }
      const data = await response.json();
      if (!data.token) throw new Error('No token received');
      return data.token;
    } catch (error) {
      console.error('Login error:', error);
      throw error;
    }
  },
  register: async (email: string, password: string, name?: string) => {
    try {
      const response = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, name }),
      });
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.message || 'Registration failed');
      }
      const data = await response.json();
      if (!data.token) throw new Error('No token received');
      return data.token;
    } catch (error) {
      console.error('Register error:', error);
      throw error;
    }
  },
  logout: async () => {
    try {
      await fetch('/api/auth/logout', {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${authUtils.getToken()}` },
      });
    } catch (error) {
      console.error('Logout error:', error);
    } finally {
      authUtils.removeToken();
    }
  },
};
