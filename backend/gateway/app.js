const express = require('express');
const cors = require('cors');
const jwt = require('jsonwebtoken');
const { createProxyMiddleware } = require('http-proxy-middleware');

const app = express();
const PORT = 8080;
const SECRET_KEY = 'your-secret-key-here';

app.use(cors({
  origin: 'http://localhost:5173',
  credentials: true
}));

app.use(express.json());

const authenticateToken = (req, res, next) => {
  const authHeader = req.headers.authorization;
  if (!authHeader || !authHeader.startsWith('Bearer ')) {
    return res.status(401).json({ detail: 'Authorization header missing' });
  }
  const token = authHeader.substring(7);
  try {
    const decoded = jwt.verify(token, SECRET_KEY);
    req.user = decoded;
    next();
  } catch (err) {
    return res.status(401).json({ detail: 'Invalid token' });
  }
};

const authProxy = createProxyMiddleware({
  target: 'http://localhost:8004',
  changeOrigin: true,
  preserveReqHeaders: true,
  preserveResHeaders: true,
  pathRewrite: {
    '^/auth': '/auth'
  }
});

app.use('/auth', authProxy);

// Coordinator proxy (for generate-app and other protected routes) - must be last to not interfere
app.use('/', authenticateToken, createProxyMiddleware({
  target: 'http://localhost:8000',
  changeOrigin: true
}));

app.listen(PORT, () => {
  console.log(`Gateway service listening on port ${PORT}`);
});
