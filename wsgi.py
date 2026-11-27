import sys
import os

# Adiciona a pasta do projeto no caminho do Python
project_home = os.path.dirname(os.path.abspath(__file__))
if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Importa a aplicação Flask
from app.main import app as application
