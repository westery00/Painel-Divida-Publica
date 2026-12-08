# Painel da Dívida Pública Líquida

Dashboard em Streamlit para explorar a dívida líquida do setor público brasileiro. Escolha um período, uma medida (R$ ou % do PIB) e um setor na barra lateral. Para investigar uma alta, comece em **Visão geral** e abra **Por que aumentou** para comparar a contribuição dos setores com os fatores fiscais do período.

## Abrir sem digitar comandos

**Pelo navegador:** [Abrir no GitHub Codespaces](https://codespaces.new/westery00/Painel-Divida-Publica). Entre na sua conta GitHub e crie o codespace. Na primeira abertura, aguarde a preparação do ambiente. Se o navegador não abrir o painel automaticamente, abra a aba **Ports / Portas** e clique no ícone de globo da porta **8501**. Ao terminar, pare o codespace pelo menu do GitHub.

**No Windows:** baixe o projeto em **Code → Download ZIP**, extraia a pasta inteira e dê dois cliques em **Abrir-Painel.cmd**. O atalho usa Python 3 (recomendado: 3.12), prepara um ambiente próprio e abre o painel no navegador. Se precisar instalar o Python, o atalho abre a página de download. A primeira preparação requer internet. Nas próximas aberturas, os dados e as dependências ficam no computador. Feche a janela do painel para encerrar o servidor local.

## Executar pelo terminal

```bash
pip install -r requirements.txt
streamlit run src/main.py
```

Execute os comandos na raiz do projeto.

## O que consultar

| Aba | O que você encontra |
| --- | --- |
| Visão geral | Saldo, variação, destaques e evolução da série selecionada. |
| De onde vem | Composição do saldo por setor em cascata, evolução anual e detalhamento dos grupos disponíveis. |
| Quem concentra a dívida | Ranking, participação no consolidado e mudanças de participação. |
| Por que aumentou | Contribuição por setor, crescimento da dívida e do PIB, variação em 12 meses, mapa de calor e comparação de períodos equivalentes. No foco Geral, também há fatores fiscais mensais ou anuais, boletins do BCB e comparação entre dívida bruta e líquida. A comparação pelo IPCA mostra os saldos a preços do último mês disponível no recorte. |
| Dados e metodologia | Tabela do período, download em CSV, códigos SGS, cobertura e conceitos usados nos cálculos. |

Os gráficos têm eixos fixos. Para examinar um intervalo menor, ajuste os anos na barra lateral. No histórico de fatores, selecione **Mensal** para investigar um mês ou **Anual** para somar as contribuições. O asterisco identifica anos com menos de 12 meses na seleção.

## Como interpretar os números

- **Composição.** O consolidado soma governo federal, estados, municípios, empresas estatais e Banco Central. Um saldo negativo reduz o total. Governo geral e subdivisões das estatais são agregados intermediários.
- **Variação.** Uma passagem de 60% para 62% do PIB corresponde a uma alta de 2 pontos percentuais. A janela compara o último mês anterior ao primeiro ano selecionado com o último mês disponível do recorte. No início da série, o primeiro saldo disponível serve de base.
- **Fatores históricos.** O painel estima as contribuições de juros, resultado primário e variação do PIB nominal. A parcela restante entra em “Outros ajustes, inclusive câmbio”. A cascata mensal usa os valores discriminados no boletim oficial de cada competência.
- **Cobertura.** A comparação setorial usa meses comuns às séries nas duas medidas. A dívida bruta do governo geral (DBGG) e a dívida líquida do setor público (DLSP) têm abrangências institucionais diferentes. O gráfico compara as duas no intervalo em que ambas têm dados.

## Origem e atualização dos arquivos

| Arquivos | Conteúdo | Atualização |
| --- | --- | --- |
| `dados/porcentagem/` e `dados/real/` | 10 séries em % do PIB e 9 em R$ milhões | Coleta automática pelo SGS |
| `dados/macro/` | IPCA (433), DBGG (13762), juros nominais (4616), resultado primário (4649) e data de coleta | Mesma execução da coleta |
| [Boletins mensais](dados/boletins/mensal.csv) | Saldos, contribuições divulgadas e link da publicação por competência | Importação automática das notas mensais em PDF |

O [workflow de atualização](.github/workflows/series.yml) está configurado para os dias **1, 8, 15 e 22 às 12h15 UTC (9h15 em Brasília)** na branch padrão. Para acompanhar a última coleta ou iniciá-la manualmente, abra [Actions → Atualizar séries do Banco Central](https://github.com/westery00/Painel-Divida-Publica/actions/workflows/series.yml). O horário indica a coleta programada. A competência exibida depende da publicação dos dados pelo BCB.

A Visão geral mostra a competência comum das séries setoriais e a competência do último boletim. A rotina busca os PDFs seguintes em ordem. Se o documento previsto para o mês corrente ainda retornar 404, a coleta mantém a última nota disponível. Um formato de nota não reconhecido interrompe a publicação para revisão. Após a coleta, o workflow abre o painel e confere a competência mais recente antes do commit.

Em **Dados e metodologia → Histórico de atualizações**, consulte a data e hora de Brasília, o caminho e a ação de cada CSV criado ou modificado pela coleta. O histórico é acumulado em `dados/atualizacoes.csv` a partir da primeira alteração. Uma coleta que apenas renova a data de consulta mantém o histórico anterior.

Para atualizar uma cópia local, execute `python scripts/atualizar.py`. A rotina verifica a continuidade mensal das séries recebidas e reconcilia os componentes com o total antes de substituir os CSVs. O aplicativo lê os arquivos locais ao carregar os dados.

## Desenvolvimento e testes

A leitura dos arquivos começa em [fonte_dados.py](src/fonte_dados.py). Os cálculos setoriais ficam em [analise_divida.py](src/analise_divida.py), a decomposição fiscal em [fatores.py](src/fatores.py) e os códigos das séries em [series_sgs.py](src/series_sgs.py). A interface é montada em [dashboard.py](src/dashboard.py) e os gráficos em [visualizador.py](src/visualizador.py).

Na raiz do projeto, com as dependências instaladas:

```bash
python test/verificar_analise.py
python test/verificar_visual.py
python test/verificar_mes_recente.py
```

O primeiro teste verifica identidades contábeis e valores de referência no recorte histórico até setembro de 2026. O segundo abre o aplicativo em ambiente de teste e verifica as cinco abas, os eixos dos gráficos e a troca de frequência dos fatores.

Fonte primária: [Portal de Dados Abertos do Banco Central](https://dadosabertos.bcb.gov.br/).
