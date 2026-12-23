"""As somas do Painel saem arredondadas para centavos."""

import pandas as pd

from gastospoliticos.site.dados import Painel, centavos


def test_centavos():
    assert 0.1 + 0.2 != 0.3
    assert centavos(0.1 + 0.2) == 0.3


def test_somas_do_painel_sem_residuo_de_float():
    deputados = pd.DataFrame([{
        "id": 1, "nome": "Ana", "siglaPartido": "PA", "siglaUf": "SP",
        "urlFoto": "", "email": "",
    }])
    # 0,10 + 0,20 + 0,70 em float soma 0.9999999999999999.
    gastos = pd.DataFrame([
        {
            "idDeputado": 1, "ano": 2026, "mes": mes, "valorDocumento": valor,
            "valorGlosa": 0.0, "dataDocumento": f"2026-{mes:02d}-10",
            "tipoDespesa": "TELEFONIA", "nomeFornecedor": "Tele", "urlDocumento": None,
        }
        for mes, valor in ((1, 0.1), (2, 0.2), (3, 0.7))
    ])
    painel = Painel(deputados, gastos)

    (dep,) = painel.lista_deputados()
    assert dep["total_ano"] == 1.0
    assert dep["total_legislatura"] == 1.0
    assert painel.total_ano == 1.0
    assert painel.por_tipo() == [("Telefonia", 1.0)]
    (pagina,) = painel.paginas_deputados()
    assert pagina.total_ano == 1.0
    assert pagina.por_ano == [(2026, 1.0, True)]
