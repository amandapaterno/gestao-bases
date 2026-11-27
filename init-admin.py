from app.database import Base, engine, SessionLocal
from app.models import Usuario
from app.auth import hash_senha
from app.config import ADMIN_EMAIL, ADMIN_PASSWORD

# Cria as tabelas no banco SQLite (se ainda não existirem)
Base.metadata.create_all(bind=engine)

# Abre uma sessão com o banco
db = SessionLocal()

# Verifica se já existe um admin com esse e-mail
admin_existente = db.query(Usuario).filter(Usuario.email == ADMIN_EMAIL).first()

if not admin_existente:
    # Cria o administrador inicial
    admin = Usuario(
        email=ADMIN_EMAIL,
        senha_hash=hash_senha(ADMIN_PASSWORD),
        nivel_acesso="admin"
    )
    db.add(admin)
    db.commit()
    print("Administrador criado com sucesso!")
    print(f"E-mail: {ADMIN_EMAIL}")
    print("Senha: a que você colocou no arquivo .env")
else:
    print("Administrador já existe. Nenhuma alteração foi feita.")

# Fecha a sessão
db.close()
