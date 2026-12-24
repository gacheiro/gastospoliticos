"""Confere se a exportação da API veio completa antes de publicar o site.

Uso no workflow de atualização:

    # antes de exportar: grava as contagens dos CSVs atuais
    python .github/scripts/verificar_exportacao.py contar /tmp/contagens.json

    # depois de exportar: compara os CSVs novos com as contagens gravadas
    python .github/scripts/verificar_exportacao.py verificar /tmp/contagens.json

Se a API cair no meio da coleta, a exportação grava só parte dos dados.
Nesse caso ``verificar`` sai com erro e o workflow para antes do commit
e do build, mantendo no ar a última versão boa do site.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

DADOS = Path("dados")

# A Câmara tem 513 deputados; uma exportação saudável fica perto disso.
MINIMO_DEPUTADOS = 500
# As despesas só crescem ao longo da legislatura (correções retroativas
# existem, mas são pequenas). Cair abaixo de 95% do total anterior
# indica coleta incompleta, não correção.
FRACAO_MINIMA_DESPESAS = 0.95


def contar_linhas(caminho: Path) -> int:
    with open(caminho, newline="", encoding="utf-8") as arquivo:
        leitor = csv.reader(arquivo)
        next(leitor, None)  # cabeçalho
        return sum(1 for _ in leitor)


def contagens_atuais() -> dict:
    contagens = {
        "deputados": contar_linhas(DADOS / "deputados.csv"),
        "despesas": sum(
            contar_linhas(caminho) for caminho in sorted(DADOS.glob("gastos-*.csv"))
        ),
    }
    # O histórico existe a partir do PR do filtro de ano; antes dele,
    # a conferência simplesmente não inclui esse arquivo.
    historico = DADOS / "historico.csv"
    if historico.exists():
        contagens["historico"] = contar_linhas(historico)
    return contagens


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=["contar", "verificar"])
    parser.add_argument("arquivo", type=Path)
    args = parser.parse_args()

    if args.acao == "contar":
        contagens = contagens_atuais()
        args.arquivo.write_text(json.dumps(contagens), encoding="utf-8")
        print(f"Contagens atuais: {contagens}")
        return 0

    antes = json.loads(args.arquivo.read_text(encoding="utf-8"))
    agora = contagens_atuais()
    print(f"Antes: {antes}")
    print(f"Agora: {agora}")

    problemas = []
    if agora["deputados"] < MINIMO_DEPUTADOS:
        problemas.append(
            f"só {agora['deputados']} deputados exportados "
            f"(esperado pelo menos {MINIMO_DEPUTADOS})"
        )
    minimo_despesas = antes["despesas"] * FRACAO_MINIMA_DESPESAS
    if agora["despesas"] < minimo_despesas:
        problemas.append(
            f"despesas caíram de {antes['despesas']} para {agora['despesas']} "
            f"(mínimo aceitável: {minimo_despesas:.0f})"
        )
    if "historico" in antes and agora.get("historico", 0) < antes["historico"] * FRACAO_MINIMA_DESPESAS:
        problemas.append(
            f"histórico caiu de {antes['historico']} para {agora.get('historico', 0)}"
        )

    if problemas:
        for problema in problemas:
            print(f"ERRO: {problema}", file=sys.stderr)
        print(
            "Exportação considerada incompleta; site não será atualizado.",
            file=sys.stderr,
        )
        return 1

    print("Exportação completa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
