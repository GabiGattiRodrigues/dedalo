"""Dédalo: quanto investir em cada mídia, do canal até a campanha."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dedalo import decisao as D
from dedalo import i18n
from dedalo import modelo as M
from dedalo.i18n import L

RAIZ = Path(__file__).parent
st.set_page_config(page_title="Dédalo · verba de mídia · media budget", page_icon="🪽", layout="wide")
i18n.iniciar()
EN = i18n.en()

AZUL, AZUL_ESC, OURO, CINZA, CINZA_ESC = "#2f6f9f", "#173f5f", "#d9962b", "#b9b8b3", "#6b6a66"
VERDE, VERMELHO = "#1baf7a", "#e34948"
st.markdown("""
<style>
h1, h2, h3 {letter-spacing: -0.01em;}
.caixa {background:#f3f7fa; border-left:4px solid #2f6f9f; padding:12px 16px; border-radius:6px; margin:6px 0 14px;}
.passo {background:#fdf7ec; border-left:4px solid #d9962b; padding:12px 16px; border-radius:6px; margin:6px 0 14px;}
@media (prefers-color-scheme: dark) {
  .caixa, .caixa *, .passo, .passo * {color:#fff !important;}
  .caixa {background:#15242f;} .passo {background:#33270f;}
}
</style>""", unsafe_allow_html=True)

NOME = {"google_search": "Google Search", "meta": "Meta", "tiktok": "TikTok", "youtube": "YouTube",
        "afiliados": L("Afiliados", "Affiliates"), "display_programatico": L("Display programático", "Programmatic display")}
CAMP_EN = {"Marca": "Brand", "Genérica": "Generic", "Concorrente": "Competitor", "Cupons": "Coupons",
           "Conteúdo": "Content", "Prospecção": "Prospecting", "Remarketing": "Remarketing"}
CANAIS = list(D.PREMISSAS)
# campanhas que pegam gente que já viria: a curva delas costuma ser otimista
SUSPEITAS = {"Marca", "Remarketing", "Cupons"}
MIL = L(" mil", "K")
CSV = dict(sep=";", decimal=",") if not EN else dict(sep=",", decimal=".")


def camp(k, com_canal=True):
    c, n = k.split("|")
    n = CAMP_EN.get(n, n) if EN else n
    return f"{NOME[c]} · {n}" if com_canal else n


def br(v, casas=0):
    return "–" if v is None or not np.isfinite(v) else i18n.num(v, casas)


def reais(v, casas=0):
    return f"R$ {br(v, casas)}"


def brl(v, casas=0):
    return f"R$ {br(v, casas)}{MIL}"


def md(t):
    """Escapa o cifrão, que no markdown viraria fórmula."""
    return t.replace("$", "\\$")


def caixa(t, classe="caixa"):
    st.markdown(f'<div class="{classe}">{t}</div>', unsafe_allow_html=True)


EIXO = dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)", zeroline=False, linecolor="rgba(128,128,128,0.4)")


def lay(fig, altura=340, **kw):
    fig.update_layout(**{**dict(height=altura, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
                                paper_bgcolor="rgba(0,0,0,0)", font=dict(size=12), separators=".," if EN else ",.",
                                legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0)), **kw})


# ------------------------------------------------------------------ dados e modelos
@st.cache_data
def carregar():
    base = pd.read_csv(RAIZ / "dados/mmm_base.csv", parse_dates=["semana"])
    return base, pd.read_csv(RAIZ / "dados/mmm_curvas.csv"), pd.read_csv(RAIZ / "dados/campanhas.csv", parse_dates=["semana"])


@st.cache_data
def modelos():
    base, curvas, df = carregar()
    return D.curvas_mmm(curvas, len(base)), M.ajustar_todas(df, sorted(df.campanha.unique()))


base, _, df = carregar()
MMM, HILL = modelos()
CAMPS = {c: sorted(df[df.canal == c].campanha.unique()) for c in CANAIS}
TODAS = [k for c in CANAIS for k in CAMPS[c]]
SEM_HOJE = 13
hoje = {k: float(df[df.campanha == k].sort_values("semana").tail(SEM_HOJE).gasto_mil.mean()) for k in TODAS}
hoje_c = {c: sum(hoje[k] for k in CAMPS[c]) for c in CANAIS}
total_hoje = sum(hoje_c.values())
teto = {k: float(df[df.campanha == k].gasto_mil.max()) for k in TODAS}
teto["canal"] = {c: min(2 * float(base[f"gasto_{c}"].mean()), sum(teto[k] for k in CAMPS[c])) for c in CANAIS}
mes = (base.semana.max() + pd.Timedelta(days=14)).to_period("M")
SEM_MES = mes.days_in_month / 7
MESES = i18n.MESES_EN if EN else i18n.MESES_PT

# ------------------------------------------------------------------ capa
i18n.seletor()
h1, h2 = st.columns([1, 1.25], vertical_alignment="center", gap="large")
with h1:
    st.image(str(RAIZ / "assets/capa.jpg"), width="stretch")
with h2:
    st.markdown("# Dédalo")
    st.markdown(L("**A área tem uma verba para o mês. Quanto vai para cada mídia e para cada campanha?**",
                  "**The team has a budget for the month. How much goes to each channel and each campaign?**"))
    st.markdown(L("O **MMM** decide entre as mídias e as **curvas de resposta** decidem entre as campanhas.",
                  "The **MMM** decides across channels and the **response curves** decide across campaigns."))
    st.caption(L("No mito, Dédalo construiu as asas e avisou Ícaro da altura certa para voar: nem tão baixo, nem perto demais do "
                 "sol. Com verba é igual.",
                 "In the myth, Daedalus built the wings and told Icarus the right height to fly: not too low, not too close to the "
                 "sun. Budgets work the same way."))

# ------------------------------------------------------------------ entradas
st.markdown(L("### Sua verba", "### Your budget"))
MODO_COM, MODO_SEM = "com", "sem"
modo = st.segmented_control(
    L("Como decidir", "How to decide"), [MODO_COM, MODO_SEM], default=MODO_COM, key="modo",
    format_func=lambda m: {MODO_COM: L("📐 Com MMM", "📐 With MMM"),
                           MODO_SEM: L("📈 Sem MMM (só curva de Hill)", "📈 Without MMM (Hill curve only)")}[m],
    help=L("Sua empresa ainda não tem um MMM? Use “Sem MMM”: só precisa de gasto e contas por campanha.",
           "Your company doesn't have an MMM yet? Use “Without MMM”: it only needs spend and accounts per campaign.")) or MODO_COM
com = modo == MODO_COM
e1, e2, e3 = st.columns(3, vertical_alignment="bottom")
piso_pct = e3.slider(L("Mínimo por campanha (% do gasto de hoje)", "Minimum per campaign (% of today's spend)"), 0, 80, 30, 10)
piso = {k: min(v * piso_pct / 100, teto[k]) for k, v in hoje.items()}
v_min = int(np.ceil(max(sum(piso.values()), total_hoje * .2) * SEM_MES))
v_max = int(sum(teto["canal"].values()) * SEM_MES)
orc_mes = e1.number_input(L(f"Verba de {MESES[mes.month - 1]}/{mes.year} (R$ mil)", f"Budget for {MESES[mes.month - 1]} {mes.year} (R$ K)"),
                          v_min, v_max, int(np.clip(round(total_hoje * SEM_MES), v_min, v_max)), 50,
                          help=L(f"Começa no ritmo das últimas {SEM_HOJE} semanas.", f"Starts at the pace of the last {SEM_HOJE} weeks."))
meta = e2.number_input(L("Meta de contas (opcional)", "Target accounts (optional)"), 0, value=0, step=500)
with st.expander(L("Quanto vale uma conta de cada mídia (dá para editar)", "What an account from each channel is worth (editable)")):
    cols = [L("Receita por mês (R$)", "Revenue per month (R$)"), L("Margem (%)", "Margin (%)"), L("Tempo de vida (meses)", "Lifetime (months)")]
    prem = st.data_editor(pd.DataFrame([D.PREMISSAS[c] for c in CANAIS], columns=cols, index=[NOME[c] for c in CANAIS]),
                          width="stretch", key=f"prem_{i18n.idioma()}", column_config={
                              cols[0]: st.column_config.NumberColumn(min_value=1.0, max_value=5000.0, format="%.0f", required=True),
                              cols[1]: st.column_config.NumberColumn(min_value=1.0, max_value=100.0, format="%.0f", required=True),
                              cols[2]: st.column_config.NumberColumn(min_value=1, max_value=240, format="%d", required=True)})
    st.caption(L("LTV = receita por mês × margem × tempo de vida. Valores inventados para o exemplo.",
                 "LTV = revenue per month × margin × lifetime. Made-up values for the example."))
VAL = {c: D.valor_por_conta(*prem.loc[NOME[c]]) for c in CANAIS}
LTV = {c: VAL[c]["ltv"] for c in CANAIS}

# ------------------------------------------------------------------ planos
orc = orc_mes / SEM_MES
prop_c = {c: hoje_c[c] * orc / total_hoje for c in CANAIS}
prop_k = {k: hoje[k] * orc / total_hoje for k in TODAS}


@st.cache_data
def plano_com(orc, piso, ltv):
    return D.planejar(orc, CANAIS, MMM, CAMPS, HILL, hoje, dict(zip(TODAS, piso)), teto, dict(zip(CANAIS, ltv)))


@st.cache_data
def plano_sem(orc, piso, ltv):
    return D.planejar_sem_mmm(orc, CANAIS, CAMPS, HILL, dict(zip(TODAS, piso)), teto, dict(zip(CANAIS, ltv)))


TP, TL = tuple(piso[k] for k in TODAS), tuple(LTV[c] for c in CANAIS)
P_COM, P_SEM = plano_com(orc, TP, TL), plano_sem(orc, TP, TL)
P = P_COM if com else P_SEM
faz = plano_com if com else plano_sem
atrib = lambda gk: {c: sum(float(HILL[k].prever(gk[k])) for k in CAMPS[c]) for c in CANAIS}
mmm_de = lambda gc, col="est": {c: float(MMM[c][col].prever(gc[c])) for c in CANAIS}
contas_prop = mmm_de(prop_c) if com else atrib(prop_k)
R, R0 = D.resumo(P["verba"], P["contas"], VAL), D.resumo(prop_c, contas_prop, VAL)


@st.cache_data
def fronteira(com, piso, ltv, val):
    v = {c: dict(zip(("ltv", "receita_12m", "margem_mes"), x)) for c, x in zip(CANAIS, val)}
    lin = []
    for o in np.linspace(v_min / SEM_MES, v_max / SEM_MES, 18):
        p = (plano_com if com else plano_sem)(o, piso, ltv)
        lin.append((sum(p["verba"].values()), sum(p["contas"].values()), D.resumo(p["verba"], p["contas"], v)["valor"]))
    f = pd.DataFrame(lin, columns=["gasto", "contas", "valor"])
    f["volta"] = np.gradient(f.valor, f.gasto) / 1000
    return f


FR = fronteira(com, TP, TL, tuple(tuple(VAL[c][k] for k in ("ltv", "receita_12m", "margem_mes")) for c in CANAIS))

aba = st.tabs([L("O plano do mês", "This month's plan"), (L("Como o MMM acerta a verba", "How the MMM sets the budget") if com else
                L("Como a curva de Hill acerta a verba", "How the Hill curve sets the budget")),
               L("Com ou sem MMM", "With or without MMM"), L("Dentro de cada mídia", "Inside each channel"),
               L("Dá para confiar?", "Can you trust it?"), L("Glossário", "Glossary")])

# ================================================================== PLANO
with aba[0]:
    if not com:
        st.warning(L("**Sem MMM, quem decide é a curva de Hill de cada campanha**, como no Ícaro. As contas abaixo são as que as plataformas dizem "
                     "ter trazido, e elas costumam contar "
                     "gente que viria de qualquer jeito.",
                     "**Without the MMM, each campaign's Hill curve decides**, as in Ícaro. The accounts below are the ones the platforms claim, "
                     "and they usually count people "
                     "who would have come anyway."), icon="📈")
    st.markdown(L("#### O que essa verba traz", "#### What this budget brings"))
    vs = L("A variação compara com gastar a mesma verba na divisão de hoje.", "The change compares with the same budget on today's split.")

    def dif(k):
        d = (R[k] / R0[k] - 1) * 100
        return f"{br(d, 1)}%" if round(d, 1) else None
    k = st.columns(3) + st.columns(3)
    k[0].metric(L("Contas que a mídia traz", "Accounts media brings") if com else L("Contas segundo a plataforma", "Accounts per the platforms"),
                br(R["contas"] * SEM_MES), dif("contas"), help=vs)
    k[1].metric("CAC", reais(R["cac"]), dif("cac"), delta_color="inverse", help=L("Verba ÷ contas. ", "Budget ÷ accounts. ") + vs)
    k[2].metric("LTV:CAC", f"{br(R['ltv_cac'], 2)}×", dif("ltv_cac"),
                help=L("Quantas vezes o valor da conta paga o custo dela. ", "How many times an account's value covers its cost. ") + vs)
    k[3].metric(L("ROAS ponderado (12 meses)", "Blended ROAS (12 months)"), f"{br(R['roas'], 2)}×", dif("roas"),
                help=L("Receita de 12 meses de todas as contas ÷ verba total. ", "12-month revenue from all accounts ÷ total budget. ") + vs)
    k[4].metric(L("Tempo para se pagar", "Payback"), f"{br(R['payback'], 1)} {L('meses', 'months')}", dif("payback"), delta_color="inverse", help=vs)
    k[5].metric(L("LTV menos verba", "LTV minus budget"), brl(R["sobra_mil"] * SEM_MES), dif("sobra_mil"), help=vs)

    v, g = FR.volta.to_numpy(), FR.gasto.to_numpy()
    ok = np.where(v >= 1)[0]
    lim = g[0] if len(ok) == 0 else (None if ok[-1] == len(v) - 1 else
                                     g[ok[-1]] + (v[ok[-1]] - 1) / (v[ok[-1]] - v[ok[-1] + 1]) * (g[ok[-1] + 1] - g[ok[-1]]))
    if lim is not None and orc > lim * 1.03:
        st.warning(md(L(f"**Nem toda a verba se paga.** Acima de cerca de {brl(lim * SEM_MES)} no mês, cada real a mais volta como menos "
                        "de R$ 1 de LTV.",
                        f"**Not all of the budget pays off.** Above roughly {brl(lim * SEM_MES)} in the month, each extra real returns "
                        "less than R$ 1 of LTV.")), icon="⚠️")
    else:
        st.success(md(L("**A verba inteira se paga** pelo LTV.", "**The whole budget pays off** on LTV.") + (
            L(f" O limite fica perto de {brl(lim * SEM_MES)} no mês.", f" The limit is around {brl(lim * SEM_MES)} in the month.") if lim else "")), icon="✅")
    if meta:
        n = np.maximum.accumulate(FR.contas.to_numpy())
        if meta / SEM_MES > n[-1]:
            st.error(L(f"**{br(meta)} contas não cabem nessas mídias**, nem no gasto máximo.", f"**{br(meta)} accounts don't fit these channels**, even at maximum spend."), icon="🎯")
        elif meta / SEM_MES < n[0]:
            st.info(L(f"**{br(meta)} contas** já saem com a menor verba possível aqui.", f"**{br(meta)} accounts** are already reached with the smallest budget allowed here."), icon="🎯")
        else:
            st.info(md(L(f"**Para {br(meta)} contas**, a verba precisa ser de cerca de {brl(np.interp(meta / SEM_MES, n, g) * SEM_MES)}.",
                         f"**For {br(meta)} accounts**, the budget needs to be about {brl(np.interp(meta / SEM_MES, n, g) * SEM_MES)}.")), icon="🎯")

    st.markdown(L("#### 1º: quanto vai para cada mídia", "#### 1st: how much goes to each channel"))
    ordem = sorted(CANAIS, key=lambda c: P["verba"][c])
    f = go.Figure()
    f.add_bar(y=[NOME[c] for c in ordem], x=[prop_c[c] * SEM_MES for c in ordem], orientation="h", name=L("Divisão de hoje", "Today's split"),
              marker_color=CINZA, text=[br(prop_c[c] * SEM_MES) for c in ordem], textposition="outside")
    f.add_bar(y=[NOME[c] for c in ordem], x=[P["verba"][c] * SEM_MES for c in ordem], orientation="h", name=L("Plano", "Plan"),
              marker_color=AZUL, text=[br(P["verba"][c] * SEM_MES) for c in ordem], textposition="outside")
    lay(f, 420, barmode="group", bargap=.3)
    f.update_xaxes(title=L("R$ mil no mês", "R$ K in the month"), **EIXO)
    st.plotly_chart(f, width="stretch")
    sobe = max(CANAIS, key=lambda c: P["verba"][c] - prop_c[c])
    desce = min(CANAIS, key=lambda c: P["verba"][c] - prop_c[c])
    if P["verba"][sobe] - prop_c[sobe] > .02 * orc:
        st.markdown(md(L(f"**Em uma frase:** tira de **{NOME[desce]}** ({brl((prop_c[desce] - P['verba'][desce]) * SEM_MES)} a menos) e põe "
                         f"mais em **{NOME[sobe]}** ({brl((P['verba'][sobe] - prop_c[sobe]) * SEM_MES)} a mais).",
                         f"**In one sentence:** take from **{NOME[desce]}** ({brl((prop_c[desce] - P['verba'][desce]) * SEM_MES)} less) and put "
                         f"more into **{NOME[sobe]}** ({brl((P['verba'][sobe] - prop_c[sobe]) * SEM_MES)} more).")))

    st.markdown(L("#### 2º: quanto vai para cada campanha", "#### 2nd: how much goes to each campaign"))
    c_camp, c_hj, c_pl, c_var, c_faz = (L("Campanha", "Campaign"), L("Hoje (R$ mil)", "Today (R$ K)"), L("Plano (R$ mil)", "Plan (R$ K)"),
                                       L("Variação (%)", "Change (%)"), L("O que fazer", "What to do"))
    var = {q: P["campanhas"][q] / prop_k[q] - 1 for q in TODAS}
    tb = pd.DataFrame([{c_camp: camp(q), c_faz: (L("▲ Aumentar", "▲ Increase") if var[q] > .1 else L("▼ Reduzir", "▼ Reduce") if var[q] < -.1
                                                else L("● Manter", "● Keep")),
                        L("Atenção", "Watch out"): L("👀 Testar antes", "👀 Test first") if var[q] > .1 and q.split("|")[1] in SUSPEITAS else "",
                        c_hj: prop_k[q] * SEM_MES, c_pl: P["campanhas"][q] * SEM_MES, c_var: var[q] * 100}
                       for c in reversed(ordem) for q in sorted(CAMPS[c], key=lambda q: -P["campanhas"][q])])
    st.dataframe(tb, hide_index=True, width="stretch", height=38 + 35 * len(tb), column_config={
        c_hj: st.column_config.NumberColumn(format="%.0f"), c_pl: st.column_config.NumberColumn(format="%.0f"),
        c_var: st.column_config.NumberColumn(format="%+.0f")})
    st.caption(L("“Hoje” já está ajustado para o tamanho da verba informada. Nenhuma campanha passa do maior gasto semanal que já teve. "
                 "👀 = campanha que costuma pegar gente que já viria (marca, remarketing, cupom): a curva dela pode ser otimista.",
                 "“Today” is already scaled to the budget entered. No campaign goes above the highest weekly spend it has had. "
                 "👀 = a campaign that often catches people who would come anyway (brand, remarketing, coupons): its curve may be optimistic."))
    st.download_button(L("Baixar o plano (CSV)", "Download the plan (CSV)"), tb.round(1).to_csv(index=False, **CSV).encode("utf-8-sig"),
                       "dedalo_plano.csv", "text/csv")

    st.markdown(L("#### Até onde vale subir a verba", "#### How far it pays to raise the budget"))
    f = go.Figure(go.Scatter(x=FR.gasto * SEM_MES, y=FR.volta, line=dict(color=AZUL_ESC, width=2.5),
                             hovertemplate=L("Verba: R$ %{x:,.0f} mil<br>Próximo R$ 1 volta como R$ %{y:.2f}",
                                             "Budget: R$ %{x:,.0f}K<br>Next R$ 1 returns R$ %{y:.2f}") + "<extra></extra>"))
    f.add_hline(y=1, line=dict(color=VERMELHO, dash="dash", width=1.5), annotation_text=L("abaixo daqui não se paga", "below this it doesn't pay off"),
                annotation_position="bottom left")
    f.add_vline(x=orc_mes, line=dict(color=OURO, width=2), annotation_text=L("sua verba", "your budget"))
    lay(f, 320, showlegend=False)
    f.update_xaxes(title=L("Verba do mês (R$ mil)", "Monthly budget (R$ K)"), tickformat=",.0f", **EIXO)
    f.update_yaxes(title=L("LTV por R$ 1 a mais", "LTV per extra R$ 1"), rangemode="tozero", **EIXO)
    st.plotly_chart(f, width="stretch")

# ================================================================== COMO O MMM ACERTA
def passo_a_passo_mmm():
    st.markdown(L("### Como o MMM acerta a verba, passo a passo", "### How the MMM sets the budget, step by step"))
    caixa(L("<b>A ideia em uma frase:</b> a plataforma conta quem <b>passou</b> pelo anúncio; o MMM estima quem <b>só veio por causa</b> dele. "
            "A verba tem que seguir o segundo número.",
            "<b>The idea in one sentence:</b> the platform counts who <b>passed by</b> the ad; the MMM estimates who <b>came only because</b> of "
            "it. The budget should follow the second number."))
    c = st.selectbox(L("Acompanhe com uma mídia", "Follow along with a channel"), CANAIS, format_func=NOME.get)
    at, inc = atrib(hoje)[c], mmm_de(hoje_c)[c]
    regua = inc / at
    st.markdown(L("#### Passo 1 · A plataforma dá a versão dela", "#### Step 1 · The platform tells its version"))
    st.markdown(md(L(
        f"Com {brl(hoje_c[c])} por semana, **{NOME[c]}** diz que trouxe **{br(at)} contas**. O CAC parece ser {reais(hoje_c[c] * 1000 / at)}.",
        f"With {brl(hoje_c[c])} per week, **{NOME[c]}** says it brought **{br(at)} accounts**. CAC looks like {reais(hoje_c[c] * 1000 / at)}.")))
    st.markdown(L("#### Passo 2 · O MMM confere", "#### Step 2 · The MMM checks it"))
    st.markdown(L(
        "O MMM não olha clique. Ele olha **3 anos de semanas** e pergunta: quando o gasto dessa mídia sobe ou desce, o total de contas da "
        "empresa sobe ou desce junto? E desconta o que não é mídia: feriado, promoção, Black Friday, economia.",
        "The MMM doesn't look at clicks. It looks at **3 years of weeks** and asks: when this channel's spend goes up or down, does the "
        "company's total number of accounts move with it? And it discounts what isn't media: holidays, promotions, Black Friday, the economy."))
    st.markdown(md(L(f"Para {NOME[c]}, ele estima **{br(inc)} contas por semana** que não existiriam sem a mídia.",
                     f"For {NOME[c]}, it estimates **{br(inc)} accounts per week** that wouldn't exist without the media.")))
    st.markdown(L("#### Passo 3 · A diferença vira uma régua", "#### Step 3 · The difference becomes a yardstick"))
    caixa(L(f"Régua = {br(inc)} ÷ {br(at)} = <b>{br(regua, 2)}</b><br>",
            f"Yardstick = {br(inc)} ÷ {br(at)} = <b>{br(regua, 2)}</b><br>")
          + (L(f"De cada 10 contas que a plataforma mostra, só umas <b>{br(regua * 10)}</b> vieram por causa do anúncio. O CAC de verdade é "
               f"<b>{reais(hoje_c[c] * 1000 / inc)}</b>, e não {reais(hoje_c[c] * 1000 / at)}.",
               f"Out of every 10 accounts the platform shows, only about <b>{br(regua * 10)}</b> came because of the ad. The real CAC is "
               f"<b>{reais(hoje_c[c] * 1000 / inc)}</b>, not {reais(hoje_c[c] * 1000 / at)}.") if regua < .97 else
             L(f"Aqui é o contrário: a plataforma mostra <b>menos</b> do que a mídia trouxe. Para cada 10 contas que ela conta, vieram umas "
               f"<b>{br(regua * 10)}</b>. Acontece com quem vê o anúncio e abre a conta depois, por outro caminho. O CAC de verdade é "
               f"<b>{reais(hoje_c[c] * 1000 / inc)}</b>, e não {reais(hoje_c[c] * 1000 / at)}.",
               f"Here it's the opposite: the platform shows <b>less</b> than the media brought. For every 10 accounts it counts, about "
               f"<b>{br(regua * 10)}</b> came. It happens when people see the ad and open the account later, through another path. The real CAC "
               f"is <b>{reais(hoje_c[c] * 1000 / inc)}</b>, not {reais(hoje_c[c] * 1000 / at)}.")), "passo")
    st.markdown(L("**A mesma conta para todas as mídias:**", "**The same math for every channel:**"))
    ta, ti = atrib(hoje), mmm_de(hoje_c)
    f = go.Figure()
    f.add_bar(x=[NOME[q] for q in CANAIS], y=[ta[q] for q in CANAIS], name=L("Plataforma diz", "Platform says"), marker_color=CINZA,
              text=[br(ta[q]) for q in CANAIS], textposition="outside")
    f.add_bar(x=[NOME[q] for q in CANAIS], y=[ti[q] for q in CANAIS], name=L("MMM estima", "MMM estimates"), marker_color=AZUL,
              text=[br(ti[q]) for q in CANAIS], textposition="outside")
    lay(f, 360, barmode="group")
    f.update_yaxes(title=L("Contas por semana", "Accounts per week"), tickformat=",.0f", **EIXO)
    st.plotly_chart(f, width="stretch")

    st.markdown(L("#### Passo 4 · Pôr o próximo real onde ele rende mais", "#### Step 4 · Put the next real where it earns the most"))
    st.markdown(L("Cada mídia tem uma curva que vai deitando: quanto mais se gasta, menos o próximo real traz. O Dédalo entrega a verba em "
                  "fatias pequenas, e cada fatia vai para a mídia em que ela devolve **mais LTV naquele momento**.",
                  "Each channel has a curve that flattens: the more you spend, the less the next real brings. Dédalo hands out the budget in "
                  "small slices, and each slice goes to the channel where it returns **the most LTV at that moment**."))
    volta = lambda q, x: LTV[q] * float(MMM[q]["est"].marginal(max(x, .01))) / 1000
    v0, v1 = {q: volta(q, prop_c[q]) for q in CANAIS}, {q: volta(q, P_COM["verba"][q]) for q in CANAIS}
    f = go.Figure()
    f.add_bar(x=[NOME[q] for q in CANAIS], y=[v0[q] for q in CANAIS], name=L("Na divisão de hoje", "On today's split"), marker_color=CINZA,
              text=[br(v0[q], 2) for q in CANAIS], textposition="outside")
    f.add_bar(x=[NOME[q] for q in CANAIS], y=[v1[q] for q in CANAIS], name=L("No plano", "In the plan"), marker_color=OURO,
              text=[br(v1[q], 2) for q in CANAIS], textposition="outside")
    f.add_hline(y=1, line=dict(color=VERMELHO, dash="dash", width=1.5))
    lay(f, 360, barmode="group")
    f.update_yaxes(title=L("Volta do próximo R$ 1 (LTV)", "Return on the next R$ 1 (LTV)"), **EIXO)
    st.plotly_chart(f, width="stretch")
    a, b = max(CANAIS, key=v0.get), min(CANAIS, key=v0.get)
    st.markdown(md(L(f"**Como ler:** hoje, mais R$ 1 em **{NOME[a]}** volta como R$ {br(v0[a], 2)}, e em **{NOME[b]}** como R$ {br(v0[b], 2)}. "
                     "Então vale tirar de um e pôr no outro, até as barras douradas ficarem parecidas. Quando ficam, não há mais o que "
                     "mover. Barra fora do padrão é mídia que bateu no gasto mínimo ou no máximo.",
                     f"**How to read it:** today, an extra R$ 1 in **{NOME[a]}** returns R$ {br(v0[a], 2)}, and in **{NOME[b]}** R$ {br(v0[b], 2)}. "
                     "So it pays to take from one and give to the other, until the gold bars look alike. When they do, there's nothing left "
                     "to move. A bar out of line is a channel that hit its minimum or maximum spend.")))
    st.markdown(L("#### Passo 5 · Dividir dentro da mídia", "#### Step 5 · Split inside the channel"))
    st.markdown(L("O MMM enxerga a mídia inteira, não a campanha. Dentro de cada mídia entram as **curvas de Hill**, uma por campanha, feitas com "
                  "os dados da própria plataforma. A régua vale igual para todas as campanhas da mídia, então não muda a ordem entre elas.",
                  "The MMM sees the whole channel, not the campaign. Inside each channel come the **Hill curves**, one per campaign, built from "
                  "the platform's own data. The yardstick applies equally to every campaign in the channel, so it doesn't change their order."))


def passo_a_passo_hill():
    st.markdown(L("### Como a curva de Hill acerta a verba, passo a passo", "### How the Hill curve sets the budget, step by step"))
    caixa(L("<b>A ideia em uma frase:</b> cada campanha tem um ponto em que mais verba quase não traz conta. A curva de Hill acha esse ponto, "
            "e a verba vai para quem ainda está longe dele. É o mesmo cálculo do Ícaro.",
            "<b>The idea in one sentence:</b> every campaign has a point where more budget barely brings accounts. The Hill curve finds it, and "
            "the budget goes to those still far from it. It's the same math as in Ícaro."))
    q = st.selectbox(L("Acompanhe com uma campanha", "Follow along with a campaign"), TODAS, format_func=camp)
    a = HILL[q]
    st.markdown(L("#### Passo 1 · Juntar os pontos", "#### Step 1 · Gather the points"))
    st.markdown(L(f"Cada bolinha é uma semana: quanto se gastou e quantas contas a plataforma contou. O modelo usa as últimas **{a.janela} semanas**, "
                  "a janela que melhor previu as semanas seguintes.",
                  f"Each dot is a week: how much was spent and how many accounts the platform counted. The model uses the last **{a.janela} weeks**, "
                  "the window that best predicted the following weeks."))
    st.markdown(L("#### Passo 2 · Desenhar a curva", "#### Step 2 · Draw the curve"))
    d = df[(df.campanha == q) & df.semana.isin(a.semanas_final)]
    xs = np.linspace(0, teto[q], 120)
    f = go.Figure()
    f.add_scatter(x=d.gasto_mil, y=d.contas_abertas, mode="markers", name=L("Semanas", "Weeks"), marker=dict(size=9, color=CINZA))
    f.add_scatter(x=xs, y=a.prever(xs), name=L("Curva de Hill", "Hill curve"), line=dict(color=AZUL, width=2.5))
    for x, simb, n in ((prop_k[q], "star", L("Hoje", "Today")), (P_SEM["campanhas"][q], "diamond", L("Plano", "Plan"))):
        f.add_scatter(x=[x], y=[float(a.prever(x))], mode="markers", name=n, marker=dict(symbol=simb, size=15, color=OURO, line=dict(color="#333", width=1.5)))
    lay(f, 380)
    f.update_xaxes(title=L("Gasto por semana (R$ mil)", "Spend per week (R$ K)"), **EIXO)
    f.update_yaxes(title=L("Contas por semana, segundo a plataforma", "Accounts per week, per the platform"), rangemode="tozero", **EIXO)
    st.plotly_chart(f, width="stretch")
    st.markdown(L("#### Passo 3 · Ver quanto rende o próximo real", "#### Step 3 · See what the next real earns"))
    volta = lambda z, x: LTV[z.split("|")[0]] * float(HILL[z].marginal(max(x, .01))) / 1000
    m0, m1 = volta(q, prop_k[q]), volta(q, P_SEM["campanhas"][q])
    x0 = prop_k[q]
    caixa(L(f"<b>{camp(q)}:</b> com {brl(x0, 1)} por semana, ela traz {br(float(a.prever(x0)))} contas. Com mais R$ 1 mil, traria "
            f"{br(float(a.prever(x0 + 1) - a.prever(x0)), 1)} a mais. Cada conta vale {reais(LTV[q.split('|')[0]])} de LTV, então o próximo R$ 1 "
            f"volta como <b>R$ {br(m0, 2)}</b>.",
            f"<b>{camp(q)}:</b> with {brl(x0, 1)} per week, it brings {br(float(a.prever(x0)))} accounts. With R$ 1K more, it would bring "
            f"{br(float(a.prever(x0 + 1) - a.prever(x0)), 1)} more. Each account is worth {reais(LTV[q.split('|')[0]])} in LTV, so the next R$ 1 "
            f"returns <b>R$ {br(m0, 2)}</b>."), "passo")
    st.markdown(L("#### Passo 4 · Mover a verba até igualar", "#### Step 4 · Move the budget until it evens out"))
    ks = sorted(TODAS, key=lambda z: volta(z, prop_k[z]))
    f = go.Figure()
    f.add_bar(y=[camp(z) for z in ks], x=[volta(z, prop_k[z]) for z in ks], orientation="h", name=L("Na divisão de hoje", "On today's split"), marker_color=CINZA)
    f.add_bar(y=[camp(z) for z in ks], x=[volta(z, P_SEM["campanhas"][z]) for z in ks], orientation="h", name=L("No plano", "In the plan"), marker_color=OURO)
    lay(f, 560, barmode="group", bargap=.3)
    f.update_xaxes(title=L("Volta do próximo R$ 1 (LTV)", "Return on the next R$ 1 (LTV)"), **EIXO)
    st.plotly_chart(f, width="stretch")
    st.markdown(L("A verba sai de quem tem barra cinza pequena e vai para quem tem barra cinza grande, até as douradas ficarem parecidas. "
                  "As que sobram fora do padrão bateram no gasto mínimo ou no máximo.",
                  "Budget leaves the campaigns with short gray bars and goes to those with long ones, until the gold bars look alike. "
                  "Those still out of line hit their minimum or maximum spend."))
    st.warning(L("**O que falta aqui:** a curva acredita na contagem da plataforma. Dentro da mesma mídia, tudo bem, porque a regra de contagem é a "
                 "mesma. Entre mídias diferentes, a comparação fica torta, e é isso que o MMM corrige.",
                 "**What's missing here:** the curve trusts the platform's count. Within the same channel that's fine, since the counting rule is the "
                 "same. Across different channels the comparison is skewed, and that's what the MMM corrects."), icon="📈")


with aba[1]:
    (passo_a_passo_mmm if com else passo_a_passo_hill)()

# ================================================================== COM OU SEM
with aba[2]:
    st.markdown(L("### Com ou sem MMM: o que muda na verba", "### With or without MMM: what changes in the budget"))
    st.markdown(L("Mesma verba, duas decisões. **Sem MMM**, só a curva de Hill de cada campanha decide, com as contas que a plataforma mostra. "
                  "**Com MMM**, ele divide entre as mídias e a curva de Hill divide dentro de cada uma.",
                  "Same budget, two decisions. **Without MMM**, only each campaign's Hill curve decides, using the accounts the platform shows. "
                  "**With MMM**, it splits across channels and the Hill curve splits inside each one."))
    f = go.Figure()
    for nome_, pl, cor in ((L("Hoje", "Today"), prop_c, CINZA), (L("Sem MMM", "Without MMM"), P_SEM["verba"], OURO), (L("Com MMM", "With MMM"), P_COM["verba"], AZUL)):
        f.add_bar(x=[NOME[q] for q in CANAIS], y=[pl[q] * SEM_MES for q in CANAIS], name=nome_, marker_color=cor,
                  text=[br(pl[q] * SEM_MES) for q in CANAIS], textposition="outside")
    lay(f, 400, barmode="group")
    f.update_yaxes(title=L("R$ mil no mês", "R$ K in the month"), **EIXO)
    st.plotly_chart(f, width="stretch")
    vt = lambda gc: sum(LTV[q] * float(MMM[q]["verdade"].prever(gc[q])) for q in CANAIS) * SEM_MES / 1000
    t0, ts, tc = vt(prop_c), vt(P_SEM["verba"]), vt(P_COM["verba"])
    st.markdown(L("#### Qual das duas acerta mais?", "#### Which one gets it right?"))
    st.markdown(L("Os dados são simulados, então aqui existe gabarito: dá para calcular o LTV que cada divisão traria **de verdade**.",
                  "The data is simulated, so there's an answer key: we can compute the LTV each split would **really** bring."))
    k = st.columns(3)
    k[0].metric(L("Divisão de hoje", "Today's split"), brl(t0))
    k[1].metric(L("Sem MMM", "Without MMM"), brl(ts), f"{br((ts / t0 - 1) * 100, 1)}%")
    k[2].metric(L("Com MMM", "With MMM"), brl(tc), f"{br((tc / t0 - 1) * 100, 1)}%")
    st.markdown(L("#### Minha empresa não tem MMM. E agora?", "#### My company doesn't have an MMM. Now what?"))
    st.markdown(L("""
| | Sem MMM | Com MMM |
|---|---|---|
| **O que precisa** | Gasto e contas por campanha, por semana (uns 6 meses) | Tudo isso, mais 2 a 3 anos de histórico semanal e alguém para modelar |
| **O que responde bem** | Qual campanha da **mesma mídia** merece mais verba | Quanto cada **mídia** merece |
| **Onde engana** | Compara mídias com contagens diferentes: busca parece ótima, vídeo parece ruim | Tem margem de erro grande em mídia que varia pouco |

**Um caminho que cabe em qualquer empresa:** começar sem MMM, mexer só dentro de cada mídia e testar as mudanças entre mídias com um
experimento por região, como no [Multiverso](https://multiverso-geolift.streamlit.app/). O MMM vem depois.
""", """
| | Without MMM | With MMM |
|---|---|---|
| **What it needs** | Spend and accounts per campaign, per week (about 6 months) | All of that, plus 2 to 3 years of weekly history and someone to model it |
| **What it answers well** | Which campaign **within a channel** deserves more | How much each **channel** deserves |
| **Where it misleads** | It compares channels that count differently: search looks great, video looks bad | Wide margin of error for channels whose spend varies little |

**A path that fits any company:** start without an MMM, move budget only within each channel and test changes across channels with a
regional experiment, as in [Multiverso](https://multiverso-geolift.streamlit.app/). The MMM comes later.
"""))

# ================================================================== DENTRO DA MÍDIA
with aba[3]:
    st.markdown(L("### Dentro de cada mídia", "### Inside each channel"))
    c = st.selectbox(L("Mídia", "Channel"), CANAIS, format_func=NOME.get, key="dentro")
    st.markdown(L("Cada linha é uma campanha. A **estrela** é o gasto de hoje e o **losango** é o do plano. Onde a linha deita, mais verba "
                  "quase não traz conta.",
                  "Each line is a campaign. The **star** is today's spend and the **diamond** is the plan's. Where the line flattens, more "
                  "budget barely brings accounts."))
    f = go.Figure()
    for q, cor in zip(CAMPS[c], (AZUL, OURO, VERDE)):
        xs = np.linspace(0, teto[q], 120)
        f.add_scatter(x=xs, y=HILL[q].prever(xs), name=camp(q, False), line=dict(color=cor, width=2.5))
        for x, simb in ((prop_k[q], "star"), (P["campanhas"][q], "diamond")):
            f.add_scatter(x=[x], y=[float(HILL[q].prever(x))], mode="markers", showlegend=False, hovertemplate=L("Gasto: R$ %{x:.1f} mil", "Spend: R$ %{x:.1f}K") + "<extra></extra>",
                          marker=dict(symbol=simb, size=14, color=cor, line=dict(color="#333", width=1.5)))
    lay(f, 420)
    f.update_xaxes(title=L("Gasto por semana (R$ mil)", "Spend per week (R$ K)"), **EIXO)
    f.update_yaxes(title=L("Contas por semana, segundo a plataforma", "Accounts per week, per the platform"), **EIXO)
    st.plotly_chart(f, width="stretch")
    alvo = {"google_search": ("Marca", "quem busca o nome da empresa já ia abrir a conta", "people searching for the company's name were already going to open an account"),
            "display_programatico": ("Remarketing", "ele mostra anúncio para quem já visitou o site", "it shows ads to people who already visited the site"),
            "afiliados": ("Cupons", "muita gente procura o cupom depois de já ter decidido", "many people look for the coupon after they've already decided")}.get(c)
    if alvo:
        st.warning(L(f"**Cuidado com {alvo[0]}:** {alvo[1]}. A curva parece ótima, mas o MMM não separa campanhas, então vale um teste antes de "
                     "subir a verba.",
                     f"**Careful with {CAMP_EN[alvo[0]]}:** {alvo[2]}. The curve looks great, but the MMM can't separate campaigns, so run a "
                     "test before raising the budget."), icon="👀")
    st.dataframe(pd.DataFrame([{L("Campanha", "Campaign"): camp(q, False), L("Hoje (R$ mil/sem.)", "Today (R$ K/wk)"): prop_k[q],
                                L("Plano (R$ mil/sem.)", "Plan (R$ K/wk)"): P["campanhas"][q],
                                L("Erro no teste (%)", "Test error (%)"): HILL[q].mape_teste,
                                L("Histórico usado (semanas)", "History used (weeks)"): HILL[q].janela} for q in CAMPS[c]]).round(1),
                 hide_index=True, width="stretch")

# ================================================================== CONFIANÇA
with aba[4]:
    st.markdown(L("### Dá para confiar?", "### Can you trust it?"))
    st.markdown(L("O MMM não dá um número, dá uma **faixa**. Quanto mais larga, mais vale testar antes de mexer.",
                  "The MMM doesn't give a number, it gives a **range**. The wider it is, the more it pays to test before moving."))
    lo, hi, es, ve = (mmm_de(P_COM["verba"], q) for q in ("lo", "hi", "est", "verdade"))
    f = go.Figure()
    f.add_scatter(x=[es[q] for q in CANAIS], y=[NOME[q] for q in CANAIS], mode="markers", name=L("Estimativa do MMM", "MMM estimate"),
                  marker=dict(size=12, color=AZUL), error_x=dict(type="data", symmetric=False, array=[hi[q] - es[q] for q in CANAIS],
                                                               arrayminus=[es[q] - lo[q] for q in CANAIS], color=AZUL, thickness=2))
    f.add_scatter(x=[ve[q] for q in CANAIS], y=[NOME[q] for q in CANAIS], mode="markers", name=L("Verdade (simulada)", "Truth (simulated)"),
                  marker=dict(size=12, color=OURO, symbol="diamond"))
    lay(f, 380)
    f.update_xaxes(title=L("Contas por semana no plano com MMM", "Accounts per week in the plan with MMM"), **EIXO)
    st.plotly_chart(f, width="stretch")
    larg = {q: hi[q] / lo[q] for q in CANAIS}
    p1, p2 = sorted(CANAIS, key=larg.get)[-1], sorted(CANAIS, key=larg.get)[0]
    st.markdown(L(f"A faixa mais larga é a de **{NOME[p1]}**: o efeito pode ser de {br(lo[p1])} a {br(hi[p1])} contas por semana. É a primeira "
                  f"candidata a teste. A mais estreita é a de **{NOME[p2]}** ({br(lo[p2])} a {br(hi[p2])}).",
                  f"The widest range is **{NOME[p1]}**: the effect could be anywhere from {br(lo[p1])} to {br(hi[p1])} accounts per week. It's the "
                  f"first candidate for a test. The narrowest is **{NOME[p2]}** ({br(lo[p2])} to {br(hi[p2])})."))
    st.markdown(L("""
#### O que o Dédalo não faz
- **Não separa campanhas pelo MMM.** Dentro da mídia ele depende do que a plataforma mostra.
- **Não prevê sazonalidade.** O plano vale para um mês comum.
- **Não troca o teste.** Mudança grande pede confirmação: [DaVinci](https://testeabdesenho.streamlit.app/) desenha,
  [Multiverso](https://multiverso-geolift.streamlit.app/) mede por região.

#### De onde vem
Junta dois projetos. O [Prisma](https://prisma-mmm.streamlit.app/) explica o MMM a fundo e o
[Ícaro](https://icarocurvahill.streamlit.app/), as curvas por campanha. Aqui os dois usam **a mesma base**, toda sintética: o gasto das
campanhas soma exatamente o gasto da mídia em cada semana, e as curvas do MMM são as treinadas no Prisma com o Google Meridian.
""", """
#### What Dédalo doesn't do
- **It doesn't separate campaigns through the MMM.** Inside a channel it depends on what the platform shows.
- **It doesn't predict seasonality.** The plan holds for an ordinary month.
- **It doesn't replace testing.** Big changes need confirmation: [DaVinci](https://testeabdesenho.streamlit.app/) designs the test,
  [Multiverso](https://multiverso-geolift.streamlit.app/) measures it by region.

#### Where it comes from
It brings two projects together. [Prisma](https://prisma-mmm.streamlit.app/?lang=en) explains the MMM in depth and
[Ícaro](https://icarocurvahill.streamlit.app/?lang=en), the per-campaign curves. Here both use **the same dataset**, fully synthetic: campaign
spend adds up exactly to channel spend every week, and the MMM curves are the ones trained in Prisma with Google Meridian.
"""))

# ================================================================== GLOSSÁRIO
with aba[5]:
    for t, d in L([
        ("MMM (Marketing Mix Modeling)", "Modelo que olha o histórico da empresa toda e estima quanto cada mídia trouxe de verdade."),
        ("Conta incremental", "Conta que não existiria sem a mídia."), ("Conta atribuída", "Conta que a plataforma credita ao anúncio."),
        ("Régua", "Contas incrementais ÷ contas atribuídas. Corrige o que a plataforma mostra."),
        ("Curva de Hill", "Curva que sobe e depois deita: quanto mais verba, menos o próximo real traz."),
        ("Saturação", "Quando a curva deitou e mais verba quase não traz resultado."),
        ("CAC", "Verba ÷ contas novas."), ("LTV", "Margem que uma conta deixa enquanto está ativa."),
        ("LTV:CAC", "Quantas vezes o valor da conta paga o custo dela."),
        ("ROAS ponderado (blended)", "Receita total ÷ verba total."), ("Volta do próximo R$ 1", "Quanto o próximo real gasto traz de LTV. Abaixo de 1, não se paga."),
        ("Erro no teste (MAPE)", "Quanto a curva erra, em média, em semanas que ela não viu."),
    ], [
        ("MMM (Marketing Mix Modeling)", "A model that looks at the whole company's history and estimates how much each channel really brought."),
        ("Incremental account", "An account that wouldn't exist without the media."), ("Attributed account", "An account the platform credits to the ad."),
        ("Yardstick", "Incremental accounts ÷ attributed accounts. It corrects what the platform shows."),
        ("Hill curve", "A curve that rises and then flattens: the more budget, the less the next real brings."),
        ("Saturation", "When the curve has flattened and more budget barely brings results."),
        ("CAC", "Budget ÷ new accounts."), ("LTV", "The margin an account leaves while it's active."),
        ("LTV:CAC", "How many times an account's value covers its cost."),
        ("Blended ROAS", "Total revenue ÷ total budget."), ("Return on the next R$ 1", "How much LTV the next real brings. Below 1, it doesn't pay off."),
        ("Test error (MAPE)", "How much the curve misses, on average, on weeks it hasn't seen."),
    ]):
        st.markdown(md(f"**{t}**: {d}"))
st.divider()
st.caption(L("Base sintética. Por Gabriela Gatti Rodrigues.", "Synthetic data. By Gabriela Gatti Rodrigues.")
           + " · [Portfólio](https://gabigattirodrigues.github.io/)")
