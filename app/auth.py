from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from app.config import get_settings
from app.database import get_db
from app.models import Usuario

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login", auto_error=False)

def hash_senha(senha: str) -> str:
    return pwd_context.hash(senha)

def verificar_senha(senha: str, senha_hash: str) -> bool:
    return pwd_context.verify(senha, senha_hash)

def criar_token(dados: dict, expiracao_minutos: int = None) -> str:
    expirar = datetime.utcnow() + timedelta(
        minutes=expiracao_minutos or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    dados.update({"exp": expirar})
    return jwt.encode(dados, settings.SECRET_KEY, algorithm="HS256")

def obter_usuario_atual(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        email = payload.get("sub")
        if not email:
            return None
    except JWTError:
        return None

    return db.query(Usuario).filter(Usuario.email == email, Usuario.ativo == True).first()

def requerer_login(usuario=Depends(obter_usuario_atual)):
    if not usuario:
        raise HTTPException(status_code=401, detail="Acesso negado. Faça login.")
    return usuario

def requerer_perfil(*perfis):
    def verificador(usuario: Usuario = Depends(requerer_login)):
        if usuario.perfil not in perfis:
            raise HTTPException(status_code=403, detail="Permissão insuficiente.")
        return usuario
    return verificador

def usuario_pode_acessar_base(usuario: Usuario, base: str) -> bool:
    if usuario.perfil == "admin":
        return True
    return base is None or base.upper() in (usuario.bases_permitidas or [])
