from sqlalchemy import Column, Integer, String, Numeric, DateTime, Boolean, Text, Date, ForeignKey, ARRAY, JSON
from sqlalchemy.sql import func
from app.database import Base

class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    nome = Column(String(255), nullable=False)
    senha_hash = Column(String(255), nullable=False)
    perfil = Column(String(50), nullable=False, default="visualizador")
    bases_permitidas = Column(ARRAY(String), default=[])
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime(timezone=True), server_default=func.now())

class Custo(Base):
    __tablename__ = "custos"
    id = Column(Integer, primary_key=True, index=True)
    importacao_id = Column(Integer, ForeignKey("importacoes.id"), nullable=False)
    competencia = Column(String(7), nullable=False, index=True)
    filial = Column(String(100))
    data_lcto = Column(Date)
    item_conta_contabil = Column(String(255))
    numero_doc = Column(String(100))
    moeda_lancto = Column(String(10))
    tipo_lcto = Column(String(100))
    cta_debito = Column(String(100))
    centro_custo = Column(String(100))
    valor = Column(Numeric(15, 2), nullable=False)
    hist_lanc = Column(Text)
    classificacao_master = Column(String(100))
    departamento = Column(String(100))
    negocio = Column(String(100))
    pl = Column(String(50))
    nome_conta_contabil = Column(String(255))
    fornecedor = Column(String(255), index=True)
    clas1 = Column(String(100))
    clas2 = Column(String(100))
    clas3 = Column(String(100))
    base = Column(String(10), nullable=False, index=True)
    tipo = Column(String(100), nullable=False, index=True)
    criado_em = Column(DateTime(timezone=True), server_default=func.now())

class Importacao(Base):
    __tablename__ = "importacoes"
    id = Column(Integer, primary_key=True, index=True)
    competencia = Column(String(7), nullable=False, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    nome_arquivo = Column(String(255))
    linhas_total = Column(Integer, default=0)
    linhas_sucesso = Column(Integer, default=0)
    linhas_rejeitadas = Column(Integer, default=0)
    status = Column(String(50), default="PREVIEW")
    detalhes = Column(JSON)
    criado_em = Column(DateTime(timezone=True), server_default=func.now())

class Auditoria(Base):
    __tablename__ = "auditoria"
    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=True)
    acao = Column(String(100), nullable=False, index=True)
    competencia = Column(String(7), index=True)
    detalhes = Column(JSON)
    ip = Column(String(45))
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
