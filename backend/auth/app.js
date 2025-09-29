const express = require('express');
const cors = require('cors');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const { v4: uuidv4 } = require('uuid');
const Database = require('better-sqlite3');

const app = express();
const PORT = 8004;
const SECRET_KEY = 'your-secret-key-here';

// Database setup
const db = new Database('./devagent.db');

// Create users table if not exists
db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_active BOOLEAN DEFAULT 1,
    email_verified BOOLEAN DEFAULT 0,
    verification_token TEXT,
    reset_token TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
  )
`);

app.use(cors({
  origin: 'http://localhost:5173',
  credentials: true
}));
app.use(express.json());

// Middleware to authenticate token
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

app.get('/', (req, res) => {
  res.json({ message: 'DevAgent Auth Service' });
});

app.post('/auth/register', async (req, res) => {
  const { email, password } = req.body;
  if (!email || !password) {
    return res.status(400).json({ detail: 'Email and password required' });
  }

  const db_user = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
  if (db_user) {
    return res.status(400).json({ detail: 'Email already registered' });
  }

  const hashedPassword = await bcrypt.hash(password, 10);
  const verificationToken = uuidv4();

  const stmt = db.prepare(`
    INSERT INTO users (email, password_hash, verification_token, is_active)
    VALUES (?, ?, ?, ?)
  `);
  const result = stmt.run(email, hashedPassword, verificationToken, 1);

  const accessToken = jwt.sign({ sub: email }, SECRET_KEY, { expiresIn: '30m' });
  res.json({ access_token: accessToken, token_type: 'bearer' });
});

app.post('/auth/login', async (req, res) => {
  const { email, password } = req.body;
  const db_user = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
  if (!db_user || !(await bcrypt.compare(password, db_user.password_hash))) {
    return res.status(401).json({ detail: 'Incorrect email or password' });
  }
  const accessToken = jwt.sign({ sub: email }, SECRET_KEY, { expiresIn: '30m' });
  res.json({ access_token: accessToken, token_type: 'bearer' });
});

app.post('/auth/verify-email', (req, res) => {
  const { token } = req.body;
  const db_user = db.prepare('SELECT * FROM users WHERE verification_token = ?').get(token);
  if (!db_user) {
    return res.status(404).json({ detail: 'Invalid verification token' });
  }
  db.prepare('UPDATE users SET email_verified = 1, verification_token = NULL WHERE id = ?').run(db_user.id);
  res.json({ message: 'Email verified' });
});

app.post('/auth/forgot-password', (req, res) => {
  const { email } = req.body;
  const db_user = db.prepare('SELECT * FROM users WHERE email = ?').get(email);
  if (db_user) {
    const resetToken = uuidv4();
    db.prepare('UPDATE users SET reset_token = ? WHERE id = ?').run(resetToken, db_user.id);
    // In a real app, send email here
  }
  res.json({ message: 'If account exists, reset email sent' });
});

app.post('/auth/reset-password', async (req, res) => {
  const { token, new_password } = req.body;
  const db_user = db.prepare('SELECT * FROM users WHERE reset_token = ?').get(token);
  if (!db_user) {
    return res.status(404).json({ detail: 'Invalid reset token' });
  }
  const hashedPassword = await bcrypt.hash(new_password, 10);
  db.prepare('UPDATE users SET password_hash = ?, reset_token = NULL WHERE id = ?').run(hashedPassword, db_user.id);
  res.json({ message: 'Password reset successful' });
});

app.get('/auth/me', authenticateToken, (req, res) => {
  const db_user = db.prepare('SELECT email, email_verified FROM users WHERE email = ?').get(req.user.sub);
  if (!db_user) {
    return res.status(404).json({ detail: 'User not found' });
  }
  res.json({ email: db_user.email, email_verified: !!db_user.email_verified });
});

app.listen(PORT, () => {
  console.log(`Auth service listening on port ${PORT}`);
});
