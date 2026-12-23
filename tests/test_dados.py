"""Testes das agregações da página do deputado (filtro de ano no cliente)."""

import pandas as pd

from gastospoliticos.site.dados import Painel


def _painel() -> Painel:
    deputados = pd.DataFrame(
        [
            {
                "id": 1,
                "nome": "Ana",
                "siglaPartido": "PA",
                "siglaUf": "SP",
                "urlFoto": "",
                "email": "ana@camara.leg.br",
                "idLegislatura": 57,
            },
            {
                "id": 2,
                "nome": "Beto",
                "siglaPartido": "PB",
                "siglaUf": "RJ",
                "urlFoto": "",
                "email": "beto@camara.leg.br",
                "idLegislatura": 57,
            },
        ]
    )
    gastos = pd.DataFrame(
        [
            # Ana: gastou mais em 2025, menos em 2026.
            _gasto(1, 2025, 3, 300.0),
            _gasto(1, 2026, 1, 100.0),
            # Beto: o inverso.
            _gasto(2, 2025, 3, 50.0),
            _gasto(2, 2026, 1, 400.0),
        ]
    )
    return Painel(deputados, gastos)


def _gasto(id_deputado: int, ano: int, mes: int, valor: float) -> dict:
    return {
        "idDeputado": id_deputado,
        "ano": ano,
        "mes": mes,
        "valorDocumento": valor,
        "valorGlosa": 0.0,
        "dataDocumento": f"{ano}-{mes:02d}-10",
        "tipoDespesa": "COMBUSTÍVEIS E LUBRIFICANTES.",
        "nomeFornecedor": "Posto Exemplo",
        "urlDocumento": None,
    }


def test_uma_pagina_por_deputado_com_todos_os_anos():
    paginas = list(_painel().paginas_deputados())
    assert [p.deputado["id"] for p in paginas] == [1, 2]
    ana = paginas[0]
    assert ana.ano == 2026  # abre no ano atual
    assert sorted(d["ano"] for d in ana.despesas) == [2025, 2026]


def test_detalhes_por_ano_e_todos():
    ana = next(iter(_painel().paginas_deputados()))
    detalhes = ana.detalhes_por_ano
    assert detalhes["2025"]["total"] == 300.0
    assert detalhes["2025"]["n_despesas"] == 1
    assert dict(detalhes["2025"]["por_mes"])[3] == 300.0
    assert detalhes["2026"]["total"] == 100.0
    assert detalhes["todos"]["total"] == 400.0
    assert detalhes["todos"]["n_despesas"] == 2
    # O id do tipo é o índice em p.tipos, estável entre anos.
    id_tipo, nome, valor = detalhes["2025"]["por_tipo"][0]
    assert ana.tipos[id_tipo] == nome
    assert valor == 300.0


def test_posicao_no_ano():
    painel = _painel()
    assert painel.posicao_no_ano(1, 2025) == 1
    assert painel.posicao_no_ano(1, 2026) == 2
    assert painel.posicao_no_ano(2, 2026) == 1
    assert painel.posicao_no_ano(2, "todos") == 1


def test_ano_fora_de_exercicio():
    # Ana só assumiu em 2026 (suplente); Beto estava afastado em 2025.
    historico = pd.DataFrame(
        [
            {"idDeputado": 1, "idLegislatura": 57, "situacao": "Suplência",
             "dataHora": "2023-02-01T00:00"},
            {"idDeputado": 1, "idLegislatura": 57, "situacao": "Exercício",
             "dataHora": "2026-01-15T00:00"},
            {"idDeputado": 2, "idLegislatura": 57, "situacao": "Exercício",
             "dataHora": "2023-02-01T00:00"},
            {"idDeputado": 2, "idLegislatura": 57, "situacao": "Afastado",
             "dataHora": "2024-06-01T00:00"},
            {"idDeputado": 2, "idLegislatura": 57, "situacao": "Exercício",
             "dataHora": "2026-01-10T00:00"},
            # Linha-artefato de outra legislatura: deve ser ignorada.
            {"idDeputado": 1, "idLegislatura": 58, "situacao": "Exercício",
             "dataHora": "2023-02-01T00:00"},
        ]
    )
    deputados = _painel().deputados.reset_index(drop=True)
    gastos = pd.DataFrame(
        [_gasto(1, 2026, 1, 100.0), _gasto(2, 2026, 1, 400.0),
         _gasto(2, 2025, 3, 50.0)]
    )
    painel = Painel(deputados, gastos, historico)
    ana, beto = list(painel.paginas_deputados())
    # Ana tem despesa em 2025 no fixture original? Não neste: só 2026.
    assert ana.detalhes_por_ano["2025"]["em_exercicio"] is False
    assert ana.detalhes_por_ano["2026"]["em_exercicio"] is True
    assert (2025, 0.0, False) in ana.por_ano
    # Beto estava afastado em 2025, mas tem despesa no ano: conta exercício.
    assert beto.detalhes_por_ano["2025"]["em_exercicio"] is True


def test_sem_historico_nenhum_ano_fora():
    ana = next(iter(_painel().paginas_deputados()))
    assert all(d["em_exercicio"] for d in ana.detalhes_por_ano.values())


def test_posse_e_licenca_dois_dias_depois_nao_conta():
    # Caso real (Paulo Pimenta): posse em 01/02/2023, licença de ministro
    # em 03/02/2023, reassunção em 14/01/2025.
    historico = pd.DataFrame(
        [
            {"idDeputado": 1, "idLegislatura": 57, "situacao": None,
             "dataHora": "2023-02-01T00:00"},
            {"idDeputado": 1, "idLegislatura": 57, "situacao": "Exercício",
             "dataHora": "2023-02-01T12:05"},
            {"idDeputado": 1, "idLegislatura": 57, "situacao": "Licença",
             "dataHora": "2023-02-03T10:12"},
            {"idDeputado": 1, "idLegislatura": 57, "situacao": "Exercício",
             "dataHora": "2025-01-14T13:23"},
        ]
    )
    deputados = _painel().deputados.reset_index(drop=True)
    gastos = pd.DataFrame(
        [_gasto(1, 2026, 1, 100.0), _gasto(2, 2023, 3, 50.0),
         _gasto(2, 2025, 3, 50.0),
         _gasto(2, 2026, 1, 400.0)]
    )
    painel = Painel(deputados, gastos, historico)
    ana = next(iter(painel.paginas_deputados()))
    assert ana.detalhes_por_ano["2023"]["em_exercicio"] is False
    assert ana.detalhes_por_ano["2025"]["em_exercicio"] is True
