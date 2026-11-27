import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Pega a pasta onde o arquivo database.py está
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Define o caminho do banco de dados SQLite
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'gestao_bases.db')}")

# Cria a conexão com o banco
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# Cria a sessão para fazer consultas
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base para criar as tabelas
Base = declarative_base()
