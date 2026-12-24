"""Tarefas do projeto (invoke).

Fluxo: ``exportar-dataframes`` baixa os dados da API para ``dados/``;
``build`` lê ``dados/`` e recria ``publish/`` do zero (páginas, estáticos e
cópia dos CSVs para download); ``gh-pages`` publica ``publish/`` no branch
``gh-pages``. Só ``dados/`` é versionado na main; ``publish/`` é saída.
"""

import datetime
import functools
import http.server
import sys
import webbrowser
from pathlib import Path

from invoke import task

HERE = Path(__file__).parent

CONFIG = {
    # Diretório de saída do site (gerado pela build, não versionado na main)
    "deploy_path": HERE / "publish",
    # CSVs exportados da API: entrada da build, versionados na main
    "dados_path": HERE / "dados",
    # Configuração do GitHub Pages
    "github_remote": "upstream",
    "github_pages_branch": "gh-pages",
    "commit_message": f"'Publica site em {datetime.date.today().isoformat()}'",
    # Host e porta para `serve`
    "host": "localhost",
    "port": 8000,
}

OPEN_BROWSER_ON_SERVE = True


@task
def build(c):
    """Gera o site renderizando os templates Jinja2."""
    c.run(f"{sys.executable} -m gastospoliticos")


@task
def serve(c):
    """Serve o site em http://$HOST:$PORT/ (padrão: localhost:8000)."""
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler,
        directory=str(CONFIG["deploy_path"]),
    )

    class AddressReuseHTTPServer(http.server.ThreadingHTTPServer):
        allow_reuse_address = True

    server = AddressReuseHTTPServer((CONFIG["host"], CONFIG["port"]), handler)

    if OPEN_BROWSER_ON_SERVE:
        webbrowser.open("http://{host}:{port}".format(**CONFIG))

    sys.stderr.write("Servindo em {host}:{port} ...\n".format(**CONFIG))
    server.serve_forever()


@task
def reserve(c):
    """`build`, depois `serve`."""
    build(c)
    serve(c)


@task
def gh_pages(c):
    """Gera o site e publica no GitHub Pages."""
    build(c)
    c.run(
        "ghp-import -n -r {github_remote} -b {github_pages_branch} "
        "-m {commit_message} "
        "{deploy_path} -p".format(**CONFIG)
    )


@task
def card(c, id_deputado, chrome="google-chrome"):
    """Gera cards/<id>.png (1080x1350, para Instagram) a partir de publish/card/<id>.html.

    Rode `invoke build` antes. Usa o Chrome em modo headless.
    """
    pagina = CONFIG["deploy_path"] / "card" / f"{id_deputado}.html"
    if not pagina.exists():
        sys.exit(f"{pagina} não existe: rode `invoke build` (ou confira o id).")
    saida = HERE / "cards" / f"{id_deputado}.png"
    saida.parent.mkdir(exist_ok=True)
    # headless=old: no modo novo o viewport fica ~87px mais baixo que --window-size.
    # virtual-time-budget dá tempo para a foto (remota) carregar antes do print.
    c.run(
        f"{chrome} --headless=old --disable-gpu --hide-scrollbars "
        f"--window-size=1080,1350 --virtual-time-budget=10000 "
        f"--screenshot={saida} {pagina.resolve().as_uri()}",
        hide="err",
    )
    print(saida)


@task
def exportar_dataframes(c):
    """Baixa deputados e despesas da API e salva em CSV."""

    import pandas as pd

    from gastospoliticos.apidadosabertos import CamaraDadosAbertos
    from gastospoliticos.models import FonteDadosArquivo

    dados_dir = CONFIG["dados_path"]
    dados_dir.mkdir(parents=True, exist_ok=True)
    fonte_dados = FonteDadosArquivo(dados_dir)

    with CamaraDadosAbertos() as camara:
        dados_deputados = tuple(camara.buscar_deputados())
        dados_gastos = []
        dados_historico = []
        for i, dep in enumerate(dados_deputados, start=1):
            despesas = list(camara.buscar_despesas(dep["id"]))
            dados_gastos.extend(despesas)
            dados_historico.extend(camara.buscar_historico(dep["id"]))
            camara.logger.info(
                "[%d/%d] %s: %d despesas",
                i,
                len(dados_deputados),
                dep["nome"],
                len(despesas),
            )

    fonte_dados.exportar_deputados(pd.DataFrame(dados_deputados))
    fonte_dados.exportar_gastos(pd.DataFrame(dados_gastos))
    fonte_dados.exportar_historico(pd.DataFrame(dados_historico))
