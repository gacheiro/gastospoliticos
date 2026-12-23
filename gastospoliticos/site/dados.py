"""Agregações dos dados de gastos usadas para gerar as páginas do site.

Tudo é calculado com pandas a partir dos DataFrames exportados da API,
uma única vez por build.
"""

import re
from dataclasses import dataclass, field

import pandas as pd

# Despesas acima deste valor entram em "Gastos mais recentes" na página inicial.
VALOR_MINIMO_RECENTES = 1000


def centavos(valor) -> float:
    """Arredonda uma soma para centavos.

    Somar floats deixa resíduos como 1142685.1300000001, que vazam para os
    atributos data-* e o JSON das páginas.
    """
    return round(float(valor), 2)


def preparar_gastos(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza o DataFrame bruto de despesas da API."""
    df = df.drop_duplicates().copy()
    # valorLiquido da API vem com sinal invertido; recalcula (ver models.Gasto).
    df["valor"] = (df["valorDocumento"] - df["valorGlosa"].fillna(0)).round(2)
    df["data"] = pd.to_datetime(df["dataDocumento"].str[:10], errors="coerce")
    df["tipo"] = df["tipoDespesa"].map(normalizar_tipo)
    df["fornecedor"] = df["nomeFornecedor"].fillna("").str.strip()
    df["url"] = df["urlDocumento"].where(df["urlDocumento"].notna(), None)
    return df


def normalizar_tipo(tipo: str) -> str:
    """'COMBUSTÍVEIS E LUBRIFICANTES.' -> 'Combustíveis e lubrificantes'."""
    tipo = str(tipo).strip().rstrip(".").strip()
    tipo = re.sub(r"\s*,\s*", ", ", tipo)  # "HOSPEDAGEM ,EXCETO" -> "HOSPEDAGEM, EXCETO"
    return tipo[:1].upper() + tipo[1:].lower()


@dataclass
class Ranking:
    titulo: str
    itens: list[dict]  # {"deputado": dict, "total": float}

    @property
    def maximo(self) -> float:
        return max((i["total"] for i in self.itens), default=0) or 1


@dataclass
class PaginaDeputado:
    deputado: dict
    ano: int  # ano exibido ao abrir a página (o filtro de ano troca no cliente)
    total_legislatura: float
    total_ano: float
    por_ano: list[tuple[int, float, bool]]  # (ano, total, estava em exercício)
    por_mes: list[tuple[int, float]]  # meses 1..12 do ano inicial
    por_tipo: list[tuple[str, float]]
    # Todos os tipos do deputado na legislatura; o índice é o id usado
    # nos filtros (estável entre anos, ao contrário da posição no ranking).
    tipos: list[str] = field(default_factory=list)
    # Agregações por ano (e "todos") para o filtro de ano atualizar
    # gráfico, categorias, total e posição sem recarregar a página.
    detalhes_por_ano: dict = field(default_factory=dict)
    despesas: list[dict] = field(default_factory=list)  # todos os anos


class Painel:
    """Calcula os números e listas exibidos no site."""

    def __init__(
        self,
        df_deputados: pd.DataFrame,
        df_gastos: pd.DataFrame,
        df_historico: pd.DataFrame | None = None,
    ):
        self.deputados = df_deputados.set_index("id", drop=False)
        self.gastos = preparar_gastos(df_gastos)
        self._exercicio = self._calcular_exercicio(df_historico)
        self.ano_atual = int(self.gastos["ano"].max())
        self._gastos_ano = self.gastos[self.gastos["ano"] == self.ano_atual]
        self._total_dep_leg = self.gastos.groupby("idDeputado")["valor"].sum()
        self._total_dep_ano = self._gastos_ano.groupby("idDeputado")["valor"].sum()
        self._total_dep_por_ano = {
            ano: df.groupby("idDeputado")["valor"].sum()
            for ano, df in self.gastos.groupby("ano")
        }
        self._posicoes_por_ano = {
            ano: self._posicoes(totais)
            for ano, totais in self._total_dep_por_ano.items()
        }
        self._posicoes_por_ano["todos"] = self._posicoes(self._total_dep_leg)

    def _posicoes(self, totais: pd.Series) -> dict:
        return {
            id_dep: posicao
            for posicao, id_dep in enumerate(
                sorted(
                    self.deputados.index,
                    key=lambda i: float(totais.get(i, 0)),
                    reverse=True,
                ),
                start=1,
            )
        }

    # --- Página inicial ---------------------------------------------------

    @property
    def total_legislatura(self) -> float:
        return centavos(self.gastos["valor"].sum())

    @property
    def total_ano(self) -> float:
        return centavos(self._gastos_ano["valor"].sum())

    @property
    def anos(self) -> list[int]:
        return sorted(int(a) for a in self.gastos["ano"].unique())

    def deputado(self, id_deputado: int) -> dict:
        d = self.deputados.loc[id_deputado]
        return {
            "id": int(d["id"]),
            "nome": d["nome"],
            "partido": d["siglaPartido"],
            "uf": d["siglaUf"],
            "foto": d["urlFoto"],
            "email": d["email"],
        }

    def _ranking(self, totais: pd.Series, titulo: str, n: int) -> Ranking:
        top = totais.sort_values(ascending=False).head(n)
        return Ranking(
            titulo,
            [{"deputado": self.deputado(i), "total": centavos(v)} for i, v in top.items()],
        )

    def ranking_ano(self, n: int = 10) -> Ranking:
        return self._ranking(self._total_dep_ano, str(self.ano_atual), n)

    def ranking_legislatura(self, n: int = 10) -> Ranking:
        inicio, fim = self.anos[0], self.anos[-1]
        return self._ranking(self._total_dep_leg, f"{inicio}–{fim}", n)

    def por_tipo(self, df: pd.DataFrame | None = None) -> list[tuple[str, float]]:
        df = self._gastos_ano if df is None else df
        s = df.groupby("tipo")["valor"].sum().sort_values(ascending=False)
        return [(t, centavos(v)) for t, v in s.items() if centavos(v) > 0]

    def recentes(self, n: int = 12) -> list[dict]:
        df = self.gastos[self.gastos["valor"] > VALOR_MINIMO_RECENTES]
        df = df.dropna(subset=["data"]).sort_values("data", ascending=False).head(n)
        return [
            {**self._despesa(r), "deputado": self.deputado(r["idDeputado"])}
            for r in df.to_dict(orient="records")
        ]

    # --- Lista de deputados -------------------------------------------------

    def lista_deputados(self) -> list[dict]:
        itens = []
        for id_dep in self.deputados.index:
            itens.append({
                **self.deputado(id_dep),
                "total_ano": centavos(self._total_dep_ano.get(id_dep, 0)),
                "total_legislatura": centavos(self._total_dep_leg.get(id_dep, 0)),
            })
        return sorted(itens, key=lambda d: d["total_ano"], reverse=True)

    @property
    def partidos(self) -> list[str]:
        return sorted(self.deputados["siglaPartido"].dropna().unique())

    @property
    def ufs(self) -> list[str]:
        return sorted(self.deputados["siglaUf"].dropna().unique())

    def _calcular_exercicio(self, df_historico) -> dict:
        """{(id_deputado, ano): estava em exercício naquele ano}.

        A partir do histórico da API (/deputados/{id}/historico): cada
        registro vale de dataHora até o registro seguinte, e só conta
        como exercício a situação "Exercício" (suplência, licença e
        afastamento ficam de fora). Um ano só conta como exercício com
        pelo menos 30 dias nessa situação: quem tomou posse e saiu de
        licença dois dias depois (ex.: ministro) não exerceu o ano.
        Sem histórico exportado, retorna vazio e nenhum ano é marcado
        como fora de exercício.
        """
        colunas = {"idDeputado", "dataHora", "situacao", "idLegislatura"}
        if df_historico is None or df_historico.empty or not colunas <= set(df_historico.columns):
            return {}
        legislatura = int(self.deputados["idLegislatura"].mode().iloc[0])
        hist = df_historico[df_historico["idLegislatura"] == legislatura].copy()
        hist["dataHora"] = pd.to_datetime(hist["dataHora"], errors="coerce")
        hist = hist.dropna(subset=["dataHora"]).sort_values("dataHora")

        exercicio = {}
        for id_dep, registros in hist.groupby("idDeputado"):
            registros = list(registros.itertuples())
            for ano in self.anos:
                inicio_ano = pd.Timestamp(ano, 1, 1)
                fim_ano = pd.Timestamp(ano + 1, 1, 1)
                dias = 0.0
                for i, r in enumerate(registros):
                    if not str(r.situacao).startswith("Exerc"):
                        continue
                    fim = (
                        registros[i + 1].dataHora
                        if i + 1 < len(registros)
                        else fim_ano
                    )
                    sobreposicao = min(fim, fim_ano) - max(r.dataHora, inicio_ano)
                    dias += max(sobreposicao.total_seconds(), 0) / 86400
                exercicio[(id_dep, ano)] = dias >= 30
        return exercicio

    def em_exercicio(self, id_deputado: int, ano: int, tem_despesas: bool) -> bool:
        # Despesa no ano prova exercício, mesmo se o histórico falhar.
        if tem_despesas:
            return True
        return self._exercicio.get((id_deputado, ano), True)

    # --- Página de cada deputado -------------------------------------------

    def posicao_no_ano(self, id_deputado: int, ano: int | str) -> int:
        """Posição no ranking de gastos do ano (ou "todos"); 1 = maior gasto."""
        return self._posicoes_por_ano[ano][id_deputado]

    def _detalhe_periodo(self, df: pd.DataFrame, id_dep, chave, tipos) -> dict:
        mensal = df.groupby("mes")["valor"].sum()
        return {
            "total": centavos(df["valor"].sum()),
            "n_despesas": len(df),
            "em_exercicio": True
            if chave == "todos"
            else self.em_exercicio(id_dep, chave, len(df) > 0),
            "posicao": self.posicao_no_ano(id_dep, chave),
            "por_mes": [[m, float(mensal.get(m, 0))] for m in range(1, 13)],
            "por_tipo": [
                [tipos.index(tipo), tipo, valor]
                for tipo, valor in self.por_tipo(df)
            ],
        }

    def paginas_deputados(self):
        """Gera uma PaginaDeputado por deputado, com todos os anos.

        A página abre no ano atual; o filtro de ano troca gráfico,
        categorias e tabela no cliente, a partir de detalhes_por_ano.
        """
        por_dep = dict(tuple(self.gastos.groupby("idDeputado")))
        for id_dep in self.deputados.index:
            df = por_dep.get(id_dep, self.gastos.iloc[0:0])
            df_ano = df[df["ano"] == self.ano_atual]
            mensal = df_ano.groupby("mes")["valor"].sum()
            anual = df.groupby("ano")["valor"].sum()
            tipos = list(
                df.groupby("tipo")["valor"].sum().sort_values(ascending=False).index
            )
            detalhes = {
                str(ano): self._detalhe_periodo(
                    df[df["ano"] == ano], id_dep, ano, tipos
                )
                for ano in self.anos
            }
            detalhes["todos"] = self._detalhe_periodo(df, id_dep, "todos", tipos)
            df = df.sort_values(["ano", "mes", "data"], ascending=False)
            yield PaginaDeputado(
                deputado=self.deputado(id_dep),
                ano=self.ano_atual,
                total_legislatura=centavos(df["valor"].sum()),
                total_ano=centavos(df_ano["valor"].sum()),
                por_ano=[
                    (
                        a,
                        centavos(anual.get(a, 0)),
                        self.em_exercicio(
                            id_dep, a, (df["ano"] == a).any()
                        ),
                    )
                    for a in self.anos
                ],
                por_mes=[(m, centavos(mensal.get(m, 0))) for m in range(1, 13)],
                por_tipo=self.por_tipo(df_ano),
                tipos=tipos,
                detalhes_por_ano=detalhes,
                despesas=[self._despesa(r) for r in df.to_dict(orient="records")],
            )

    @staticmethod
    def _despesa(r: dict) -> dict:
        data = r["data"]
        return {
            "data": None if pd.isna(data) else data.date(),
            "mes": int(r["mes"]),
            "ano": int(r["ano"]),
            "tipo": r["tipo"],
            "valor": float(r["valor"]),
            "fornecedor": r["fornecedor"],
            "url": r["url"],
        }
