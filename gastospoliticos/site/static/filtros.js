// Filtros client-side: o site é estático, então busca e filtros
// apenas escondem/mostram elementos já presentes na página.
(function () {
    "use strict";

    // Remove acentos e caixa para comparar nomes ("João" ~ "joao").
    function normalizar(texto) {
        return (texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
    }

    var moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

    // --- Lista de deputados: busca por nome, UF, partido e ordenação ---
    var lista = document.getElementById("lista-deputados");
    if (lista) {
        var busca = document.getElementById("busca-nome");
        var uf = document.getElementById("filtro-uf");
        var partido = document.getElementById("filtro-partido");
        var ordem = document.getElementById("ordem");
        var contagem = document.getElementById("contagem-deputados");
        var vazio = document.getElementById("lista-vazia");
        var itens = Array.prototype.slice.call(lista.children);

        // Preenche os filtros a partir da URL (?uf=SP&partido=PT&q=nome)
        var params = new URLSearchParams(location.search);
        if (params.get("q")) busca.value = params.get("q");
        if (params.get("uf")) uf.value = params.get("uf");
        if (params.get("partido")) partido.value = params.get("partido");

        function aplicar() {
            var q = normalizar(busca.value);
            var visiveis = 0;
            itens.forEach(function (li) {
                var ok = (!q || li.dataset.nome.indexOf(q) !== -1)
                    && (!uf.value || li.dataset.uf === uf.value)
                    && (!partido.value || li.dataset.partido === partido.value);
                li.hidden = !ok;
                if (ok) visiveis++;
            });
            contagem.textContent = visiveis + (visiveis === 1 ? " deputado" : " deputados");
            vazio.hidden = visiveis !== 0;

            var novos = new URLSearchParams();
            if (busca.value) novos.set("q", busca.value);
            if (uf.value) novos.set("uf", uf.value);
            if (partido.value) novos.set("partido", partido.value);
            var qs = novos.toString();
            history.replaceState(null, "", qs ? "?" + qs : location.pathname);
        }

        function ordenar() {
            var campo = ordem.value;
            itens.sort(function (a, b) {
                if (campo === "nome") return a.dataset.nome.localeCompare(b.dataset.nome);
                return parseFloat(b.dataset[campo]) - parseFloat(a.dataset[campo]);
            });
            itens.forEach(function (li) { lista.appendChild(li); });
        }

        [busca, uf, partido].forEach(function (el) { el.addEventListener("input", aplicar); });
        ordem.addEventListener("change", ordenar);
        aplicar();
    }

    // --- Página do deputado: filtra (ano, mês, tipo) e ordena as despesas ---
    var tabela = document.getElementById("tabela-despesas");
    if (tabela) {
        var ano = document.getElementById("filtro-ano");
        var mes = document.getElementById("filtro-mes");
        var tipo = document.getElementById("filtro-tipo");
        var ordemDespesas = document.getElementById("ordem-despesas");
        var total = document.getElementById("total-filtrado");
        var vazioTab = document.getElementById("tabela-vazia");
        var secaoDespesas = document.getElementById("despesas");
        var graficoMeses = document.getElementById("grafico-meses");
        var categoriasTipos = document.getElementById("categorias-tipos");
        var detalhes = JSON.parse(document.getElementById("detalhes-por-ano").textContent);
        var linhas = Array.prototype.slice.call(tabela.tBodies[0].rows);
        var botoesAno = Array.prototype.slice.call(document.querySelectorAll("[data-filtro-ano]"));
        // Botões do gráfico de meses e das categorias: atalhos para os selects.
        // São recriados a cada troca de ano, então as listas são relidas.
        var botoesMes = [], botoesTipo = [];

        var NOMES_MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
            "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
        var ABREV_MESES = ["jan", "fev", "mar", "abr", "mai", "jun",
            "jul", "ago", "set", "out", "nov", "dez"];

        // Mesmo formato compacto do servidor (utils.moeda_curta).
        function moedaCurta(valor) {
            var escalas = [[1e9, "bi"], [1e6, "mi"], [1e3, "mil"]];
            for (var i = 0; i < escalas.length; i++) {
                if (Math.abs(valor) >= escalas[i][0]) {
                    var numero = valor / escalas[i][0];
                    var casas = Math.abs(numero) < 100 ? 1 : 0;
                    return "R$ " + numero.toLocaleString("pt-BR", {
                        minimumFractionDigits: casas, maximumFractionDigits: casas
                    }) + " " + escalas[i][1];
                }
            }
            return moeda.format(valor);
        }

        function marcarAtivos(botoes, atributo, valor) {
            botoes.forEach(function (botao) {
                botao.setAttribute("aria-pressed", botao.dataset[atributo] === valor ? "true" : "false");
            });
        }

        function filtrarTabela() {
            var soma = 0, n = 0;
            linhas.forEach(function (tr) {
                var ok = (ano.value === "todos" || tr.dataset.ano === ano.value)
                    && (!mes.value || tr.dataset.mes === mes.value)
                    && (!tipo.value || tr.dataset.tipo === tipo.value);
                tr.hidden = !ok;
                if (ok) { soma += parseFloat(tr.dataset.valor); n++; }
            });
            total.textContent = n + (n === 1 ? " despesa" : " despesas") + " · " + moeda.format(soma);
            vazioTab.hidden = n !== 0;
            if (n === 0) {
                var detalhe = detalhes[ano.value];
                vazioTab.textContent = detalhe && !detalhe.em_exercicio
                    ? "Não estava em exercício em " + ano.value + ", por isso não há despesas neste ano."
                    : "Nenhuma despesa com esses filtros.";
            }
            marcarAtivos(botoesMes, "filtroMes", mes.value);
            marcarAtivos(botoesTipo, "filtroTipo", tipo.value);
        }

        function ordenarTabela() {
            var partes = ordemDespesas.value.split("-");
            var campo = partes[0], direcao = partes[1] === "asc" ? 1 : -1;
            linhas.sort(function (a, b) {
                var comparacao;
                if (campo === "valor") {
                    comparacao = parseFloat(a.dataset.valor) - parseFloat(b.dataset.valor);
                } else if (campo === "data") {
                    comparacao = a.dataset.data < b.dataset.data ? -1
                        : a.dataset.data > b.dataset.data ? 1 : 0;
                } else { // fornecedor ou tipo: texto da célula, sem acento/caixa
                    var coluna = campo === "fornecedor" ? 2 : 1;
                    comparacao = normalizar(a.cells[coluna].textContent)
                        .localeCompare(normalizar(b.cells[coluna].textContent));
                }
                // Desempate pela data mais recente.
                if (!comparacao && campo !== "data") {
                    return a.dataset.data < b.dataset.data ? 1
                        : a.dataset.data > b.dataset.data ? -1 : 0;
                }
                return comparacao * direcao;
            });
            linhas.forEach(function (tr) { tabela.tBodies[0].appendChild(tr); });
        }

        // Clicar no mês ou no tipo filtra; clicar de novo limpa o filtro.
        function alternarFiltro(select, valor) {
            select.value = select.value === valor ? "" : valor;
            filtrarTabela();
            secaoDespesas.scrollIntoView({ behavior: "smooth", block: "start" });
        }

        function ligarBotoes() {
            botoesMes = Array.prototype.slice.call(document.querySelectorAll("[data-filtro-mes]"));
            botoesTipo = Array.prototype.slice.call(document.querySelectorAll("[data-filtro-tipo]"));
            botoesMes.forEach(function (botao) {
                botao.addEventListener("click", function () {
                    alternarFiltro(mes, botao.dataset.filtroMes);
                });
            });
            botoesTipo.forEach(function (botao) {
                botao.addEventListener("click", function () {
                    alternarFiltro(tipo, botao.dataset.filtroTipo);
                });
            });
        }

        function renderizarMeses(detalhe) {
            var maximo = Math.max.apply(null, detalhe.por_mes.map(function (m) { return m[1]; }).concat([1]));
            graficoMeses.textContent = "";
            detalhe.por_mes.forEach(function (par) {
                var numeroMes = par[0], valor = par[1];
                var botao = document.createElement("button");
                botao.type = "button";
                botao.className = "mes";
                botao.dataset.filtroMes = numeroMes;
                botao.setAttribute("aria-pressed", "false");
                botao.disabled = !valor;
                botao.title = NOMES_MESES[numeroMes - 1] + ": " + moeda.format(valor)
                    + (valor ? " (clique para filtrar)" : "");
                var barra = document.createElement("span");
                barra.className = "mes__barra" + (valor ? "" : " mes__barra--vazia");
                barra.style.height = (valor / maximo * 100) + "%";
                barra.dataset.valor = ABREV_MESES[numeroMes - 1] + ": " + moeda.format(valor);
                var rotulo = document.createElement("span");
                rotulo.className = "mes__rotulo";
                rotulo.textContent = ABREV_MESES[numeroMes - 1];
                botao.appendChild(barra);
                botao.appendChild(rotulo);
                graficoMeses.appendChild(botao);
            });
        }

        function renderizarTipos(detalhe, rotuloAno) {
            categoriasTipos.textContent = "";
            if (!detalhe.por_tipo.length) {
                var vazio = document.createElement("p");
                vazio.className = "vazio";
                vazio.textContent = detalhe.em_exercicio
                    ? "Nenhum gasto registrado em " + rotuloAno + "."
                    : "Não estava em exercício em " + rotuloAno + ".";
                categoriasTipos.appendChild(vazio);
                return;
            }
            var maximo = detalhe.por_tipo[0][2] || 1;
            var lista = document.createElement("ul");
            lista.className = "categorias";
            detalhe.por_tipo.forEach(function (item) {
                var idTipo = item[0], nome = item[1], valor = item[2];
                var li = document.createElement("li");
                var botao = document.createElement("button");
                botao.type = "button";
                botao.className = "categoria";
                botao.dataset.filtroTipo = idTipo;
                botao.setAttribute("aria-pressed", "false");
                botao.title = "Filtrar despesas de " + nome;
                var rotulo = document.createElement("span");
                rotulo.textContent = nome;
                var barra = document.createElement("div");
                barra.className = "barra";
                barra.style.setProperty("--p", (valor / maximo * 100) + "%");
                var preenchimento = document.createElement("div");
                preenchimento.className = "barra__preenchimento";
                barra.appendChild(preenchimento);
                ["barra__valor", "barra__valor barra__valor--sobre"].forEach(function (classe) {
                    var texto = document.createElement("div");
                    texto.className = classe;
                    if (classe.indexOf("sobre") !== -1) texto.setAttribute("aria-hidden", "true");
                    texto.textContent = moedaCurta(valor);
                    barra.appendChild(texto);
                });
                botao.appendChild(rotulo);
                botao.appendChild(barra);
                li.appendChild(botao);
                lista.appendChild(li);
            });
            categoriasTipos.appendChild(lista);
        }

        function atualizarOpcoes(select, opcoes, rotuloTodos) {
            var anterior = select.value;
            select.textContent = "";
            var todos = document.createElement("option");
            todos.value = "";
            todos.textContent = rotuloTodos;
            select.appendChild(todos);
            opcoes.forEach(function (opcao) {
                var el = document.createElement("option");
                el.value = opcao[0];
                el.textContent = opcao[1];
                select.appendChild(el);
            });
            // Mantém o filtro se ele ainda existe no novo ano.
            select.value = opcoes.some(function (opcao) { return String(opcao[0]) === anterior; })
                ? anterior : "";
        }

        // Troca o ano: gráfico, categorias, totais e opções acompanham.
        function aplicarAno() {
            var detalhe = detalhes[ano.value];
            var rotuloAno = ano.value === "todos" ? "todos os anos" : ano.value;
            document.querySelectorAll("[data-ano-texto]").forEach(function (el) {
                el.textContent = rotuloAno;
            });
            document.getElementById("total-ano").textContent =
                detalhe.em_exercicio ? moeda.format(detalhe.total) : "—";
            document.getElementById("posicao-ano").textContent =
                detalhe.em_exercicio ? detalhe.posicao + "º" : "—";
            renderizarMeses(detalhe);
            renderizarTipos(detalhe, rotuloAno);
            atualizarOpcoes(mes, detalhe.por_mes
                .filter(function (par) { return par[1]; })
                .map(function (par) {
                    var nome = NOMES_MESES[par[0] - 1];
                    return [par[0], nome.charAt(0).toUpperCase() + nome.slice(1)];
                }), "Todos os meses");
            atualizarOpcoes(tipo, detalhe.por_tipo.map(function (item) {
                return [item[0], item[1]];
            }), "Todos os tipos");
            botoesAno.forEach(function (botao) {
                var ativo = botao.dataset.filtroAno === ano.value;
                botao.setAttribute("aria-pressed", ativo ? "true" : "false");
                botao.classList.toggle("anos__item--ativo", ativo);
            });
            ligarBotoes();
            filtrarTabela();
        }

        botoesAno.forEach(function (botao) {
            botao.addEventListener("click", function () {
                // Clicar no ano ativo volta para todos os anos.
                ano.value = ano.value === botao.dataset.filtroAno
                    ? "todos" : botao.dataset.filtroAno;
                aplicarAno();
            });
        });

        ano.addEventListener("change", aplicarAno);
        mes.addEventListener("change", filtrarTabela);
        tipo.addEventListener("change", filtrarTabela);
        ordemDespesas.addEventListener("change", ordenarTabela);
        ligarBotoes();
        filtrarTabela();
    }
})();
