import os
import uuid
import shutil
from datetime import datetime
from typing import List, Dict, Any
import pandas as pd
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException
from app.models import Custo, Importacao, Auditoria
from app.config import get_settings

settings = get_settings()
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

COLUNAS_ESPERADAS = [
    "Filial", "Data Lcto", "ITEM CONTA CONTÁBIL", "Numero Doc",
    "Moeda Lancto", "Tipo Lcto", "Cta Debito", "C Custo Deb", "Valor",
    "Hist Lanc", "Classificação Master", "Departamento", "Negócio",
    "P&L", "ANOMêS", "Nome Conta Contábil", "Fornecedor", "Clas1",
    "Clas2", "Clas3", "BASE", "TIPO"
]

COLUNAS_OBRIGATORIAS = ["ANOMêS", "Valor", "BASE", "TIPO"]

def salvar_arquivo_temporario(arquivo: UploadFile) -> tuple[str, str]:
    extensao = os.path.splitext(arquivo.filename or "")[1].lower()
    if extensao not in [".xlsx", ".xls"]:
        raise HTTPException(400, "Envie um arquivo Excel (.xlsx ou .xls)")
    
    nome_interno = f"{uuid.uuid4()}{extensao}"
    caminho = os.path.join(settings.UPLOAD_DIR, nome_interno)
    with open(caminho, "wb") as buffer:
        shutil.copyfileobj(arquivo.file, buffer)
    return caminho, nome_interno

def ler_excel(caminho: str) -> pd.DataFrame:
    try:
        df = pd.read_excel(caminho, dtype=str)
        return df
    except Exception as e:
        raise HTTPException(400, f"Erro ao ler Excel: {str(e)}")

def validar_preview(df: pd.DataFrame) -> Dict[str, Any]:
    erros = []
    colunas_faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]
    if colunas_faltantes:
        return {"valido": False, "erros": [{"erro": f"Colunas obrigatórias faltantes: {colunas_faltantes}"}]}

    total = len(df)
    competencias = set()

    for idx, row in df.iterrows():
        linha = idx + 2
        competencia = str(row.get("ANOMêS", "")).strip()
        if not competencia or competencia.lower() == "nan":
            erros.append({"linha": linha, "erro": "ANOMêS está vazio"})
        elif len(competencia) != 6 or not competencia.isdigit():
            erros.append({"linha": linha, "erro": f"ANOMêS '{competencia}' deve ter 6 dígitos (AAAAMM)"})
        else:
            competencias.add(f"{competencia[:4]}-{competencia[4:]}")

        base = str(row.get("BASE", "")).strip().upper()
        if base not in settings.ALLOWED_BASES:
            erros.append({"linha": linha, "erro": f"BASE '{base}' inválida. Use: CD, TECA ou ADM"})

        tipo = str(row.get("TIPO", "")).strip()
        if not tipo or tipo.lower() == "nan":
            erros.append({"linha": linha, "erro": "TIPO está vazio"})

        try:
            valor = float(str(row.get("Valor", "0")).replace(",", "."))
            if valor < 0:
                erros.append({"linha": linha, "erro": "Valor não pode ser negativo"})
        except ValueError:
            erros.append({"linha": linha, "erro": f"Valor '{row.get('Valor')}' não é numérico"})

    return {
        "valido": len(erros) == 0,
        "total_linhas": total,
        "erros": erros,
        "competencias_detectadas": sorted(competencias),
        "amostra": df.head(5).fillna("").to_dict(orient="records")
    }

def processar_importacao(caminho: str, competencia: str, usuario_id: int, db: Session, ip: str) -> Importacao:
    df = pd.read_excel(caminho, dtype=str)
    
    importacao = Importacao(
        competencia=competencia,
        usuario_id=usuario_id,
        nome_arquivo=os.path.basename(caminho),
        status="PROCESSANDO"
    )
    db.add(importacao)
    db.flush()

    try:
        db.query(Custo).filter(Custo.competencia == competencia).delete()

        sucesso = 0
        for _, row in df.iterrows():
            if str(row.get("BASE", "")).strip().upper() not in settings.ALLOWED_BASES:
                continue

            custo = Custo(
                importacao_id=importacao.id,
                competencia=competencia,
                filial=str(row.get("Filial", ""))[:100] or None,
                data_lcto=parse_data(row.get("Data Lcto")),
                item_conta_contabil=str(row.get("ITEM CONTA CONTÁBIL", ""))[:255] or None,
                numero_doc=str(row.get("Numero Doc", ""))[:100] or None,
                moeda_lancto=str(row.get("Moeda Lancto", ""))[:10] or None,
                tipo_lcto=str(row.get("Tipo Lcto", ""))[:100] or None,
                cta_debito=str(row.get("Cta Debito", ""))[:100] or None,
                centro_custo=str(row.get("C Custo Deb", ""))[:100] or None,
                valor=parse_valor(row.get("Valor")),
                hist_lanc=str(row.get("Hist Lanc", "")) or None,
                classificacao_master=str(row.get("Classificação Master", ""))[:100] or None,
                departamento=str(row.get("Departamento", ""))[:100] or None,
                negocio=str(row.get("Negócio", ""))[:100] or None,
                pl=str(row.get("P&L", ""))[:50] or None,
                nome_conta_contabil=str(row.get("Nome Conta Contábil", ""))[:255] or None,
                fornecedor=str(row.get("Fornecedor", ""))[:255] or None,
                clas1=str(row.get("Clas1", ""))[:100] or None,
                clas2=str(row.get("Clas2", ""))[:100] or None,
                clas3=str(row.get("Clas3", ""))[:100] or None,
                base=str(row.get("BASE", "")).strip().upper(),
                tipo=str(row.get("TIPO", "")).strip()[:100]
            )
            db.add(custo)
            sucesso += 1

        importacao.status = "PROCESSADO"
        importacao.linhas_total = len(df)
        importacao.linhas_sucesso = sucesso
        importacao.linhas_rejeitadas = len(df) - sucesso

        db.add(Auditoria(
            usuario_id=usuario_id,
            acao="IMPORTACAO_SUBSTITUICAO",
            competencia=competencia,
            detalhes={"linhas_total": len(df), "linhas_sucesso": sucesso, "arquivo": os.path.basename(caminho)},
            ip=ip
        ))

        db.commit()
    except Exception as e:
        db.rollback()
        try:
            db.query(Importacao).filter(Importacao.id == importacao.id).update({"status": "FALHA"})
            db.add(Auditoria(
                usuario_id=usuario_id,
                acao="IMPORTACAO_FALHA",
                competencia=competencia,
                detalhes={"erro": str(e)},
                ip=ip
            ))
            db.commit()
        except Exception:
            db.rollback()
        raise HTTPException(500, f"Erro na importação. Nenhum dado foi alterado: {str(e)}")
    finally:
        if os.path.exists(caminho):
            os.remove(caminho)

    return importacao

def parse_valor(valor):
    if pd.isna(valor):
        return 0
    s = str(valor).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0

def parse_data(data):
    if pd.isna(data) or str(data).strip() == "":
        return None
    try:
        return pd.to_datetime(data).date()
    except Exception:
        return None
