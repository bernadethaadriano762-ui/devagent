from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base

import os

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./devagent.db')
debug = os.getenv('DB_DEBUG', 'False') == 'True'

if 'sqlite' in DATABASE_URL:
    engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False}, echo=debug)
else:  # assume postgres
    engine = create_engine(DATABASE_URL, echo=debug)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

if 'sqlite' in DATABASE_URL:
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
