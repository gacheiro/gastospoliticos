"""Testes da leitura e escrita dos CSVs de gastos (um arquivo por ano)."""

import pandas as pd

from gastospoliticos.models import FonteDadosArquivo


def _gastos() -> pd.DataFrame:
    # Como vem da API: números como números, CNPJ e documento como texto.
    return pd.DataFrame(
        [
            _gasto(2, 2024, 5, 8, "00306597006995", "N/A", 120.5),
            _gasto(1, 2023, 3, 7, "02909646000111", "123", 400.0),
            _gasto(1, 2024, 1, 9, "00692418000107", "77", 99.99),
            _gasto(2, 2023, 12, 6, "11111111000111", "5", 10.0),
        ]
    )


def _gasto(id_dep, ano, mes, cod, cnpj, num, valor) -> dict:
    return {
        "ano": ano,
        "mes": mes,
        "tipoDespesa": "COMBUSTÍVEIS E LUBRIFICANTES.",
        "codDocumento": cod,
        "dataDocumento": f"{ano}-{mes:02d}-10T00:00:00",
        "numDocumento": num,
        "valorDocumento": valor,
        "urlDocumento": None,
        "nomeFornecedor": "Posto Exemplo",
        "cnpjCpfFornecedor": cnpj,
        "valorGlosa": 0.0,
        "numRessarcimento": 0,
        "parcela": 0,
        "idDeputado": id_dep,
    }


def _conteudo(tmp_path) -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted(tmp_path.glob("gastos-*.csv"))}


def test_um_arquivo_por_ano(tmp_path):
    fonte = FonteDadosArquivo(tmp_path)
    fonte.exportar_gastos(_gastos())
    assert list(_conteudo(tmp_path)) == ["gastos-2023.csv", "gastos-2024.csv"]
    df = fonte.obter_gastos()
    assert len(df) == 4
    assert sorted(df["ano"].unique()) == [2023, 2024]


def test_ordem_nao_depende_da_ordem_de_entrada(tmp_path):
    fonte = FonteDadosArquivo(tmp_path)
    fonte.exportar_gastos(_gastos())
    antes = _conteudo(tmp_path)
    fonte.exportar_gastos(_gastos().iloc[::-1])
    assert _conteudo(tmp_path) == antes


def test_reexportar_o_que_foi_lido_mantem_o_texto(tmp_path):
    # Zeros à esquerda, "N/A" e inteiros não podem mudar ao reler e regravar.
    fonte = FonteDadosArquivo(tmp_path)
    fonte.exportar_gastos(_gastos())
    antes = _conteudo(tmp_path)
    assert "00306597006995" in antes["gastos-2024.csv"]
    assert "N/A" in antes["gastos-2024.csv"]

    fonte.exportar_gastos(fonte.obter_gastos())
    assert _conteudo(tmp_path) == antes


def test_colunas_numericas_para_o_site(tmp_path):
    fonte = FonteDadosArquivo(tmp_path)
    fonte.exportar_gastos(_gastos())
    df = fonte.obter_gastos()
    assert df["valorDocumento"].sum() == 120.5 + 400.0 + 99.99 + 10.0
    assert df["cnpjCpfFornecedor"].tolist().count("00306597006995") == 1


def test_remove_anos_antigos_e_formato_antigo(tmp_path):
    fonte = FonteDadosArquivo(tmp_path)
    (tmp_path / "gastos-2019.csv").write_text("ano\n2019\n")
    _gastos().to_csv(tmp_path / "gastos.csv.gz", index=False)

    fonte.exportar_gastos(_gastos())
    assert not (tmp_path / "gastos-2019.csv").exists()
    assert not (tmp_path / "gastos.csv.gz").exists()


def test_le_formato_antigo_se_nao_houver_csv_por_ano(tmp_path):
    _gastos().to_csv(tmp_path / "gastos.csv.gz", index=False)
    df = FonteDadosArquivo(tmp_path).obter_gastos()
    assert len(df) == 4
    assert "00306597006995" in df["cnpjCpfFornecedor"].tolist()
