import os

# Pasta onde este arquivo config.py está (dentro de app/)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Chave secreta do Flask (usada para segurança de sessões)
# Se quiser mudar, edite o arquivo .env
SECRET_KEY = os.getenv("SECRET_KEY", "chave-secreta-padrao-mude-isso")

# Caminho do banco de dados SQLite
# O banco vai virar um arquivo chamado gestao_bases.db dentro da pasta app/
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(BASE_DIR, 'gestao_bases.db')}"
)

# Dados do primeiro administrador
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@suaempresa.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Mudar123!")

# Pasta onde os arquivos Excel enviados vão ficar temporariamente
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
