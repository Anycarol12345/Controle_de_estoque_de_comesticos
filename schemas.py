from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class MarcaBase(BaseModel):
    nome: str

class MarcaResponse(MarcaBase):
    id: int
    ativo: int = 1

    class Config:
        from_attributes = True


class ProdutoBase(BaseModel):
    nome: str
    sku: str
    tipo_produto: str = "outro"
    marca_id: Optional[int] = None
    categoria: Optional[str] = None
    preco_custo: float
    preco_venda: float
    estoque_minimo: int = 5
    quantidade_estoque: int = 0
    concentracao: Optional[str] = None
    subfamilia: Optional[str] = None
    ocasiao: Optional[str] = None
    tipo_pele: Optional[str] = None
    acao_resultado: Optional[str] = None
    textura: Optional[str] = None
    cobertura: Optional[str] = None
    fundo_cor: Optional[str] = None
    tonalidade: Optional[str] = None
    linha: Optional[str] = None
    propriedades: Optional[str] = None
    detalhes: Optional[str] = None
    ingredientes: Optional[str] = None
    como_usar: Optional[str] = None

class ProdutoResponse(ProdutoBase):
    id: int
    data_cadastro: Optional[datetime] = None
    marca: Optional[MarcaResponse] = None

    class Config:
        from_attributes = True


class MovimentacaoBase(BaseModel):
    produto_id: int
    tipo: str
    quantidade: int
    lote: Optional[str] = None
    validade: Optional[str] = None
    observacao: Optional[str] = None

class MovimentacaoResponse(BaseModel):
    id: int
    produto_id: int
    tipo: str
    quantidade: int
    lote: Optional[str] = None
    validade: Optional[datetime] = None
    observacao: Optional[str] = None
    data: Optional[datetime] = None
    produto: Optional[ProdutoResponse] = None

    class Config:
        from_attributes = True


class EstatisticasResponse(BaseModel):
    total_produtos: int
    valor_total_estoque: float
    produtos_estoque_baixo: int


class RentabilidadeResponse(BaseModel):
    receita_total: float
    custo_total: float
    lucro_bruto: float
    margem_lucro: float


class VendasPorMarcaResponse(BaseModel):
    marca: str
    quantidade_vendida: int
    receita_total: float


class ProdutoMaisVendidoResponse(BaseModel):
    nome: str
    sku: str
    quantidade_vendida: int
    receita: float


class AlertaVencimentoResponse(BaseModel):
    produto_nome: str
    lote: Optional[str] = None
    validade: str
    quantidade: int
