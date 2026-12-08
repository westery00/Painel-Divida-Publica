# Painel da Dívida Pública Líquida

Painel interativo (Python, Pandas, Plotly e Streamlit) que **destrincha a dívida pública líquida**
por setor e responde a três perguntas:

| Pergunta | Onde responde |
|---|---|
| **De onde vem a dívida?** | aba *De onde vem*: cascata da composição, rosca do grupo e evolução anual por setor |
| **Qual setor mais contribui?** | aba *Qual setor contribui*: ranking, participação no total ao longo do tempo, quem ganhou/perdeu peso |
| **Por que a dívida aumentou?** | aba *Por que aumentou*: cascata da variação por setor, dívida × PIB, variação em 12 meses e mapa de calor anual |

A aba *Visão geral* resume as três respostas em texto calculado dos dados e a aba *Dados e metodologia* traz
a tabela e a explicação dos conceitos.

**Fonte dos dados:** Banco Central do Brasil (Portal de Dados Abertos, https://dadosabertos.bcb.gov.br).

## Dado em foco

Na barra lateral, **Dado em foco** controla o painel inteiro:

- **Geral** usa todos os dados: o consolidado e todos os setores.
- **Um setor** (Governo Federal, Governos Estaduais, Governos Municipais, Empresas Estatais ou Banco Central)
  mostra só uma parte dos dados. Indicadores, textos e gráficos passam a falar dele: o setor aparece em
  destaque e os demais ficam apagados.

Gráficos que não fazem sentido para o setor escolhido simplesmente não aparecem (por exemplo, o crescimento
percentual do Banco Central, cuja dívida é negativa); os vizinhos ocupam o espaço.

## Abrir sem digitar comandos

**Acesso direto recomendado:** baixe `Painel-Divida-Publica.html` (no GitHub, use **Download raw file**) e abra o arquivo salvo no navegador. Ele contém dados, seleção de período e setor, gráficos, tabela e exportação CSV. Funciona offline. A aplicação Streamlit completa continua disponível pelas opções abaixo.

**Pelo navegador:** [Abrir no GitHub Codespaces](https://codespaces.new/westery00/Painel-Divida-Publica). Entre na sua conta GitHub e crie o codespace. Na primeira abertura, aguarde a preparação do ambiente. Se o navegador não abrir o painel automaticamente, abra a aba **Ports / Portas** e clique no ícone de globo da porta **8501**. Ao terminar, pare o codespace pelo menu do GitHub.

**No Windows:** baixe o projeto em **Code → Download ZIP**, extraia a pasta inteira e dê dois cliques em **Abrir-Painel.cmd**. O atalho usa Python 3 (recomendado: 3.12), prepara um ambiente próprio e abre o painel no navegador. Se precisar instalar o Python, o atalho abre a página de download. A primeira preparação requer internet. Nas próximas aberturas, os dados e as dependências ficam no computador. Feche a janela do painel para encerrar o servidor local.

## Executar pelo terminal

```bash
pip install -r requirements.txt
streamlit run src/main.py
```

Execute a partir da raiz do projeto. Para conferir os cálculos: `python test/verificar_analise.py`.

## Estrutura

```
dados/
  porcentagem/   10 séries mensais (CSV: data;valor), em % do PIB
  real/           9 séries mensais (CSV: data;valor), em R$ milhões
src/
  config.py           caminhos, nome de cada série, unidades, estrutura da dívida, focos e eventos de contexto
  fonte_dados.py      FonteDados      lê os CSVs e devolve um único DataFrame
  analisador_dados.py AnalisadorDados limpeza e ferramentas gerais (filtros, agrupamentos, indicadores)
  analise_divida.py   AnaliseDivida   responde às 3 perguntas, para o Geral e para cada setor
  indicador.py        formatadores pt-BR (R$ 9,38 tri, +39,5 p.p.) e classes Indicador
  tema.py             paleta, CSS e blocos de HTML (cartões, cabeçalho, legenda)
  visualizador.py     Visualizador    cria os gráficos Plotly
  dashboard.py        Dashboard       monta as abas usando as classes acima
  main.py             ponto de entrada
test/
  verificar_analise.py   confere os números da análise com os CSVs reais
.streamlit/config.toml   tema escuro nativo do Streamlit
```

```
FonteDados ──► AnalisadorDados ──► AnaliseDivida ──► Dashboard ──► Visualizador (gráficos)
 (CSV → df)    (limpa, filtra)     (3 perguntas)      (abas)   └──► tema, indicador (visual e formatos)
```

## Conceitos usados

- **Tabela larga (pivot).** Uma linha por mês e uma coluna por setor. Facilita somar setores, calcular
  participações e diferenças entre datas.
- **Período comum.** Só entram os meses em que todas as séries existem, nas duas medidas; assim as partes
  fecham com o total e % do PIB e R$ falam do mesmo intervalo.
- **Janela de análise.** A variação de "2014 a 2026" é medida de dez/2013 a set/2026 (fim de ano contra
  fim de ano), a mesma lógica de "variação no ano".
- **Cascata (waterfall) com barras flutuantes.** Cada barra começa onde a anterior terminou (`base` + altura).
  Foi feita à mão, e não com `go.Waterfall`, para dar uma cor a cada barra e assim realçar o dado em foco.
  É a escolha certa aqui porque o Banco Central tem dívida **negativa**, o que impede gráficos de fatias.
- **PIB implícito.** PIB = dívida em R$ ÷ (dívida em % do PIB ÷ 100). Os valores obtidos (R$ 5,78 tri em
  dez/2014, R$ 7,39 tri em dez/2019) coincidem com o PIB nominal divulgado, o que confirma as unidades.
- **Crescimento composto (CAGR).** `(final ÷ inicial) ^ (12 ÷ meses) − 1`: a taxa anual constante que
  leva do valor inicial ao final. Compara o ritmo da dívida com o do PIB nominal.
- **Cartões que podem não existir.** Cada gráfico é montado por um método `_c_*` que devolve um `Cartao`
  pronto ou `None` (quando não se aplica ao dado em foco). Uma única função (`_linha`) descarta os `None`
  e reparte a largura entre os que sobraram.
- **Template Method nos indicadores.** `Indicador.formatar_valor()` trata valores ausentes ("n/d") e delega
  a formatação às subclasses (`IndicadorMonetario`, `IndicadorPercentual`).
- **Visual por CSS.** Os cartões usam `st.container(key="card_...")`: o Streamlit transforma a `key` numa
  classe CSS (`st-key-card_...`), estilizada em `tema.py`. Os blocos de HTML são escritos em uma linha e o
  `$` é escapado, porque o Markdown do Streamlit trataria `$...$` como fórmula e linhas indentadas como código.
  O CSS não troca a fonte dos elementos do Streamlit, pois os ícones dele (setas, etc.) são uma fonte
  especial e mudar a fonte faz o nome do ícone aparecer como texto.
- **Legenda da rosca em HTML.** Em vez de depender do posicionamento da legenda do Plotly, a legenda é
  desenhada abaixo do gráfico, no cartão.
- **Números em português.** `separators=",."` no layout do Plotly: decimal com vírgula e milhar com ponto.

## Sobre os dados

As séries se sobrepõem (diferença máxima de 0,02 p.p. nos dados): Setor Público Consolidado = Governo Federal
+ Governos Estaduais + Governos Municipais + Empresas Estatais + Banco Central. Por isso totais e partes
nunca são somados juntos. As faixas de eventos nos gráficos de linha (crise global, recessão, pandemia) são
contexto e não fazem parte dos CSVs.

Para incluir um novo CSV, adicione-o em `SERIES` no arquivo `src/config.py`. O formato esperado é o dos
arquivos atuais: separador `;`, colunas `data` e `valor`, datas `dd/mm/aaaa` e decimal com vírgula.

## Cobertura e atualização

Execute `python scripts/atualizar.py` para baixar do SGS os saldos por setor, DBGG (13762), IPCA mensal (433), juros nominais (4616) e resultado primário (4649). A rotina verifica a continuidade mensal e reconcilia as partes com o consolidado antes de substituir os arquivos. O GitHub Actions também executa a coleta nos dias 1, 8, 15 e 22 na branch padrão. O painel funciona com os CSVs locais.

O gráfico histórico de fatores usa o PIB nominal implícito nos saldos da DLSP. Juros e resultado primário são divididos pelo PIB do mês. O efeito denominador aplica a mudança do inverso do PIB ao estoque do mês anterior. A parcela restante da variação do estoque inclui câmbio e outros ajustes. A cascata do boletim usa os fatores explicitamente destacados nas publicações mensais do BCB, com fonte por competência. Campos ausentes indicam fatores não discriminados.

A comparação em reais constantes aplica o IPCA acumulado até o último mês comum do recorte. A comparação anual usa dezembro como base e o mesmo mês final nos dois anos. Na aba de dados, consulte as competências e os códigos SGS ou baixe o recorte em CSV.
