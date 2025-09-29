
import { useState, lazy, Suspense } from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import './App.css';
import { authApi, authUtils } from './services/authApi';

const Sidebar = lazy(() => import('sidebar-remote/Sidebar'));

function App() {
  const [messages, setMessages] = useState([]);
  const [currentPrompt, setCurrentPrompt] = useState('');
  const [loading, setLoading] = useState(false);
  const [files, setFiles] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('token') || null);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(!!token);
  const [isLoginMode, setIsLoginMode] = useState(true); // Toggle between login and register

  const handleAuthSubmit = async (e) => {
    e.preventDefault();

    if (isLoginMode) {
      // Handle Login
      try {
        const data = await authApi.login({
          email: email,
          password
        });

        // Store the JWT token securely
        authUtils.setToken(data.access_token);
        setToken(data.access_token);
        setIsLoggedIn(true);

        // Clear form
        setEmail('');
        setPassword('');
        alert('Login successful! Welcome to DevAgent.');

      } catch (error) {
        console.error('Login error:', error);
        alert('Login failed: ' + error.message);
      }
    } else {
      // Handle Register
      try {
        const data = await authApi.register({
          email: email,
          password: password
        });

        alert('Registration successful! You can now login with your credentials.');
        setIsLoginMode(true); // Switch to login mode

        // Clear form
        setEmail('');
        setPassword('');

      } catch (error) {
        console.error('Registration error:', error);
        alert('Registration failed: ' + error.message);
      }
    }
  };

  const handleLogout = () => {
    authUtils.removeToken(); // Clean up all auth tokens
    setToken(null);
    setIsLoggedIn(false);
    setMessages([]);
    setFiles([]);
    setSelectedFile(null);
    alert('Logged out successfully.');
  };

  const getHeaders = () => {
    return {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
    };
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!currentPrompt.trim()) return;

    // Add user message to chat
    const userMessage = { role: 'user', content: currentPrompt };
    setMessages(prev => [...prev, userMessage]);
    setLoading(true);

    try {
      // Call the API - adapt to include other params if needed (e.g., technologies, complexity)
      const response = await fetch('/api/generate', {
        method: 'POST',
        headers: getHeaders(),
        body: JSON.stringify({
          prompt: currentPrompt,
          projectId: '', // Can be managed separately
          technologies: ['FastAPI', 'React'], // Default or from state
          complexity: 'moderate' // Default or from state
        }),
      });

      if (!response.ok) throw new Error('API request failed');

      const data = await response.json();
      // Add assistant message (adapt based on actual API response structure)
      const assistantMessage = { role: 'assistant', content: `Project generated! Files: ${Object.keys(data.code || {}).length}` };
      setMessages(prev => [...prev, assistantMessage]);
      // Set files from code dict
      if (data.code) {
        setFiles(Object.entries(data.code).map(([name, content]) => ({ name, content })));
      }
    } catch (error) {
      console.error('Error:', error);
      const errorMessage = { role: 'assistant', content: `Error: ${error.message}` };
      setMessages(prev => [...prev, errorMessage]);
    }

    setCurrentPrompt('');
    setLoading(false);
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>DevAgent IDE</h1>
        <p>AI-Powered Software Developer</p>
        {isLoggedIn && (
          <button onClick={handleLogout} style={{ marginLeft: 'auto', float: 'right' }}>
            Logout
          </button>
        )}
      </header>

      {!isLoggedIn ? (
        <div className="login-container" style={{ maxWidth: '350px', margin: '20px auto', padding: '20px', border: '1px solid #ddd', borderRadius: '8px' }}>
          <h2>{isLoginMode ? 'Login' : 'Register'}</h2>

          {/* Toggle between Login/Register */}
          <div style={{ marginBottom: '20px' }}>
            <button
              onClick={() => setIsLoginMode(true)}
              style={{
                padding: '8px 16px',
                marginRight: '10px',
                backgroundColor: isLoginMode ? '#007bff' : '#f8f9fa',
                color: isLoginMode ? 'white' : '#333',
                border: '1px solid #ddd',
                borderRadius: '4px',
                cursor: 'pointer'
              }}
            >
              Login
            </button>
            <button
              onClick={() => setIsLoginMode(false)}
              style={{
                padding: '8px 16px',
                backgroundColor: !isLoginMode ? '#007bff' : '#f8f9fa',
                color: !isLoginMode ? 'white' : '#333',
                border: '1px solid #ddd',
                borderRadius: '4px',
                cursor: 'pointer'
              }}
            >
              Register
            </button>
          </div>

          <form onSubmit={handleAuthSubmit}>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email Address"
              required
              style={{ display: 'block', margin: '10px 0', padding: '10px', width: '100%', borderRadius: '4px', border: '1px solid #ddd' }}
            />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              required
              style={{ display: 'block', margin: '10px 0', padding: '10px', width: '100%', borderRadius: '4px', border: '1px solid #ddd' }}
            />
            <button
              type="submit"
              style={{
                padding: '12px 20px',
                backgroundColor: '#007bff',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer',
                width: '100%',
                margin: '10px 0'
              }}
            >
              {isLoginMode ? 'Login' : 'Create Account'}
            </button>
          </form>

          {isLoginMode ? (
            <p style={{ textAlign: 'center', marginTop: '10px' }}>
              Don't have an account?{' '}
              <button
                onClick={() => setIsLoginMode(false)}
                style={{
                  backgroundColor: 'transparent',
                  border: 'none',
                  color: '#007bff',
                  cursor: 'pointer',
                  textDecoration: 'underline'
                }}
              >
                Register here
              </button>
            </p>
          ) : (
            <p style={{ textAlign: 'center', marginTop: '10px' }}>
              Already have an account?{' '}
              <button
                onClick={() => setIsLoginMode(true)}
                style={{
                  backgroundColor: 'transparent',
                  border: 'none',
                  color: '#007bff',
                  cursor: 'pointer',
                  textDecoration: 'underline'
                }}
              >
                Login here
              </button>
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="chat-container">
            <div className="messages">
              {messages.map((msg, index) => (
                <div key={index} className={`message ${msg.role}`}>
                  <strong>{msg.role === 'user' ? 'You' : 'DevAgent'}:</strong>
                  <p>{msg.content}</p>
                </div>
              ))}
              {loading && <div className="message assistant">DevAgent is thinking...</div>}
            </div>

            <form onSubmit={handleSubmit} className="input-form">
              <input
                type="text"
                value={currentPrompt}
                onChange={(e) => setCurrentPrompt(e.target.value)}
                placeholder="Enter your prompt to build an app..."
                disabled={loading}
              />
              <button type="submit" disabled={loading || !currentPrompt.trim()}>
                Send
              </button>
            </form>
          </div>

          <div className="main-layout">
            {/* File Tree Explorer */}
            <div className="sidebar">
              <h3>File Tree</h3>
              <ul className="file-tree">
                {files.map((file, index) => (
                  <li key={index} onClick={() => setSelectedFile(file)} className={selectedFile === file ? 'selected' : ''}>
                    {file.name}
                  </li>
                ))}
                {files.length === 0 && <li>No files yet. Generate a project!</li>}
              </ul>
            </div>

            {/* Preview Pane */}
            <div className="preview-pane">
              <h3>Preview</h3>
              {selectedFile ? (
                <pre>{selectedFile.content}</pre>
              ) : (
                <p>Select a file to preview</p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default App;
