from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from backend.database.database import get_db
from backend.database.models import User

# Authentication configuration
SECRET_KEY = "+dVbmO4XKOaNOKbXUWXDbcENSNkDzVSS5RK0KEYC5f0="  # Secure JWT secret - must match auth service
ALGORITHM = "HS256"
security = HTTPBearer()

def verify_token(token: str) -> str:
    """Verify JWT token and return user email"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        return email
    except JWTError:
        raise credentials_exception

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    """Dependency to get current user from JWT token - returns email"""
    return verify_token(credentials.credentials)

def require_auth(credentials: HTTPAuthorizationCredentials = Depends(security)) -> int:
    """Dependency to require authentication - returns user ID"""
    email = verify_token(credentials.credentials)

    # Get user ID from database
    db = next(get_db())
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User not found or inactive")
        return user.id
    finally:
        db.close()

def get_current_user_details(user_id: int) -> User:
    """Get full user details by ID"""
    db = next(get_db())
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user
    finally:
        db.close()
