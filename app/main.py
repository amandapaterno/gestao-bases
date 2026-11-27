import os
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, Depends, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import engine, Base, get_db
from app.models import Usuario, Custo, Importacao, Auditoria
from app.auth import (
    hash_senha, verificar_senha, criar_token, obter_usuario_atual,
    requerer_login, requerer_perfil, usuario_pode_acessar_base
)
from app.import_service import (
    salvar_arquivo_temporario, ler_excel, validar_preview,
    processar_importacao
)
from app.config import get_settings

settings = get_settings()

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Portal de Custos Interno")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

def format_currency(value):
    s = f"{value:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

templates.env.filters["br_currency"] = format_currency

def obter_ip(request: Request) -> str:
    return request.client.host

@app.get("/", response_class=HTMLResponse)
def raiz(request: Request, usuario: Optional[Usuario] = Depends(obter_usuario_atual)):
    if not usuario:
        return RedirectResponse("/login")
    return RedirectResponse("/custos")

@app.get("/login", response_class=HTMLResponse)
def tela_login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    senha: str = Form(...),
    db: Session = Depends(get_db)
):
    usuario = db.query(Usuario).filter(Usuario.email == email, Usuario.ativo == True).first()
    if not usuario or not verificar_senha(senha, usuario.senha_hash):
        db.add(Auditoria(usuario_id=None, acao="LOGIN_FALHA", detalhes={"email": email}, ip=obter_ip(request)))
        db.commit()
        return RedirectResponse("/login?erro=1", status_code=302)

    token = criar_token({"sub": usuario.email})
    response = RedirectResponse("/custos", status_code=302)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    db.add(Auditoria(usuario_id=usuario.id, acao="LOGIN_SUCESSO", ip=obter_ip(request)))
    db.commit()
    return response

@app.get("/logout")
def logout(request: Request, usuario: Usuario = Depends(requerer_login), db: Session = Depends(get_db)):
    db.add(Auditoria(usuario_id=usuario.id, acao="LOGOUT", ip=obter_ip(request)))
    db.commit()
    response = RedirectResponse("/login")
    response.delete_cookie("access_token")
    return response

@app.get("/custos", response_class=HTMLResponse)
def listar_custos(
    request: Request,
    competencia: Optional[str] = None,
    base: Optional[str] = None,
    tipo: Optional[str] = None,
    fornecedor: Optional[str] = None,
    filial: Optional[str] = None,
    usuario: Usuario = Depends(requerer_login),
    db: Session = Depends(get_db)
):
    query = db.query(Custo)

    if usuario.perfil != "admin":
        query = query.filter(Custo.base.in_(usuario.bases_permitidas or []))

    if base:
        if not usuario_pode_acessar_base(usuario, base):
            raise HTTPException(403, "Você não tem acesso a esta base")
        query = query.filter(Custo.base == base.upper())

    if competencia:
        query = query.filter(Custo.competencia == competencia)
    if tipo:
        query = query.filter(Custo.tipo.ilike(f"%{tipo}%"))
    if fornecedor:
        query = query.filter(Custo.fornecedor.ilike(f"%{fornecedor}%"))
    if filial:
        query = query.filter(Custo.filial.ilike(f"%{filial}%"))

    custos = query.order_by(Custo.competencia.desc(), Custo.base).all()

    resumo = (
        db.query(Custo.base, func.sum(Custo.valor).label("total"))
        .filter(Custo.id.in_([c.id for c in custos]))
        .group_by(Custo.base)
        .all()
    )

    bases_disponiveis = usuario.bases_permitidas if usuario.perfil != "admin" else settings.ALLOWED_BASES

    return templates.TemplateResponse("custos.html", {
        "request": request,
        "usuario": usuario,
        "custos": custos,
        "resumo": resumo,
        "competencia": competencia,
        "base": base,
        "tipo": tipo,
        "fornecedor": fornecedor,
        "filial": filial,
        "bases_disponiveis": bases_disponiveis
    })

@app.get("/relatorios", response_class=HTMLResponse)
def relatorios(
    request: Request,
    competencia: Optional[str] = None,
    usuario: Usuario = Depends(requerer_login),
    db: Session = Depends(get_db)
):
    query = db.query(Custo.base, Custo.tipo, func.sum(Custo.valor).label("total"))
    if competencia:
        query = query.filter(Custo.competencia == competencia)
    if usuario.perfil != "admin":
        query = query.filter(Custo.base.in_(usuario.bases_permitidas or []))
    dados = query.group_by(Custo.base, Custo.tipo).order_by(Custo.base, Custo.tipo).all()

    totais_base_query = db.query(Custo.base, func.sum(Custo.valor).label("total"))
    if competencia:
        totais_base_query = totais_base_query.filter(Custo.competencia == competencia)
    if usuario.perfil != "admin":
        totais_base_query = totais_base_query.filter(Custo.base.in_(usuario.bases_permitidas or []))
    totais_base = totais_base_query.group_by(Custo.base).all()

    return templates.TemplateResponse("relatorios.html", {
        "request": request,
        "usuario": usuario,
        "competencia": competencia,
        "dados": dados,
        "totais_base": totais_base
    })

@app.get("/importar", response_class=HTMLResponse)
def tela_importar(
    request: Request,
    usuario: Usuario = Depends(requerer_perfil("admin", "analista"))
):
    return templates.TemplateResponse("importar.html", {"request": request, "usuario": usuario})

@app.post("/importar/preview")
def preview_importacao(
    request: Request,
    arquivo: UploadFile = File(...),
    usuario: Usuario = Depends(requerer_perfil("admin", "analista")),
    db: Session = Depends(get_db)
):
    caminho, nome = salvar_arquivo_temporario(arquivo)
    df = ler_excel(caminho)
    preview = validar_preview(df)

    importacao = Importacao(
        competencia=preview["competencias_detectadas"][0] if preview["competencias_detectadas"] else "",
        usuario_id=usuario.id,
        nome_arquivo=arquivo.filename,
        status="PREVIEW",
        detalhes={"arquivo_temp": caminho, "preview": preview}
    )
    db.add(importacao)
    db.commit()

    return templates.TemplateResponse("importar_preview.html", {
        "request": request,
        "usuario": usuario,
        "preview": preview,
        "preview_id": importacao.id,
        "nome_arquivo": arquivo.filename
    })

@app.post("/importar/confirmar")
def confirmar_importacao(
    request: Request,
    preview_id: int = Form(...),
    usuario: Usuario = Depends(requerer_perfil("admin", "analista")),
    db: Session = Depends(get_db)
):
    importacao = db.query(Importacao).filter(
        Importacao.id == preview_id,
        Importacao.usuario_id == usuario.id,
        Importacao.status == "PREVIEW"
    ).first()

    if not importacao or not importacao.detalhes or not importacao.detalhes.get("arquivo_temp"):
        raise HTTPException(400, "Pré-visualização não encontrada ou expirada.")

    caminho = importacao.detalhes["arquivo_temp"]
    if not os.path.exists(caminho):
        raise HTTPException(400, "Arquivo temporário expirado. Envie novamente.")

    competencia = importacao.competencia

    resultado = processar_importacao(
        caminho=caminho,
        competencia=competencia,
        usuario_id=usuario.id,
        db=db,
        ip=obter_ip(request)
    )

    return RedirectResponse(f"/custos?competencia={competencia}&msg=importado", status_code=302)

@app.get("/usuarios", response_class=HTMLResponse)
def listar_usuarios(
    request: Request,
    usuario: Usuario = Depends(requerer_perfil("admin")),
    db: Session = Depends(get_db)
):
    usuarios = db.query(Usuario).all()
    return templates.TemplateResponse("usuarios.html", {
        "request": request,
        "usuario": usuario,
        "usuarios": usuarios,
        "bases": settings.ALLOWED_BASES
    })

@app.post("/usuarios/criar")
def criar_usuario(
    request: Request,
    email: str = Form(...),
    nome: str = Form(...),
    perfil: str = Form(...),
    senha: str = Form(...),
    bases: list[str] = Form(default=[]),
    usuario_atual: Usuario = Depends(requerer_perfil("admin")),
    db: Session = Depends(get_db)
):
    if perfil not in ["admin", "analista", "visualizador"]:
        raise HTTPException(400, "Perfil inválido")
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(400, "E-mail já cadastrado")

    novo = Usuario(
        email=email,
        nome=nome,
        senha_hash=hash_senha(senha),
        perfil=perfil,
        bases_permitidas=[b.upper() for b in bases if b.upper() in settings.ALLOWED_BASES]
    )
    db.add(novo)
    db.add(Auditoria(usuario_id=usuario_atual.id, acao="USUARIO_CRIADO", detalhes={"email": email, "perfil": perfil}, ip=obter_ip(request)))
    db.commit()
    return RedirectResponse("/usuarios?msg=criado", status_code=302)

@app.post("/usuarios/{id}/resetar-senha")
def resetar_senha(
    request: Request,
    id: int,
    nova_senha: str = Form(...),
    usuario_atual: Usuario = Depends(requerer_perfil("admin")),
    db: Session = Depends(get_db)
):
    u = db.query(Usuario).filter(Usuario.id == id).first()
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    u.senha_hash = hash_senha(nova_senha)
    db.add(Auditoria(usuario_id=usuario_atual.id, acao="SENHA_RESETADA", detalhes={"alvo": u.email}, ip=obter_ip(request)))
    db.commit()
    return RedirectResponse("/usuarios?msg=senha", status_code=302)

@app.get("/auditoria", response_class=HTMLResponse)
def ver_auditoria(
    request: Request,
    usuario: Usuario = Depends(requerer_perfil("admin")),
    db: Session = Depends(get_db)
):
    logs = db.query(Auditoria).order_by(Auditoria.timestamp.desc()).limit(500).all()
    return templates.TemplateResponse("auditoria.html", {
        "request": request,
        "usuario": usuario,
        "logs": logs
    })

@app.get("/exportar/csv")
def exportar_csv(
    competencia: Optional[str] = None,
    base: Optional[str] = None,
    usuario: Usuario = Depends(requerer_login),
    db: Session = Depends(get_db)
):
    import csv
    from io import StringIO

    query = db.query(Custo)
    if base:
        if not usuario_pode_acessar_base(usuario, base):
            raise HTTPException(403)
        query = query.filter(Custo.base == base)
    if competencia:
        query = query.filter(Custo.competencia == competencia)
    if usuario.perfil != "admin":
        query = query.filter(Custo.base.in_(usuario.bases_permitidas or []))

    registros = query.all()

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Competência", "Base", "Tipo", "Fornecedor", "Valor", "Filial", "Centro Custo"])
    for c in registros:
        writer.writerow([c.competencia, c.base, c.tipo, c.fornecedor, float(c.valor), c.filial, c.centro_custo])

    return Response(
        content=buffer.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=custos.csv"}
    )
