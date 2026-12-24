# Gastos dos Políticos

Site estático sobre os gastos dos deputados federais, com dados da
[API Dados Abertos da Câmara](https://dadosabertos.camara.leg.br/swagger/api.html).
As páginas são renderizadas com Jinja2 e publicadas no GitHub Pages.

## Desenvolvimento

O projeto usa [uv](https://docs.astral.sh/uv/).

```bash
uv sync                              # cria .venv e instala dependências (inclui dev)
uv run invoke exportar-dataframes    # baixa deputados e despesas para dados/
uv run invoke build                  # recria publish/ a partir de dados/
uv run invoke serve                  # serve o site em http://localhost:8000
uv run invoke gh-pages               # gera e publica no branch gh-pages
uv run invoke card <id>              # salva cards/<id>.png para o Instagram
```

### Onde fica cada coisa

- `gastospoliticos/`: código, templates (`site/templates/`) e CSS/JS
  (`site/static/`). É aqui que se edita o site.
- `dados/`: CSVs exportados da API (`deputados.csv` e um `gastos-<ano>.csv` por
  ano, em texto puro para o git guardar só o que muda). Entrada da build.
- `publish/`: saída da build, apagada e recriada a cada `build`. Não é
  versionada na main; o `gh-pages` a publica no branch de mesmo nome, que é o
  que o GitHub Pages serve. Os CSVs de `dados/` são copiados para
  `publish/dataframes/` para download.

A legislatura consultada fica em `LEGISLATURA_ATUAL`
(`gastospoliticos/apidadosabertos.py`) e deve ser atualizada quando uma nova
legislatura começar.
