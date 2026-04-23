from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from typing import List

from database import get_db
import models
from schemas import (
    MarcaBase, MarcaResponse,
    ProdutoBase, ProdutoResponse,
    MovimentacaoBase, MovimentacaoResponse,
    EstatisticasResponse, RentabilidadeResponse,
    VendasPorMarcaResponse, ProdutoMaisVendidoResponse,
    AlertaVencimentoResponse,
)

router = APIRouter(prefix="/api", tags=["API REST"])


# ── Produtos ──────────────────────────────────────────────

@router.get("/produtos", response_model=List[ProdutoResponse])
async def listar_produtos(db: Session = Depends(get_db)):
    produtos = db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).all()
    return produtos


@router.get("/produtos/{produto_id}", response_model=ProdutoResponse)
async def obter_produto(produto_id: int, db: Session = Depends(get_db)):
    produto = db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).filter(models.Produto.id == produto_id).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    return produto


@router.post("/produtos", response_model=ProdutoResponse)
async def criar_produto(produto: ProdutoBase, db: Session = Depends(get_db)):
    db_produto = models.Produto(**produto.model_dump())
    db.add(db_produto)
    db.commit()
    db.refresh(db_produto)
    return db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).filter(models.Produto.id == db_produto.id).first()


@router.put("/produtos/{produto_id}", response_model=ProdutoResponse)
async def atualizar_produto(produto_id: int, produto: ProdutoBase, db: Session = Depends(get_db)):
    db_produto = db.query(models.Produto).filter(models.Produto.id == produto_id).first()
    if not db_produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    PROTECTED_FIELDS = {"quantidade_estoque"}
    for key, value in produto.model_dump().items():
        if key not in PROTECTED_FIELDS:
            setattr(db_produto, key, value)
    db.commit()
    db.refresh(db_produto)
    return db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).filter(models.Produto.id == db_produto.id).first()


@router.delete("/produtos/{produto_id}")
async def deletar_produto(produto_id: int, db: Session = Depends(get_db)):
    db_produto = db.query(models.Produto).filter(models.Produto.id == produto_id).first()
    if not db_produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")
    db.delete(db_produto)
    db.commit()
    return {"detail": "Produto removido"}


# ── Marcas ────────────────────────────────────────────────

@router.get("/marcas", response_model=List[MarcaResponse])
async def listar_marcas(db: Session = Depends(get_db)):
    return db.query(models.Marca).filter(models.Marca.ativo == 1).all()


@router.post("/marcas", response_model=MarcaResponse)
async def criar_marca(marca: MarcaBase, db: Session = Depends(get_db)):
    db_marca = models.Marca(nome=marca.nome)
    db.add(db_marca)
    db.commit()
    db.refresh(db_marca)
    return db_marca


# ── Movimentações ─────────────────────────────────────────

@router.get("/movimentacoes", response_model=List[MovimentacaoResponse])
async def listar_movimentacoes(db: Session = Depends(get_db)):
    return db.query(models.Movimentacao).options(
        joinedload(models.Movimentacao.produto).joinedload(models.Produto.marca)
    ).order_by(desc(models.Movimentacao.data)).limit(100).all()


@router.post("/movimentacoes", response_model=MovimentacaoResponse)
async def criar_movimentacao(mov: MovimentacaoBase, db: Session = Depends(get_db)):
    produto = db.query(models.Produto).filter(models.Produto.id == mov.produto_id).first()
    if not produto:
        raise HTTPException(status_code=404, detail="Produto não encontrado")

    if mov.tipo not in ("entrada", "saida"):
        raise HTTPException(status_code=422, detail="Tipo deve ser 'entrada' ou 'saida'")

    if mov.tipo == "saida" and produto.quantidade_estoque < mov.quantidade:
        raise HTTPException(status_code=400, detail="Estoque insuficiente")

    validade = None
    if mov.validade:
        try:
            validade = datetime.strptime(mov.validade, "%Y-%m-%d")
        except ValueError:
            validade = None

    db_mov = models.Movimentacao(
        produto_id=mov.produto_id,
        tipo=mov.tipo,
        quantidade=mov.quantidade,
        lote=mov.lote,
        validade=validade,
        observacao=mov.observacao,
    )
    db.add(db_mov)

    if mov.tipo == "entrada":
        produto.quantidade_estoque += mov.quantidade
    else:
        produto.quantidade_estoque -= mov.quantidade

    db.commit()
    db.refresh(db_mov)
    return db.query(models.Movimentacao).options(
        joinedload(models.Movimentacao.produto).joinedload(models.Produto.marca)
    ).filter(models.Movimentacao.id == db_mov.id).first()


# ── Estatísticas ──────────────────────────────────────────

@router.get("/estatisticas", response_model=EstatisticasResponse)
async def obter_estatisticas(db: Session = Depends(get_db)):
    total_produtos = db.query(models.Produto).count()
    valor_total = db.query(
        func.sum(models.Produto.preco_venda * models.Produto.quantidade_estoque)
    ).scalar() or 0
    produtos_baixo = db.query(models.Produto).filter(
        models.Produto.quantidade_estoque <= models.Produto.estoque_minimo
    ).count()

    return EstatisticasResponse(
        total_produtos=total_produtos,
        valor_total_estoque=valor_total,
        produtos_estoque_baixo=produtos_baixo,
    )


# ── Alertas ───────────────────────────────────────────────

@router.get("/alertas/estoque-baixo", response_model=List[ProdutoResponse])
async def alertas_estoque_baixo(db: Session = Depends(get_db)):
    return db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).filter(
        models.Produto.quantidade_estoque <= models.Produto.estoque_minimo
    ).all()


@router.get("/alertas/vencimento", response_model=List[AlertaVencimentoResponse])
async def alertas_vencimento(db: Session = Depends(get_db)):
    data_limite = datetime.utcnow() + timedelta(days=30)
    movimentacoes = db.query(models.Movimentacao).options(
        joinedload(models.Movimentacao.produto)
    ).filter(
        models.Movimentacao.validade != None,
        models.Movimentacao.validade <= data_limite,
        models.Movimentacao.validade >= datetime.utcnow(),
    ).all()

    return [
        AlertaVencimentoResponse(
            produto_nome=m.produto.nome if m.produto else "Desconhecido",
            lote=m.lote,
            validade=m.validade.isoformat() if m.validade else "",
            quantidade=m.quantidade,
        )
        for m in movimentacoes
    ]


@router.get("/alertas/sem-movimentacao", response_model=List[ProdutoResponse])
async def alertas_sem_movimentacao(db: Session = Depends(get_db)):
    data_limite = datetime.utcnow() - timedelta(days=90)

    produtos_com_mov_recente = (
        db.query(models.Movimentacao.produto_id)
        .filter(models.Movimentacao.data >= data_limite)
        .distinct()
        .subquery()
    )

    return db.query(models.Produto).options(
        joinedload(models.Produto.marca)
    ).filter(
        ~models.Produto.id.in_(
            db.query(produtos_com_mov_recente.c.produto_id)
        )
    ).all()


# ── Relatórios ────────────────────────────────────────────

@router.get("/relatorios/vendas-por-marca", response_model=List[VendasPorMarcaResponse])
async def relatorio_vendas_por_marca(db: Session = Depends(get_db)):
    resultados = (
        db.query(
            models.Marca.nome.label("marca"),
            func.sum(models.Movimentacao.quantidade).label("quantidade_vendida"),
            func.sum(
                models.Movimentacao.quantidade * models.Produto.preco_venda
            ).label("receita_total"),
        )
        .join(models.Produto, models.Movimentacao.produto_id == models.Produto.id)
        .join(models.Marca, models.Produto.marca_id == models.Marca.id)
        .filter(models.Movimentacao.tipo == models.TipoMovimentacao.SAIDA)
        .group_by(models.Marca.nome)
        .all()
    )

    return [
        VendasPorMarcaResponse(
            marca=r.marca or "Sem marca",
            quantidade_vendida=r.quantidade_vendida or 0,
            receita_total=float(r.receita_total or 0),
        )
        for r in resultados
    ]


@router.get("/relatorios/produtos-mais-vendidos", response_model=List[ProdutoMaisVendidoResponse])
async def relatorio_produtos_mais_vendidos(db: Session = Depends(get_db)):
    resultados = (
        db.query(
            models.Produto.nome,
            models.Produto.sku,
            func.sum(models.Movimentacao.quantidade).label("quantidade_vendida"),
            func.sum(
                models.Movimentacao.quantidade * models.Produto.preco_venda
            ).label("receita"),
        )
        .join(models.Movimentacao)
        .filter(models.Movimentacao.tipo == models.TipoMovimentacao.SAIDA)
        .group_by(models.Produto.id)
        .order_by(desc("quantidade_vendida"))
        .limit(10)
        .all()
    )

    return [
        ProdutoMaisVendidoResponse(
            nome=r.nome,
            sku=r.sku,
            quantidade_vendida=r.quantidade_vendida or 0,
            receita=float(r.receita or 0),
        )
        for r in resultados
    ]


@router.get("/relatorios/rentabilidade", response_model=RentabilidadeResponse)
async def relatorio_rentabilidade(db: Session = Depends(get_db)):
    receita_total = db.query(
        func.sum(models.Produto.preco_venda * models.Produto.quantidade_estoque)
    ).scalar() or 0

    custo_total = db.query(
        func.sum(models.Produto.preco_custo * models.Produto.quantidade_estoque)
    ).scalar() or 0

    lucro_bruto = receita_total - custo_total
    margem_lucro = (lucro_bruto / receita_total * 100) if receita_total > 0 else 0

    return RentabilidadeResponse(
        receita_total=float(receita_total),
        custo_total=float(custo_total),
        lucro_bruto=float(lucro_bruto),
        margem_lucro=float(margem_lucro),
    )
