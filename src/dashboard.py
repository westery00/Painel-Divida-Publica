"""Camada de interface (Streamlit).

O Dashboard só apresenta: pede os números e textos à AnaliseDivida, os gráficos
ao Visualizador, o visual ao módulo ``tema`` e a formatação aos ``formatar_*``.

DADO EM FOCO. O usuário escolhe na barra lateral:
    Geral  -> usa todos os dados (o consolidado e todos os setores);
    setor  -> mostra só uma parte dos dados: todos os indicadores, textos e gráficos
              passam a falar desse setor, que aparece em destaque (os demais ficam apagados).

Cada gráfico é montado por um método ``_c_*`` que devolve um ``Cartao`` pronto, ou
``None`` quando o gráfico não faz sentido para o dado em foco (ex.: crescimento
percentual do Banco Central, cuja dívida é negativa). Cartões ``None`` somem da tela e
os vizinhos ocupam o espaço (veja ``_linha``).

Abas (cada uma responde a uma pergunta do projeto):
    Visão geral          -> resumo das três respostas e evolução no tempo
    De onde vem          -> composição da dívida por setor (origem)
    Qual setor contribui -> ranking e participação no total
    Por que aumentou     -> variação, quem puxou e ritmo da dívida vs. PIB
    Dados e metodologia  -> tabela e explicação dos conceitos
"""
from dataclasses import dataclass

import pandas as pd
import streamlit as st
from fatores import decompor
from series_sgs import PERCENTUAIS, MONETARIAS
from config import PASTA_DADOS

import tema
from analise_divida import COLUNAS, TOTAL, AnaliseDivida, Janela
from config import (COMPONENTES, ESTATAIS_DETALHE, EVENTOS, FOCOS, GERAL, ROTULOS_CURTOS,
                    ROTULOS_TIPO, TIPO_PORCENTAGEM, UNIDADES, serie_do_foco)
from indicador import (criar_indicador, formatar_medida, formatar_mes, formatar_numero,
                       formatar_percentual, formatar_pp, formatar_variacao)
from visualizador import Visualizador

METODOLOGIA = """
**Fonte dos dados.** Banco Central do Brasil (Portal de Dados Abertos, dadosabertos.bcb.gov.br).

**Dado em foco.** *Geral* usa todos os dados: o consolidado e todos os setores. Cada setor escolhido mostra
apenas uma parte dos dados, e todo o painel passa a falar dele: os indicadores, os textos e os gráficos,
nos quais o setor aparece em destaque e os demais ficam apagados. Gráficos que não fazem sentido para o setor
escolhido são escondidos (por exemplo, o crescimento percentual da dívida do Banco Central, que é negativa).

**O que é a dívida líquida.** É o saldo das dívidas das entidades públicas menos os seus ativos
financeiros (créditos). Como os ativos são descontados, o valor pode ser **negativo**: é o que
acontece com o Banco Central em boa parte do período (posição credora líquida).

**Como os setores se somam.** Setor público consolidado = governo federal + governos estaduais +
governos municipais + empresas estatais + Banco Central. Conferimos nos dados: a soma dos cinco
componentes reproduz o total, com diferenças apenas de arredondamento. O *governo geral* (federal +
estados + municípios) é uma soma intermediária. Por isso totais e partes nunca devem ser somados juntos.

**Duas medidas.** *% do PIB* (a dívida dividida pelo PIB dos últimos 12 meses) e *R$* (os CSVs trazem
milhões de reais; o painel abrevia para mi, bi e tri). Todas as análises usam apenas os meses em que
**todas** as séries existem nas duas medidas, para que as partes fechem com o total.

**Período e variação.** A variação de um período compara o último mês do ano anterior ao primeiro ano
escolhido com o último mês do último ano escolhido. Ex.: "2014 a 2026" mede de dez/2013 a set/2026. É a
mesma lógica de "variação no ano" (fim de ano contra fim de ano).

**PIB implícito.** Como temos a dívida em R$ e em % do PIB, o PIB sai da divisão: PIB = dívida em R$ ÷
(dívida em % do PIB ÷ 100). O resultado é compatível com o PIB nominal anual divulgado (por exemplo,
cerca de R$ 5,78 tri em dez/2014 e R$ 7,39 tri em dez/2019), o que confirma as unidades dos CSVs.

**Crescimento médio anual (CAGR).** É a taxa anual constante que levaria do valor inicial ao final:
`(final ÷ inicial) ^ (12 ÷ meses) − 1`. Compara-se o ritmo da dívida com o do PIB nominal: quando a dívida
cresce mais rápido que o PIB, a razão dívida/PIB sobe. Só é calculado para períodos de 12 meses ou mais e
para séries positivas.

**Como ler os gráficos.**
**Cascata:** cada barra soma (ou subtrai) à anterior até chegar ao total. **Mapa de calor:** cada célula é a
variação de um fim de ano ao seguinte; vermelho = a dívida subiu, verde = caiu; o contorno branco marca o
dado em foco. **Faixas sombreadas:** eventos de contexto (não fazem parte dos dados). **\\***: ano em
andamento, com o dado mais recente.

**Limitações.** O painel usa só a *dívida líquida* por setor. Ele mostra *quem* deve e *quanto cresceu*,
mas não decompõe o crescimento por fluxos (resultado primário, juros, câmbio), não separa dívida interna e
externa e não detalha por indexador ou detentor. Para isso seriam necessárias outras bases (veja o README).
"""


@dataclass(frozen=True)
class Selecao:
    """O que o usuário escolheu nos filtros."""
    tipo: str
    ano_ini: int
    ano_fim: int
    foco: str
    janela: Janela

    @property
    def unidade(self):
        return UNIDADES[self.tipo]

    @property
    def serie(self) -> str:
        """Série usada nos indicadores: o total (se Geral) ou o próprio setor."""
        return serie_do_foco(self.foco)

    @property
    def em_foco(self) -> bool:
        return self.foco != GERAL

    def destacada(self, categoria: str) -> bool:
        """Esta categoria está em destaque? No Geral, todas; num setor, só ele (e suas subdivisões)."""
        if not self.em_foco:
            return True
        return categoria == self.foco or (self.foco == "Empresas Estatais" and categoria in ESTATAIS_DETALHE)


@dataclass
class Cartao:
    """Um gráfico já pronto, com seu título, para ser desenhado dentro de um cartão."""
    nome: str
    titulo: str
    subtitulo: str
    fig: object
    nota: str = ""
    legenda: str = ""


class Dashboard:
    ABAS = ["📊 Visão geral", "🧭 De onde vem", "🏛️ Quem concentra a dívida",
            "📈 Por que aumentou", "🗂️ Dados e metodologia"]

    def __init__(self, analise: AnaliseDivida, visualizador: Visualizador):
        self.analise = analise
        self.visualizador = visualizador

    @staticmethod
    def configurar_pagina():
        """Deve ser a primeira chamada ao Streamlit em cada execução."""
        st.set_page_config(page_title="Dívida Pública Líquida", page_icon="📊", layout="wide")
        st.markdown(tema.css(), unsafe_allow_html=True)

    # ============================================================= componentes
    @staticmethod
    def _cartao(nome: str):
        """Cartão arredondado. A key vira uma classe CSS (st-key-card_*) estilizada em tema.py."""
        return st.container(border=True, key=f"card_{nome}")

    @staticmethod
    def _titulo(titulo: str, subtitulo: str = ""):
        st.markdown(tema.html_titulo_cartao(titulo, subtitulo), unsafe_allow_html=True)

    @staticmethod
    def _grafico(fig, chave: str):
        st.plotly_chart(fig, key=f"graf_{chave}", theme=None, config={"displayModeBar": False, "scrollZoom": False,
                                                        "doubleClick": False})

    @staticmethod
    def _texto(markdown: str):
        st.markdown(tema.escapar_cifrao(markdown), unsafe_allow_html=True)

    @staticmethod
    def _cor_variacao(valor: float) -> str:
        """Dívida subindo é vermelho; descendo, verde."""
        return tema.VERMELHO if valor > 0 else tema.VERDE

    @staticmethod
    def _cor(sel: Selecao, categoria: str) -> str:
        """Cor da categoria; apagada se não for o dado em foco."""
        cor = tema.CORES_CATEGORIA[categoria]
        return cor if sel.destacada(categoria) else tema.esmaecer(cor)

    def _linha(self, cartoes: list, larguras: list | None = None):
        """Desenha uma linha de cartões, ignorando os None (gráficos que não se aplicam).

        Se sobrar só um, ele ocupa a largura toda; as proporções só valem quando todos aparecem.
        """
        cartoes = [c for c in cartoes if c is not None]
        if not cartoes:
            return
        proporcao = larguras if larguras and len(larguras) == len(cartoes) else len(cartoes)
        for coluna, c in zip(st.columns(proporcao), cartoes):
            with coluna, self._cartao(c.nome):
                self._titulo(c.titulo, c.subtitulo)
                self._grafico(c.fig, c.nome)
                if c.legenda:
                    st.markdown(c.legenda, unsafe_allow_html=True)
                if c.nota:
                    st.caption(c.nota)

    @staticmethod
    def _complemento(sel: Selecao) -> str:
        return f" · em destaque: {sel.foco}" if sel.em_foco else ""

    # =============================================================== cabeçalho
    def render_cabecalho(self, ultima_data=None, foco=None):
        atualizado = f"Dados até {formatar_mes(ultima_data)}" if ultima_data is not None else ""
        st.markdown(tema.html_cabecalho(
            "📊 Painel da Dívida Pública Líquida",
            "De onde vem, quem mais contribui e por que aumentou", atualizado, foco or ""),
            unsafe_allow_html=True)

    # ================================================================== filtros
    def filtros(self):
        """Barra lateral. Devolve a Selecao, ou None se não houver dados nos anos escolhidos."""
        st.sidebar.markdown("## Filtros")
        tipo = st.sidebar.radio("Medida", self.analise.tipos(), format_func=ROTULOS_TIPO.get)

        primeiro, ultimo = self.analise.anos()
        if primeiro == ultimo:
            ano_ini = ano_fim = primeiro
        else:
            ano_ini, ano_fim = st.sidebar.slider("Período (anos)", primeiro, ultimo, (primeiro, ultimo))

        foco = st.sidebar.selectbox(
            "Dado em foco", FOCOS,
            help="Geral usa todos os dados. Cada setor mostra só uma parte, e todo o painel passa a "
                 "falar dele.")

        janela = self.analise.janela(tipo, ano_ini, ano_fim)
        if janela is None:
            return None
        st.sidebar.markdown("---")
        st.sidebar.caption(f"As variações comparam **{formatar_mes(janela.d0)}** com "
                           f"**{formatar_mes(janela.d1)}** (fim de ano contra fim de ano).")
        return Selecao(tipo, ano_ini, ano_fim, foco, janela)

    # ===================================================================== KPIs
    def render_kpis(self, sel: Selecao):
        """Quatro indicadores do dado em foco (todos refletem só essa série)."""
        t, j = sel.tipo, sel.janela
        k = self.analise.kpis_foco(t, sel.serie, j)
        pequeno = len(sel.foco) > 18

        if k["delta_12m"] is None:
            sub1, cor1 = "sem 12 meses anteriores", tema.TEXTO_SUAVE
        else:
            sub1 = f"{formatar_variacao(t, k['delta_12m'])} em 12 meses"
            cor1 = self._cor_variacao(k["delta_12m"])

        cartoes = [
            tema.html_kpi(f"Dívida líquida · {sel.foco}",
                          criar_indicador(t, "Nível", k["nivel"]).formatar_valor(),
                          sub1, tema.LARANJA, cor1, pequeno),
            tema.html_kpi("Participação no total",
                          formatar_percentual(k["participacao"], 1),
                          f"era {formatar_percentual(k['participacao0'], 1)} em {formatar_mes(j.d0)}",
                          tema.AZUL, tema.TEXTO_SUAVE),
            tema.html_kpi("Variação no período",
                          formatar_variacao(t, k["variacao"]),
                          f"{formatar_medida(t, k['nivel0'])} → {formatar_medida(t, k['nivel'])}",
                          self._cor_variacao(k["variacao"]), tema.TEXTO_SUAVE),
            tema.html_kpi("Pico no período",
                          criar_indicador(t, "Pico", k["pico"]).formatar_valor(),
                          f"em {formatar_mes(k['pico_data'])} · mínimo {formatar_medida(t, k['minimo'])}",
                          tema.ROXO, tema.TEXTO_SUAVE),
        ]
        for coluna, html in zip(st.columns(4), cartoes):
            coluna.markdown(html, unsafe_allow_html=True)
        st.write("")

    # ============================================== cartões: de onde vem (Q1)
    def _c_cascata_composicao(self, sel: Selecao):
        t, j, u = sel.tipo, sel.janela, sel.unidade
        c = self.analise.cascata_composicao(t, j)
        textos = [formatar_medida(t, v, sinal=(m == "relative")) for v, m in zip(c["exibir"], c["medida"])]
        cores = [tema.LARANJA if m == "total" else self._cor(sel, cat)
                 for cat, m in zip(c["categoria"], c["medida"])]
        fig = self.visualizador.cascata(c["rotulo"], c["valor"] * u.fator_nivel, c["medida"], textos,
                                        cores, u.rotulo_nivel)
        return Cartao("cascata_composicao", f"Como a dívida se forma · {formatar_mes(j.d1)}",
                      "Cada setor soma (ou subtrai) até o total consolidado" + self._complemento(sel), fig)

    def _c_rosca(self, sel: Selecao):
        """Divisão do grupo do dado em foco; None para o Banco Central (não pertence a um grupo)."""
        t, j, u = sel.tipo, sel.janela, sel.unidade
        info = self.analise.divisao_grupo(t, j, sel.foco)
        if info is None:
            return self._c_estatais_esfera(sel) if sel.foco == "Empresas Estatais" else None

        df, destaque = info["df"], info["destaque"]
        cores = [tema.CORES_CATEGORIA[c] if destaque in (None, c) else tema.esmaecer(tema.CORES_CATEGORIA[c])
                 for c in df["categoria"]]
        rotulos = [ROTULOS_CURTOS[c] for c in df["categoria"]]
        fig = self.visualizador.rosca(
            rotulos, df["valor"], cores,
            texto_central=f"{info['curto']}<br><b>{formatar_medida(t, info['soma'])}</b>",
            destacar=ROTULOS_CURTOS[destaque] if destaque else None)
        return Cartao("rosca_grupo", info["titulo"],
                      f"Federal, estados e municípios · {formatar_mes(j.d1)}" + self._complemento(sel), fig,
                      legenda=tema.html_legenda(list(zip(rotulos, cores))))

    def _c_estatais_esfera(self, sel: Selecao):
        """Empresas estatais por esfera, em barras (aceitam valores negativos, ao contrário da rosca)."""
        t, j, u = sel.tipo, sel.janela, sel.unidade
        rk = self.analise.ranking(t, j, detalhar_estatais=True)
        rk = rk[rk["categoria"].isin(ESTATAIS_DETALHE)]
        fig = self.visualizador.barras_horizontais(
            [ROTULOS_CURTOS[c] for c in rk["categoria"]], rk["valor"] * u.fator_nivel,
            [tema.CORES_CATEGORIA[c] for c in rk["categoria"]],
            [formatar_medida(t, v) for v in rk["valor"]], u.rotulo_nivel, altura=300)
        return Cartao("estatais_esfera", "Dentro das empresas estatais",
                      f"Por esfera · {formatar_mes(j.d1)} · valor negativo: posição credora líquida", fig)

    def _c_composicao_anual(self, sel: Selecao):
        t, u = sel.tipo, sel.unidade
        anual, nota = self.analise.composicao_anual(t, sel.ano_ini, sel.ano_fim)
        partes = anual[COMPONENTES] * u.fator_nivel
        partes.columns = [ROTULOS_CURTOS[c] for c in COMPONENTES]
        cores = {ROTULOS_CURTOS[c]: self._cor(sel, c) for c in COMPONENTES}
        fig = self.visualizador.barras_empilhadas(partes, cores, linha=anual[TOTAL] * u.fator_nivel,
                                                  rotulo_y=u.rotulo_nivel)
        legenda = "Barras abaixo de zero: setor com posição credora líquida (reduz o total)."
        return Cartao("composicao_anual", "Composição ao longo dos anos",
                      "Saldo de cada setor no fim de cada ano; a linha é o total" + self._complemento(sel),
                      fig, nota=f"{legenda} {nota}" if nota else legenda)

    # ============================================ cartões: qual setor contribui (Q2)
    def _c_ranking(self, sel: Selecao, detalhar: bool):
        t, j, u = sel.tipo, sel.janela, sel.unidade
        rk = self.analise.ranking(t, j, detalhar)
        fig = self.visualizador.barras_horizontais(
            [ROTULOS_CURTOS[c] for c in rk["categoria"]], rk["valor"] * u.fator_nivel,
            [self._cor(sel, c) for c in rk["categoria"]],
            [formatar_percentual(p, 1) for p in rk["participacao"]], u.rotulo_nivel)
        return Cartao("ranking", f"Quem concentra a dívida? · {formatar_mes(j.d1)}",
                      f"Barras em {u.rotulo_nivel}; rótulos mostram a participação no total", fig)

    def _c_participacao(self, sel: Selecao):
        df = self.analise.participacoes(sel.tipo, sel.ano_ini, sel.ano_fim)
        fig = self.visualizador.plotar_grafico(
            df, "data", "valor", None, "linha", cor="categoria", rotulo_y="% do total",
            cores=tema.CORES_CATEGORIA, bandas=EVENTOS, altura=400,
            destaque=sel.foco if sel.em_foco else None)
        return Cartao("participacao_tempo", "Participação no total ao longo do tempo",
                      "Quanto cada setor representa da dívida consolidada, mês a mês" + self._complemento(sel), fig)

    # ================================================ cartões: por que aumentou (Q3)
    def _c_cascata_aumento(self, sel: Selecao):
        t, j, u = sel.tipo, sel.janela, sel.unidade
        c = self.analise.cascata_aumento(t, j)
        textos = [formatar_variacao(t, v) if m == "relative" else formatar_medida(t, v)
                  for v, m in zip(c["exibir"], c["medida"])]
        cores = []
        for categoria, medida, valor in zip(c["categoria"], c["medida"], c["exibir"]):
            if medida != "relative":
                cores.append(tema.LARANJA)
                continue
            base = tema.VERMELHO if valor > 0 else tema.VERDE
            cores.append(base if sel.destacada(categoria) else tema.esmaecer(base))
        fig = self.visualizador.cascata(c["rotulo"], c["valor"] * u.fator_nivel, c["medida"], textos,
                                        cores, u.rotulo_nivel)
        return Cartao("cascata_aumento", "Quem mais alterou a dívida no período?",
                      f"Contribuição de cada setor · {j.texto}" + self._complemento(sel), fig)

    def _c_crescimento(self, sel: Selecao):
        """Crescimento em 12 meses do dado em foco x PIB; None se não for calculável."""
        df = self.analise.crescimento_12m(sel.ano_ini, sel.ano_fim, sel.serie)
        if df is None or df.empty:
            return None
        cores = {"Dívida líquida (R$)": tema.VERMELHO, "PIB nominal": tema.CIANO,
                 "Dívida total (R$)": tema.esmaecer(tema.BRANCO, 0.6)}
        if sel.em_foco:
            cores[f"{sel.foco} (R$)"] = tema.CORES_CATEGORIA[sel.foco]
        fig = self.visualizador.plotar_grafico(
            df, "data", "valor", None, "linha", cor="serie", rotulo_y="% em 12 meses",
            cores=cores, bandas=EVENTOS, altura=370)
        quem = sel.foco if sel.em_foco else "Dívida"
        return Cartao("crescimento_12m", f"{quem} x PIB: crescimento em 12 meses",
                      "Quando a dívida cresce mais que o PIB, a razão dívida/PIB sobe", fig)

    def _c_variacao_12m(self, sel: Selecao):
        u = sel.unidade
        serie = self.analise.variacao_12m(sel.tipo, sel.ano_ini, sel.ano_fim, sel.serie)
        if serie.empty:
            return None
        fig = self.visualizador.barras_sinal(serie.index, serie.values * u.fator_delta, u.rotulo_delta)
        titulo = f"Variação em 12 meses · {sel.foco}" if sel.em_foco else "Variação em 12 meses da dívida total"
        return Cartao("variacao_12m", titulo, "Vermelho: alta · Verde: queda", fig)

    def _c_mapa_calor(self, sel: Selecao):
        t, u = sel.tipo, sel.unidade
        matriz = self.analise.variacao_anual(t, sel.ano_ini, sel.ano_fim) * u.fator_delta
        if matriz.empty:
            return None
        casas = 1 if t == TIPO_PORCENTAGEM else 0
        textos = pd.DataFrame([[formatar_numero(v, casas, sinal=True) for v in linha] for linha in matriz.values],
                              index=matriz.index, columns=matriz.columns)
        fig = self.visualizador.mapa_calor(matriz, textos, u.rotulo_delta, destaque=ROTULOS_CURTOS[sel.serie],
                                             altura=max(270, 26 * len(matriz) + 55))
        return Cartao("mapa_calor", "Variação anual por setor",
                      f"Fim de ano contra fim de ano ({u.rotulo_delta}) · contorno branco: {ROTULOS_CURTOS[sel.serie]}"
                      if sel.em_foco else f"Fim de ano contra fim de ano ({u.rotulo_delta})", fig)

    # ===================================================================== abas
    def aba_visao_geral(self, sel: Selecao):
        competencias = pd.read_csv(PASTA_DADOS / "boletins" / "mensal.csv")["competencia"]
        ultimo = formatar_mes(pd.Timestamp(competencias.max())) if not competencias.empty else "sem dados"
        st.caption(f"Séries setoriais (SGS) até {formatar_mes(self.analise.ultima_data())} · "
                   f"Boletim fiscal até {ultimo}")
        t, j, u = sel.tipo, sel.janela, sel.unidade
        respostas = self.analise.respostas(t, j, sel.foco)
        variacao = self.analise.kpis_foco(t, sel.serie, j)["variacao"]
        if not sel.em_foco:
            fatores = self.fatores_periodo(sel)
            if not fatores.empty and len(fatores) == j.meses:
                contribuicoes = fatores.sum()
                principal = contribuicoes.abs().idxmax()
                respostas = [dict(pergunta="Saldo consolidado", destaque=formatar_medida(t, self.analise.completa(t).loc[j.d1, TOTAL]),
                                  texto=formatar_mes(j.d1)),
                             dict(pergunta="Variação no período", destaque=formatar_variacao(t, variacao), texto=j.texto),
                             dict(pergunta="Maior fator da variação da DLSP/PIB", destaque=principal,
                                  texto=f"{formatar_pp(contribuicoes[principal])} no período. Veja a aba de variação.")]
        cores = [tema.AZUL, tema.LARANJA, self._cor_variacao(variacao)]
        for coluna, r, cor in zip(st.columns(3), respostas, cores):
            coluna.markdown(tema.html_resposta(r["pergunta"], r["destaque"], r["texto"], cor),
                            unsafe_allow_html=True)
        st.write("")

        with self._cartao("evolucao"):
            self._titulo("Evolução da dívida líquida", "Escolha as categorias para comparar")
            padrao = [TOTAL] + COMPONENTES if not sel.em_foco else [sel.foco, TOTAL]
            # a key inclui o foco: ao trocar o dado em foco, a seleção volta ao padrão daquele foco
            categorias = st.multiselect("Categorias", COLUNAS, default=padrao,
                                        key=f"evo_categorias_{sel.foco}", label_visibility="collapsed")
            if not categorias:
                st.info("Selecione ao menos uma categoria.")
            else:
                df = self.analise.evolucao(t, categorias, sel.ano_ini, sel.ano_fim)
                df["valor"] = df["valor"] * u.fator_nivel
                fig = self.visualizador.plotar_grafico(
                    df, "data", "valor", None, "linha", cor="categoria", rotulo_y=u.rotulo_nivel,
                    cores=tema.CORES_CATEGORIA, bandas=EVENTOS, altura=420,
                    destaque=sel.foco if sel.em_foco and sel.foco in categorias else None)
                self._grafico(fig, "evolucao")
            st.caption("Faixas sombreadas: eventos de contexto (não fazem parte dos dados).")

        with self._cartao("conclusoes"):
            self._titulo("Outras constatações do período", f"Sobre: {sel.foco}")
            self._texto("\n".join(f"- {c}" for c in self.analise.conclusoes(t, j, sel.foco)))

    def aba_origem(self, sel: Selecao):
        self._linha([self._c_cascata_composicao(sel), self._c_rosca(sel)], [3, 2])
        self._linha([self._c_composicao_anual(sel)])

    def aba_setores(self, sel: Selecao):
        t, j = sel.tipo, sel.janela
        if not sel.em_foco:
            d = self.analise.destaque_setores(t, j)
            (ganha, v_ganho), (perde, v_perda) = d["maior_ganho"], d["maior_perda"]
            cartoes = [
                tema.html_kpi("Maior contribuinte", d["lider"],
                              f"{formatar_percentual(d['participacao'], 1)} do total · era "
                              f"{formatar_percentual(d['participacao0'], 1)} em {formatar_mes(j.d0)}",
                              tema.CORES_CATEGORIA[d["lider"]], pequeno=True),
                tema.html_kpi("Mais ganhou participação", ganha, f"{formatar_pp(v_ganho)} no total · {j.texto}",
                              tema.CORES_CATEGORIA[ganha], pequeno=True),
                tema.html_kpi("Mais perdeu participação", perde, f"{formatar_pp(v_perda)} no total · {j.texto}",
                              tema.CORES_CATEGORIA[perde], pequeno=True),
            ]
        else:
            p = self.analise.posicao_foco(t, j, sel.foco)
            cor = tema.CORES_CATEGORIA[sel.foco]
            if p["pct_da_variacao"] is None:
                sub3 = "a dívida total variou pouco no período"
            else:
                sub3 = f"{formatar_percentual(p['pct_da_variacao'], 0)} da variação total ({formatar_variacao(t, p['variacao_total'])})"
            cartoes = [
                tema.html_kpi("Posição no ranking", f"{p['posicao']}º de {p['de']}",
                              f"{formatar_percentual(p['participacao'], 1)} do total · {formatar_mes(j.d1)}",
                              cor, pequeno=True),
                tema.html_kpi("Variação da participação", formatar_pp(p["mudanca_pp"]),
                              f"de {formatar_percentual(p['participacao0'], 1)} para "
                              f"{formatar_percentual(p['participacao'], 1)} · {j.texto}", cor, pequeno=True),
                tema.html_kpi("Contribuição à variação total", formatar_variacao(t, p["variacao"]), sub3,
                              self._cor_variacao(p["variacao"]), pequeno=True),
            ]
        for coluna, html in zip(st.columns(3), cartoes):
            coluna.markdown(html, unsafe_allow_html=True)
        st.write("")

        detalhar = st.toggle("Detalhar empresas estatais no ranking", value=(sel.foco == "Empresas Estatais"),
                             key=f"detalhar_{sel.foco}")
        self._linha([self._c_ranking(sel, detalhar), self._c_participacao(sel)])

    def fatores_periodo(self, sel: Selecao):
        fluxos = [pd.read_csv(PASTA_DADOS / "macro" / f"{nome}.csv", index_col="data", parse_dates=True)["valor"]
                  for nome in ("juros", "primario")]
        fatores = decompor(self.analise.tabela("real")[TOTAL].dropna(),
                           self.analise.tabela(TIPO_PORCENTAGEM)[TOTAL], *fluxos)
        return fatores.loc[(fatores.index > sel.janela.d0) & (fatores.index <= sel.janela.d1)]

    def comparacoes(self, sel: Selecao):
        serie = self.analise.completa(sel.tipo)[sel.serie]
        fim = sel.janela.d1
        periodos = []
        for ano in [fim.year - 1, fim.year]:
            base = pd.Timestamp(ano - 1, 12, 1)
            data = pd.Timestamp(ano, fim.month, 1)
            if base in serie and data in serie:
                periodos.append({"Período": f"{formatar_mes(base)} → {formatar_mes(data)}",
                                 "Variação": formatar_variacao(sel.tipo, serie[data] - serie[base])})
        if len(periodos) == 2:
            with self._cartao("equivalentes"):
                self._titulo("Variação em períodos equivalentes", "Mesmo mês de referência em dois anos consecutivos")
                st.dataframe(pd.DataFrame(periodos), hide_index=True)

        pasta = PASTA_DADOS / "macro"
        def recortar(tabela):
            return tabela.loc[str(sel.ano_ini):str(sel.ano_fim)].dropna()

        if not sel.em_foco:
            janela = self.fatores_periodo(sel)
            if not janela.empty:
                with self._cartao("fatores_historicos"):
                    self._titulo("Fatores da variação da DLSP no período",
                                 "Contribuição em pontos percentuais do PIB · estimativa com fluxos do BCB")
                    frequencia = st.radio("Frequência", ["Anual", "Mensal"],
                                          index=0 if len(janela) > 36 else 1,
                                          horizontal=True, key="frequencia_fatores")
                    if frequencia == "Anual":
                        exibicao = janela.groupby(janela.index.year).sum()
                        exibicao.index = [str(ano) + ("*" if (janela.index.year == ano).sum() < 12 else "")
                                          for ano in exibicao.index]
                    else:
                        exibicao = janela.copy()
                        exibicao.index = [formatar_mes(d) for d in exibicao.index]
                    cores = {"Juros nominais": tema.AZUL, "Resultado primário": tema.CIANO,
                             "Variação do PIB nominal": tema.ROXO,
                             "Outros ajustes, inclusive câmbio": tema.LARANJA}
                    fig = self.visualizador.barras_empilhadas(exibicao, cores, rotulo_y="p.p. do PIB", altura=340)
                    fig.update_xaxes(nticks=9, tickangle=0)
                    fig.update_yaxes(zeroline=True, zerolinecolor=tema.TEXTO_SUAVE)
                    self._grafico(fig, "fatores_historicos")
                    if frequencia == "Anual":
                        st.caption("* Ano com menos de 12 meses disponíveis na seleção; valores somam os meses disponíveis.")
                    if len(janela) == sel.janela.meses:
                        contribuicoes = janela.sum()
                        principal = contribuicoes.abs().idxmax()
                        self._texto(f"**Maior contribuição em magnitude:** {principal} ({formatar_pp(contribuicoes[principal])}).")
                    else:
                        st.caption("Cobertura parcial do período selecionado: exibidos apenas meses com todos os fatores.")
                    st.caption("SGS 4616 e 4649 e PIB implícito. Outros ajustes incluem efeitos cambiais. "
                               "As contribuições somam a mudança mensal da DLSP/PIB.")
        if not sel.em_foco and (pasta / "dbgg.csv").exists():
            bruta = pd.read_csv(pasta / "dbgg.csv", index_col="data", parse_dates=True)["valor"]
            liquida = self.analise.tabela(TIPO_PORCENTAGEM)[TOTAL]
            comparacao = recortar(pd.concat([bruta.rename("DBGG"), liquida.rename("DLSP")], axis=1))
            if not comparacao.empty:
                self._linha([self._c_comparacao(
                    comparacao, "bruta_liquida", "Dívida bruta × dívida líquida",
                    "DBGG e DLSP · período em comum", "% do PIB",
                    "As duas séries abrangem conjuntos diferentes de entidades públicas.")])
        if (pasta / "ipca.csv").exists():
            ipca = pd.read_csv(pasta / "ipca.csv", index_col="data", parse_dates=True)["valor"]
            indice = (1 + ipca / 100).cumprod()
            nominal = self.analise.tabela("real")[sel.serie]
            valores = recortar(pd.concat([nominal.rename("Nominal"), indice.rename("Índice")], axis=1))
            if not valores.empty:
                referencia = formatar_mes(valores.index[-1])
                valores[f"A preços de {referencia}"] = valores.Nominal * valores["Índice"].iloc[-1] / valores["Índice"]
                self._linha([self._c_comparacao(
                    valores.drop(columns="Índice") / 1e6, "nominal_ipca",
                    "Dívida nominal × corrigida pelo IPCA", sel.serie, "R$ trilhões",
                    f"Todos os saldos corrigidos usam o poder de compra de {referencia}.")])

    def _c_comparacao(self, dados, nome, titulo, subtitulo, unidade, nota):
        longo = dados.rename_axis("data").reset_index().melt("data", var_name="serie", value_name="valor")
        cores = dict(zip(dados.columns, [tema.AZUL, tema.CIANO]))
        fig = self.visualizador.plotar_grafico(longo, "data", "valor", cor="serie",
                                              rotulo_y=unidade, cores=cores, altura=310)
        fig.update_xaxes(nticks=9)
        return Cartao(nome, titulo, subtitulo, fig, nota=nota)

    def boletim_mensal(self, sel: Selecao):
        if sel.em_foco:
            return
        dados = pd.read_csv(PASTA_DADOS / "boletins" / "mensal.csv")
        anos = dados["competencia"].str[:4].astype(int)
        recorte = dados[anos.between(sel.ano_ini, sel.ano_fim)].set_index("competencia")
        if recorte.empty:
            return
        with self._cartao("boletim_mensal"):
            self._titulo("O que explica a variação mensal da DLSP?",
                         "Boletim fiscal do Banco Central · aumentos e reduções em p.p. do PIB")
            mes = st.selectbox("Competência do boletim fiscal do BCB", sorted(recorte.index, reverse=True),
                               format_func=lambda m: formatar_mes(pd.Timestamp(m + "-01")))
            linha = recorte.loc[mes]
            nomes = {"juros": "Juros", "primario": "Primário", "cambio": "Câmbio", "pib": "PIB nominal",
                     "externa": "Ajustes externos"}
            fatores = linha[list(nomes)].dropna().astype(float)
            outros = round(linha.final - linha.inicial - fatores.sum(), 2)
            nomes_fatores = [*[nomes[c] for c in fatores.index], "Outros"]
            variacoes = [*fatores, outros]
            rotulos = ["Mês anterior", *nomes_fatores, "Mês atual"]
            textos = [formatar_percentual(linha.inicial, 1),
                      *[formatar_pp(v) for v in variacoes], formatar_percentual(linha.final, 1)]
            fig = self.visualizador.cascata(
                rotulos, [linha.inicial, *variacoes, 0],
                ["absolute", *(["relative"] * len(variacoes)), "total"], textos,
                [tema.AZUL, *[self._cor_variacao(v) for v in variacoes], tema.LARANJA],
                "% do PIB", altura=310)
            self._grafico(fig, "fatores_bcb")
            st.markdown(tema.html_legenda([("Alta", tema.VERMELHO), ("Queda", tema.VERDE),
                                           ("Saldo final", tema.LARANJA)]), unsafe_allow_html=True)
            with st.expander("Detalhar contribuições em pontos percentuais"):
                st.dataframe(pd.DataFrame({"Fator": nomes_fatores,
                                           "Contribuição": [formatar_pp(v) for v in variacoes]}), hide_index=True)
            st.caption(f"DLSP: {textos[-1]} do PIB. Dívida bruta do governo geral: "
                       f"{formatar_percentual(linha.dbgg, 1)} do PIB. Os indicadores têm abrangências diferentes.")
            st.caption("Outros inclui efeitos não discriminados e arredondamento. "
                       "O boletim tem cobertura própria, independente dos CSVs setoriais.")
            st.markdown(f"[Consultar boletim do Banco Central]({linha.fonte})")

    def aba_aumento(self, sel: Selecao):
        t, j = sel.tipo, sel.janela
        pib = self.analise.crescimento_composto(j, sel.serie)
        c_pib = f"{formatar_percentual(pib['pib'], 1)} a.a." if pib else "n/d"
        s_pib = "PIB nominal, 12 meses" if pib else self._motivo_sem_cagr(sel)
        c_div = f"{formatar_percentual(pib['divida'], 1)} a.a." if pib else "n/d"
        s_div = "crescimento composto, em R$" if pib else self._motivo_sem_cagr(sel)

        k = self.analise.kpis_foco(t, sel.serie, j)
        if sel.em_foco:
            p = self.analise.posicao_foco(t, j, sel.foco)
            pct = p["pct_da_variacao"]
            cartoes = [
                tema.html_kpi(f"Variação · {sel.foco}", formatar_variacao(t, k["variacao"]), j.texto,
                              self._cor_variacao(k["variacao"]), pequeno=True),
                tema.html_kpi("Contribuição à variação total",
                              formatar_percentual(pct, 0) if pct is not None else "n/d",
                              f"total: {formatar_variacao(t, p['variacao_total'])}", tema.AZUL, pequeno=True),
                tema.html_kpi(f"Crescimento médio · {sel.foco}", c_div, s_div, tema.LARANJA, pequeno=True),
                tema.html_kpi("Crescimento médio do PIB", c_pib, s_pib, tema.CIANO, pequeno=True),
            ]
        else:
            ext = self.analise.extremos(j)
            if ext and ext["alta_12m"]:
                alta, data_alta = ext["alta_12m"]
                k4 = tema.html_kpi("Maior alta em 12 meses", formatar_pp(alta), f"até {formatar_mes(data_alta)}",
                                   tema.VERMELHO, pequeno=True)
            else:
                k4 = tema.html_kpi("Maior alta em 12 meses", "n/d", "período curto", tema.TEXTO_SUAVE, pequeno=True)
            cartoes = [
                tema.html_kpi("Variação da dívida total", formatar_variacao(t, k["variacao"]), j.texto,
                              self._cor_variacao(k["variacao"]), pequeno=True),
                tema.html_kpi("Crescimento médio da dívida", c_div, s_div, tema.LARANJA, pequeno=True),
                tema.html_kpi("Crescimento médio do PIB", c_pib, s_pib, tema.CIANO, pequeno=True),
                k4,
            ]
        for coluna, html in zip(st.columns(4), cartoes):
            coluna.markdown(html, unsafe_allow_html=True)
        st.write("")

        self._linha([self._c_cascata_aumento(sel)])
        self._linha([self._c_crescimento(sel), self._c_variacao_12m(sel)])
        self._linha([self._c_mapa_calor(sel)])
        self.boletim_mensal(sel)
        self.comparacoes(sel)

    @staticmethod
    def _motivo_sem_cagr(sel: Selecao) -> str:
        if sel.janela.meses < 12:
            return "disponível para períodos de 12 meses ou mais"
        return "não se aplica: série com valor zero ou negativo"

    def aba_dados(self, sel: Selecao):
        with self._cartao("tabela"):
            self._titulo("Dados do período", f"{ROTULOS_TIPO[sel.tipo]} · mais recentes primeiro")
            tabela = self.analise.periodo(sel.tipo, sel.ano_ini, sel.ano_fim).sort_index(ascending=False).copy()
            # o dado em foco (e o total) vêm primeiro
            ordem = list(dict.fromkeys([sel.serie, TOTAL] + list(tabela.columns)))
            tabela = tabela[ordem]
            tabela.insert(0, "Data", tabela.index.date)
            tabela = tabela.reset_index(drop=True)
            formato = "%.2f" if sel.tipo == TIPO_PORCENTAGEM else "%.0f"
            colunas = {c: st.column_config.NumberColumn(c, format=formato) for c in tabela.columns if c != "Data"}
            st.dataframe(tabela, hide_index=True, column_config=colunas)
            st.download_button("Baixar dados do período", tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                               file_name=f"divida_{sel.tipo}_{sel.ano_ini}_{sel.ano_fim}.csv", mime="text/csv")
        with st.expander("Histórico de atualizações"):
            log = PASTA_DADOS / "atualizacoes.csv"
            if log.exists():
                historico = pd.read_csv(log).sort_values("instante_utc", ascending=False, kind="stable")
                horario = pd.to_datetime(historico.pop("instante_utc"), utc=True)
                historico.insert(0, "Data e hora (Brasília)", horario.dt.tz_convert("America/Sao_Paulo")
                                .dt.strftime("%d/%m/%Y %H:%M:%S"))
                st.dataframe(historico.rename(columns={"arquivo": "Arquivo", "acao": "Alteração"}),
                             hide_index=True)
            else:
                st.caption("O primeiro registro aparecerá quando a coleta criar ou alterar um CSV de dados.")
        with st.expander("Cobertura das séries setoriais"):
            dados = self.analise.analisador.get_df_limpo()
            cobertura = dados.groupby(["tipo", "categoria"])["data"].agg(["min", "max", "nunique"]).reset_index()
            codigos = [ (PERCENTUAIS if tipo == TIPO_PORCENTAGEM else MONETARIAS)[nome]
                        for tipo, nome in zip(cobertura.tipo, cobertura.categoria)]
            cobertura["tipo"] = cobertura["tipo"].map(ROTULOS_TIPO)
            for coluna in ["min", "max"]:
                cobertura[coluna] = cobertura[coluna].dt.strftime("%m/%Y")
            cobertura.columns = ["Unidade", "Série", "Início", "Última competência", "Meses"]
            cobertura["SGS"] = codigos
            cobertura["Fonte"] = [f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{c}/dados?formato=json" for c in codigos]
            st.dataframe(cobertura, hide_index=True, column_config={"Fonte": st.column_config.LinkColumn(display_text="BCB")})
            coleta = PASTA_DADOS / "macro" / "coleta.txt"
            if coleta.exists():
                st.caption(f"Coleta SGS: {coleta.read_text().strip()}")
        with st.expander("Metodologia: como ler este painel e de onde vêm os números"):
            self._texto(METODOLOGIA)

    # ============================================================== orquestração
    def executar(self):
        """Monta a página completa."""
        if self.analise.vazio():
            self.render_cabecalho()
            st.error("Não foi possível carregar os dados. Verifique a pasta 'dados/' "
                     "e as mensagens no terminal.")
            return

        # Os filtros ficam na barra lateral; precisam vir antes do cabeçalho, que mostra o foco.
        sel = self.filtros()
        self.render_cabecalho(self.analise.ultima_data(), sel.foco if sel else None)
        if sel is None:
            st.warning("Não há dados nos anos selecionados.")
            return

        self.render_kpis(sel)
        abas = st.tabs(self.ABAS)
        for aba, metodo in zip(abas, (self.aba_visao_geral, self.aba_origem, self.aba_setores,
                                      self.aba_aumento, self.aba_dados)):
            with aba:
                metodo(sel)
