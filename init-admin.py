import os
from app.database import SessionLocal
from app.models import Usuario
from app.auth import hash_senha

def criar_admin():
    db = SessionLocal()
    try:
        email = os.getenv("ADMIN_EMAIL", "admin@suaempresa.com")
        senha = os.getenv("ADMIN_PASSWORD", "Mudar123!")
        if not db.query(Usuario).filter(Usuario.email == email).first():
            admin = Usuario(
                email=email,
                nome="Administrador",
                senha_hash=hash_senha(senha),
                perfil="admin",
                bases_permitidas=["CD", "TECA", "ADM"],
                ativo=True
            )
            db.add(admin)
            db.commit()
            print(f"Usuário admin criado: {email}")
        else:
            print("Usuário admin já existe.")
    finally:
        db.close()

if __name__ == "__main__":
    criar_admin()
