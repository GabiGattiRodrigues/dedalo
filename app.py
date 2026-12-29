"""Dédalo: quanto investir em cada mídia, do canal até a campanha."""
import base64
import importlib
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# No Streamlit Cloud, uma atualização pode trazer o app.py novo e manter na memória os módulos antigos.
# Aqui eles são relidos sempre que o arquivo mudou.
for _nome in ("dedalo.i18n", "dedalo.modelo", "dedalo.decisao"):
    _novo = _nome not in sys.modules
    _mod = importlib.import_module(_nome)
    _data = Path(_mod.__file__).stat().st_mtime_ns
    if not _novo and getattr(_mod, "_lido_em", None) != _data:
        importlib.reload(_mod)
    _mod._lido_em = _data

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
.caixa {background:rgba(47,111,159,.10); border-left:4px solid #2f6f9f; padding:12px 16px; border-radius:6px; margin:6px 0 14px;}
.passo {background:rgba(217,150,43,.13); border-left:4px solid #d9962b; padding:12px 16px; border-radius:6px; margin:6px 0 14px;}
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
    """Recebe R$ mil. A partir de um milhão, escreve em milhões: 1798 vira R$ 1,80 milhão, não R$ 1.798 mil."""
    if abs(v) >= 999.5:
        m = v / 1000
        return f"R$ {br(m, 2)}" + L(" milhões" if abs(round(m, 2)) >= 2 else " milhão", "M")
    return f"R$ {br(v, casas)}{MIL}"


def campo_reais(onde, rotulo, padrao, minimo, maximo, chave, ajuda=""):
    """Campo de verba em reais, com pontos (1.798.000). Também entende "1,8 milhão" e "900 mil". Devolve em R$ mil."""
    k_ = f"{chave}_{padrao}_{i18n.idioma()}"
    escrever = lambda mil: f"{int(round(mil * 1000)):,}" if EN else f"{int(round(mil * 1000)):,}".replace(",", ".")

    def ler(texto):
        t = texto.lower().replace("r$", "").strip()
        n = re.search(r"\d[\d.,]*", t)
        if not n:
            return None
        n = n.group().rstrip(".,")
        fator = 1000 if re.search(r"mi(?!l\b)|m\b", t) else 1 if re.search(r"mil\b|k\b", t) else None
        if fator is None:                                    # valor inteiro: pontos e vírgulas só separam
            n = re.sub(r"[.,]\d{1,2}$", "", n)               # tira os centavos, se houver
            return float(re.sub(r"[.,]", "", n)) / 1000
        n = n.replace(",", "") if EN else n.replace(".", "").replace(",", ".") if "," in n else n
        return float(n) * fator

    def arrumar():
        v = ler(st.session_state[k_])
        aviso = ""
        if v is None:
            v, aviso = padrao, L("Não entendi o valor e voltei para o inicial.", "I couldn't read that value, so I went back to the initial one.")
        elif not minimo <= v <= maximo:
            v = min(max(v, minimo), maximo)
            aviso = L(f"Ajustei para {brl(v)}: aqui dá para usar de {brl(minimo)} a {brl(maximo)}.", f"Adjusted to {brl(v)}: this accepts from {brl(minimo)} to {brl(maximo)}.")
        st.session_state[k_], st.session_state[k_ + "_v"], st.session_state[k_ + "_a"] = escrever(v), v, aviso

    if k_ not in st.session_state:
        st.session_state[k_] = escrever(st.session_state.get(k_ + "_v", padrao))
    onde.text_input(rotulo, key=k_, on_change=arrumar,
                    help=(ajuda + " " + L(f"De {brl(minimo)} a {brl(maximo)}.", f"From {brl(minimo)} to {brl(maximo)}.")).strip().replace("$", "\\$"))
    if st.session_state.get(k_ + "_a"):
        onde.caption("⚠️ " + st.session_state[k_ + "_a"].replace("$", "\\$"))
    return float(st.session_state.get(k_ + "_v", padrao))


def md(t):
    """Escapa o cifrão, que no markdown viraria fórmula."""
    return t.replace("$", "\\$")


def caixa(t, classe="caixa"):
    st.markdown(f'<div class="{classe}">{t}</div>', unsafe_allow_html=True)


EIXO = dict(showgrid=True, gridcolor="rgba(128,128,128,0.15)", zeroline=False, linecolor="rgba(128,128,128,0.4)")


def lay(fig, altura=340, **kw):
    # dragmode=False: no celular, arrastar o dedo rola a página em vez de dar zoom no gráfico
    fig.update_layout(**{**dict(height=altura, dragmode=False, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="rgba(0,0,0,0)",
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

ADS = pd.read_csv(RAIZ / "dados/mmm_adstock.csv").set_index("canal")
SAZ = pd.read_csv(RAIZ / "dados/sazonalidade.csv")

# ------------------------------------------------------------------ capa
i18n.seletor()
h1, h2 = st.columns([1, 1.25], vertical_alignment="center", gap="large")
with h1:
    st.image(str(RAIZ / "assets/capa.jpg"), width="stretch")
    st.caption(L("Imagem: [blog.voeventonorte.com.br](https://blog.voeventonorte.com.br/mitogrego_dedalo_icaro/), autoria não identificada.",
                 "Image: [blog.voeventonorte.com.br](https://blog.voeventonorte.com.br/mitogrego_dedalo_icaro/), artist unknown."))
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
orc_mes = campo_reais(e1, L(f"Verba de {MESES[mes.month - 1]}/{mes.year} (R$)", f"Budget for {MESES[mes.month - 1]} {mes.year} (R$)"),
                      int(np.clip(round(total_hoje * SEM_MES), v_min, v_max)), v_min, v_max, "verba_mes",
                      ajuda=L(f"Começa no ritmo das últimas {SEM_HOJE} semanas.", f"Starts at the pace of the last {SEM_HOJE} weeks."))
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
# contas esperadas por campanha: o total da mídia repartido pelo peso de cada curva de Hill
ATR_K = {k: float(HILL[k].prever(P["campanhas"][k])) for k in TODAS}
CONTAS_K = {k: P["contas"][c] * ATR_K[k] / max(sum(ATR_K[q] for q in CAMPS[c]), 1e-9) for c in CANAIS for k in CAMPS[c]}


def linha(gasto, contas, c):
    """CAC, LTV, ROI e ROAS de uma mídia ou campanha (gasto em R$ mil)."""
    g, n = max(gasto * 1000, 1e-9), max(contas, 1e-9)
    return dict(cac=g / n, ltv=LTV[c], ltv_cac=n * LTV[c] / g, roi=(n * LTV[c] / g - 1) * 100, roas=n * VAL[c]["receita_12m"] / g)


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

# ------------------------------------------------------------------ faixa de erro do MMM
def faixas():
    """Contas por semana no plano, no cenário baixo e no alto do MMM (intervalo de 90%).

    No total, os erros se somam em quadratura: supõe que o erro de uma mídia não depende do erro das outras.
    Somar todos os piores casos daria uma faixa larga demais.
    """
    est = P["contas"]
    lim = {k: {c: float(MMM[c][k].prever(P["verba"][c])) * P["ganho"][c] for c in CANAIS} for k in ("lo", "hi")}
    lim = {"lo": {c: min(lim["lo"][c], est[c]) for c in CANAIS}, "hi": {c: max(lim["hi"][c], est[c]) for c in CANAIS}}
    tot = {}
    for nome_, peso in (("contas", dict.fromkeys(CANAIS, 1)), ("ltv", LTV)):
        meio = sum(est[c] * peso[c] for c in CANAIS)
        tot[nome_] = [meio - np.sqrt(sum(((est[c] - lim["lo"][c]) * peso[c]) ** 2 for c in CANAIS)),
                      meio + np.sqrt(sum(((lim["hi"][c] - est[c]) * peso[c]) ** 2 for c in CANAIS))]
    return lim, tot


# ------------------------------------------------------------------ a resposta em poucas linhas
muda_v = {c: (P["verba"][c] - prop_c[c]) * SEM_MES for c in CANAIS}
relev = .02 * orc_mes
sobem = [c for c in sorted(CANAIS, key=lambda c: -muda_v[c]) if muda_v[c] > relev][:2]
descem = [c for c in sorted(CANAIS, key=lambda c: muda_v[c]) if muda_v[c] < -relev][:2]
ganho_ltv = (R["valor"] / R0["valor"] - 1) * 100
if sobem and descem and ganho_ltv > .5:
    e_ = L(" e ", " and ")
    lista = lambda cs: e_.join(f"**{NOME[c]}** ({brl(abs(muda_v[c]))})" for c in cs)
    st.success(md(L(f"**Resposta curta:** com os mesmos {brl(orc_mes)}, dá para ganhar cerca de **{br(ganho_ltv, 1)}% a mais de LTV** no mês. "
                    f"Tire de {lista(descem)} e ponha em {lista(sobem)}.",
                    f"**Short answer:** with the same {brl(orc_mes)}, you can earn about **{br(ganho_ltv, 1)}% more LTV** this month. "
                    f"Take from {lista(descem)} and put into {lista(sobem)}.")
                  + ("" if com else L(" *A conta usa o que as plataformas mostram, então teste antes de mudar muito entre mídias.*",
                                      " *This uses what the platforms report, so test before moving a lot across channels.*"))), icon="🎯")
else:
    st.info(L("**Resposta curta:** a divisão de hoje já está perto da melhor para esta verba. Mexer traz pouco ganho.",
              "**Short answer:** today's split is already close to the best one for this budget. Moving it brings little."), icon="🎯")

aba = st.tabs([L("O plano do mês", "This month's plan"), (L("Como o MMM acerta a verba", "How the MMM sets the budget") if com else
                L("Como a curva de Hill acerta a verba", "How the Hill curve sets the budget")),
               L("Quando investir", "When to invest"), L("🎮 Simulador", "🎮 Simulator"), L("Com ou sem MMM", "With or without MMM"), L("Dentro de cada mídia", "Inside each channel"),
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
    k = st.columns(4) + st.columns(4)
    k[0].metric(L("Contas que a mídia traz", "Accounts media brings") if com else L("Contas segundo a plataforma", "Accounts per the platforms"),
                br(R["contas"] * SEM_MES), dif("contas"), help=vs)
    k[1].metric("CAC", reais(R["cac"]), dif("cac"), delta_color="inverse", help=L("Verba ÷ contas. ", "Budget ÷ accounts. ") + vs)
    k[2].metric(L("LTV por conta", "LTV per account"), reais(R["valor"] / R["contas"]),
                help=L("Margem que cada conta deixa enquanto está ativa.", "The margin each account leaves while it's active."))
    k[3].metric("LTV:CAC", f"{br(R['ltv_cac'], 2)}×", dif("ltv_cac"),
                help=L("Quantas vezes o valor da conta paga o custo dela. ", "How many times an account's value covers its cost. ") + vs)
    k[4].metric(L("ROI esperado", "Expected ROI"), f"{br((R['ltv_cac'] - 1) * 100)}%",
                f"{br((R['ltv_cac'] - R0['ltv_cac']) * 100, 1)} p.p.",
                help=L("(LTV − verba) ÷ verba. 100% = cada R$ 1 volta e traz mais R$ 1. ",
                       "(LTV − budget) ÷ budget. 100% = each R$ 1 comes back with another R$ 1. ").replace("$", "\\$") + vs)
    k[5].metric(L("ROAS ponderado (12 meses)", "Blended ROAS (12 months)"), f"{br(R['roas'], 2)}×", dif("roas"),
                help=L("Receita de 12 meses de todas as contas ÷ verba total. ", "12-month revenue from all accounts ÷ total budget. ") + vs)
    k[6].metric(L("Tempo para se pagar", "Payback"), f"{br(R['payback'], 1)} {L('meses', 'months')}", dif("payback"), delta_color="inverse", help=vs)
    k[7].metric(L("LTV menos verba", "LTV minus budget"), brl(R["sobra_mil"] * SEM_MES), dif("sobra_mil"), help=vs)

    if com:
        FX, FT = faixas()
        n_lo, n_hi = (x * SEM_MES for x in FT["contas"])
        roi_lo, roi_hi = ((x / (orc * 1000) - 1) * 100 for x in FT["ltv"])
        caixa(L(f"<b>Quanto confiar nesses números?</b> O MMM tem margem de erro. Com 90% de confiança, o plano traz entre <b>{br(n_lo)} e {br(n_hi)} contas</b>, "
                f"com CAC entre <b>{reais(orc_mes * 1000 / n_hi)} e {reais(orc_mes * 1000 / n_lo)}</b> e ROI entre <b>{br(roi_lo)}% e {br(roi_hi)}%</b>. "
                "Use a faixa para definir a meta e o número do meio para acompanhar.",
                f"<b>How much can you trust these numbers?</b> The MMM has a margin of error. With 90% confidence, the plan brings between <b>{br(n_lo)} and {br(n_hi)} accounts</b>, "
                f"with CAC between <b>{reais(orc_mes * 1000 / n_hi)} and {reais(orc_mes * 1000 / n_lo)}</b> and ROI between <b>{br(roi_lo)}% and {br(roi_hi)}%</b>. "
                "Use the range to set the target and the middle number to track it."))
        st.caption(L("A faixa do total supõe que o erro de uma mídia não depende do erro das outras. Se dependerem, ela fica mais larga.",
                     "The total range assumes one channel's error doesn't depend on the others'. If it does, the range gets wider."))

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

    COLS = {"cac": "CAC (R$)", "ltv": "LTV (R$)", "ltv_cac": "LTV:CAC", "roi": L("ROI esperado (%)", "Expected ROI (%)"),
            "roas": L("ROAS 12 meses", "12-month ROAS")}
    FMT = {"CAC (R$)": "%.0f", "LTV (R$)": "%.0f", "LTV:CAC": "%.2f", COLS["roi"]: "%.0f", COLS["roas"]: "%.2f"}
    c_mid, c_v, c_n = L("Mídia", "Channel"), L("Verba (R$ mil)", "Budget (R$ K)"), L("Contas esperadas", "Expected accounts")
    tm = pd.DataFrame([{c_mid: NOME[c], c_v: P["verba"][c] * SEM_MES, c_n: P["contas"][c] * SEM_MES,
                        **({L("Contas: faixa de 90%", "Accounts: 90% range"): f"{br(FX['lo'][c] * SEM_MES)} {L('a', 'to')} {br(FX['hi'][c] * SEM_MES)}",
                            L("CAC: faixa de 90% (R$)", "CAC: 90% range (R$)"): f"{br(P['verba'][c] * 1000 / FX['hi'][c])} {L('a', 'to')} {br(P['verba'][c] * 1000 / FX['lo'][c])}"} if com else {}),
                        **{COLS[a]: x for a, x in linha(P["verba"][c], P["contas"][c], c).items()}} for c in reversed(ordem)])
    st.dataframe(tm, hide_index=True, width="stretch", column_config={
        n: st.column_config.NumberColumn(format=f_) for n, f_ in {**FMT, c_v: "%.0f", c_n: "%.0f"}.items()})

    st.markdown(L("#### 2º: a verba sugerida para cada campanha", "#### 2nd: the suggested budget for each campaign"))
    c_camp, c_hj, c_pl, c_var, c_faz = (L("Campanha", "Campaign"), L("Hoje (R$ mil)", "Today (R$ K)"), L("Verba sugerida (R$ mil)", "Suggested budget (R$ K)"),
                                       L("Variação (%)", "Change (%)"), L("O que fazer", "What to do"))
    var = {q: P["campanhas"][q] / prop_k[q] - 1 for q in TODAS}
    ks = [q for c in reversed(ordem) for q in sorted(CAMPS[c], key=lambda q: -P["campanhas"][q])]
    f = go.Figure()
    f.add_bar(y=[camp(q) for q in ks[::-1]], x=[prop_k[q] * SEM_MES for q in ks[::-1]], orientation="h", name=L("Hoje", "Today"), marker_color=CINZA)
    f.add_bar(y=[camp(q) for q in ks[::-1]], x=[P["campanhas"][q] * SEM_MES for q in ks[::-1]], orientation="h", name=L("Verba sugerida", "Suggested budget"),
              marker_color=OURO, text=[br(P["campanhas"][q] * SEM_MES) for q in ks[::-1]], textposition="outside")
    lay(f, 620, barmode="group", bargap=.3)
    f.update_xaxes(title=L("R$ mil no mês", "R$ K in the month"), **EIXO)
    st.plotly_chart(f, width="stretch")
    lk = {q: linha(P["campanhas"][q], CONTAS_K[q], q.split("|")[0]) for q in ks}
    tb = pd.DataFrame([{c_camp: camp(q), c_pl: P["campanhas"][q] * SEM_MES, c_var: var[q] * 100, c_n: CONTAS_K[q] * SEM_MES,
                        **{COLS[a]: lk[q][a] for a in ("cac", "ltv", "roi", "roas")},
                        c_faz: (L("▲ Aumentar", "▲ Increase") if var[q] > .1 else L("▼ Reduzir", "▼ Reduce") if var[q] < -.1 else L("● Manter", "● Keep"))
                        + (L(" · 👀 testar antes", " · 👀 test first") if var[q] > .1 and q.split("|")[1] in SUSPEITAS else ""),
                        c_hj: prop_k[q] * SEM_MES} for q in ks])
    st.dataframe(tb, hide_index=True, width="stretch", height=38 + 35 * len(tb), column_config={
        n: st.column_config.NumberColumn(format=f_) for n, f_ in {**FMT, c_pl: "%.0f", c_hj: "%.0f", c_var: "%+.0f", c_n: "%.0f"}.items()} | {c_faz: st.column_config.TextColumn(width=210)})
    st.caption(L("“Hoje” já está ajustado para o tamanho da verba informada. Nenhuma campanha passa do maior gasto semanal que já teve. "
                 "👀 = campanha que costuma pegar gente que já viria (marca, remarketing, cupom): a curva dela pode ser otimista. ROI negativo = campanha que só está no plano por causa do gasto mínimo.",
                 "“Today” is already scaled to the budget entered. No campaign goes above the highest weekly spend it has had. "
                 "👀 = a campaign that often catches people who would come anyway (brand, remarketing, coupons): its curve may be optimistic. Negative ROI = a campaign that's only in the plan because of the minimum spend.")
               + (L(" O MMM dá as contas da mídia inteira; a parte de cada campanha é repartida pela curva de Hill.",
                    " The MMM gives the whole channel's accounts; each campaign's share is split by its Hill curve.") if com else ""))
    st.download_button(L("Baixar o plano (CSV)", "Download the plan (CSV)"), tb.round(1).to_csv(index=False, **CSV).encode("utf-8-sig"),
                       "dedalo_plano.csv", "text/csv")

    st.markdown(L("#### Até onde vale subir a verba", "#### How far it pays to raise the budget"))
    f = go.Figure(go.Scatter(x=FR.gasto * SEM_MES / 1000, y=FR.volta, line=dict(color=AZUL_ESC, width=2.5),
                             hovertemplate=L("Verba: R$ %{x:,.2f} milhões<br>Próximo R$ 1 volta como R$ %{y:.2f}",
                                             "Budget: R$ %{x:,.2f}M<br>Next R$ 1 returns R$ %{y:.2f}") + "<extra></extra>"))
    f.add_hline(y=1, line=dict(color=VERMELHO, dash="dash", width=1.5), annotation_text=L("abaixo daqui não se paga", "below this it doesn't pay off"),
                annotation_position="bottom left")
    f.add_vline(x=orc_mes / 1000, line=dict(color=OURO, width=2), annotation_text=L("sua verba", "your budget"))
    lay(f, 320, showlegend=False)
    f.update_xaxes(title=L("Verba do mês (R$ milhões)", "Monthly budget (R$ M)"), tickformat=",.1f", **EIXO)
    f.update_yaxes(title=L("LTV por R$ 1 a mais", "LTV per extra R$ 1"), rangemode="tozero", **EIXO)
    st.plotly_chart(f, width="stretch")

    st.markdown(L("#### O CAC subiu ou o ROAS caiu? Pergunte à Abigail", "#### CAC went up or ROAS dropped? Ask Abigail"))
    fala = L("O Dédalo decide <b>para onde vai a verba</b>. Quem explica <b>o que aconteceu com as campanhas</b> é a <b>Abigail</b>, a agente de Marketing e CRM do Dashboard "
            "Inteligente. Experimente perguntar a ela: <i>“por que o ROAS caiu?”</i>, <i>“quais as campanhas com o pior CAC?”</i> ou <i>“onde investir a verba?”</i>.",
            "Dédalo decides <b>where the budget goes</b>. The one who explains <b>what happened to the campaigns</b> is <b>Abigail</b>, the Marketing and CRM agent in the "
            "Dashboard Inteligente. Try asking her: <i>“why did ROAS drop?”</i>, <i>“which campaigns have the worst CAC?”</i> or <i>“where should I invest the budget?”</i>.")
    foto = base64.b64encode((RAIZ / "assets/abigail.png").read_bytes()).decode()
    st.markdown(f'<div style="display:flex;gap:16px;align-items:center;margin-bottom:16px"><img src="data:image/png;base64,{foto}" alt="Abigail" '
                f'style="width:96px;flex:none"><div class="caixa" style="flex:1">{fala}</div></div>', unsafe_allow_html=True)
    st.link_button(L("Conversar com a Abigail ↗", "Chat with Abigail ↗"), "https://dashboardinteligente.streamlit.app/?agente=marketing" + L("", "&lang=en"))
    st.caption(L("Ela responde sobre as campanhas da base dela, que é outra. A ligação é de uso: ela acha o problema, o Dédalo divide a verba.",
                 "She answers about the campaigns in her own dataset, which is a different one. The link is in how you use them: she finds the problem, Dédalo splits the budget."))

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

# ================================================================== QUANDO INVESTIR
mix = {c: {k: P["campanhas"][k] / max(P["verba"][c], 1e-9) for k in CAMPS[c]} for c in CANAIS}


def resposta(c, x):
    """Contas por semana da mídia com gasto x, mantendo a divisão de campanhas do plano."""
    if com:
        return MMM[c]["est"].prever(x) * P_COM["ganho"][c]
    return sum(HILL[k].prever(np.asarray(x) * mix[c][k]) for k in CAMPS[c])


with aba[2]:
    st.markdown(L("### Quando investir", "### When to invest"))
    st.markdown(L("O plano do mês diz **quanto e onde**. Aqui a pergunta é **quando**: todo mês igual ou em pulsos? E em qual época do ano?",
                  "The monthly plan says **how much and where**. Here the question is **when**: the same every month or in pulses? And at what "
                  "time of year?"))
    if com:
        st.markdown(L("#### 1. Quanto tempo o anúncio continua rendendo (adstock)", "#### 1. How long the ad keeps working (adstock)"))
        st.markdown(L("Quem vê um anúncio hoje pode abrir a conta só daqui a duas semanas. Esse efeito que fica é o **adstock**, e cada mídia tem o seu.",
                      "Someone who sees an ad today may only open the account two weeks later. That lingering effect is **adstock**, and each channel "
                      "has its own."))
        f = go.Figure()
        for c, cor in zip(CANAIS, (AZUL, OURO, VERDE, VERMELHO, "#8a5cd6", CINZA_ESC)):
            f.add_scatter(x=list(range(1, D.LAG + 1)), y=D.pesos_adstock(ADS.media[c]) * 100, name=NOME[c], mode="lines+markers", line=dict(color=cor, width=2.5),
                          hovertemplate=L("Semana %{x}: %{y:.0f}% do efeito", "Week %{x}: %{y:.0f}% of the effect") + f"<extra>{NOME[c]}</extra>")
        lay(f, 380)
        f.update_xaxes(title=L("Semanas depois do investimento (1 = a própria semana)", "Weeks after spending (1 = the same week)"), dtick=1, **EIXO)
        f.update_yaxes(title=L("% do efeito total", "% of the total effect"), rangemode="tozero", **EIXO)
        st.plotly_chart(f, width="stretch")
        w1 = {c: D.pesos_adstock(ADS.media[c])[0] * 100 for c in CANAIS}
        ate90 = lambda k: int(np.argmax(np.cumsum(D.pesos_adstock(k)) >= .9)) + 1
        st.dataframe(pd.DataFrame([{L("Mídia", "Channel"): NOME[c], L("Efeito na própria semana (%)", "Effect in the same week (%)"): round(w1[c]),
                                    L("Efeito que fica para depois (%)", "Effect that carries over (%)"): round(100 - w1[c]),
                                    L("Semanas até sair 90% do efeito", "Weeks until 90% of the effect"): ate90(ADS.media[c]),
                                    L("Faixa do MMM (semanas)", "MMM range (weeks)"): f"{ate90(ADS.lo[c])}–{ate90(ADS.hi[c])}"} for c in CANAIS]),
                     hide_index=True, width="stretch")
        dur, cur = max(CANAIS, key=ADS.media.get), min(CANAIS, key=ADS.media.get)
        caixa(L(f"<b>Exemplo com R$ 100 mil numa semana só:</b> em <b>{NOME[dur]}</b>, {br(w1[dur])}% do efeito sai na própria semana e "
                f"{br(100 - w1[dur])}% vem depois. Em <b>{NOME[cur]}</b>, {br(w1[cur])}% sai na hora. Na prática, {NOME[cur]} para de render quase junto "
                f"com a verba, e {NOME[dur]} aguenta melhor uma pausa curta.",
                f"<b>Example with R$ 100K in a single week:</b> in <b>{NOME[dur]}</b>, {br(w1[dur])}% of the effect comes in the same week and "
                f"{br(100 - w1[dur])}% comes later. In <b>{NOME[cur]}</b>, {br(w1[cur])}% comes right away. In practice, {NOME[cur]} stops working almost as "
                f"soon as the money stops, and {NOME[dur]} copes better with a short pause."), "passo")
        st.caption(L("A faixa é larga em quase todas: o MMM não tem muita certeza da duração. Use como direção.",
                     "The range is wide for almost all of them: the MMM isn't very sure about the duration. Use it as a direction."))
        decay = ADS.media.to_dict()
    else:
        st.info(L("**Sem MMM não dá para medir o adstock**, o efeito que fica para as semanas seguintes. As contas abaixo supõem que todo o efeito sai "
                  "na própria semana, então os pulsos parecem piores do que são. Com MMM, a perda de alternar semanas é bem menor.",
                  "**Without the MMM there's no way to measure adstock**, the effect that carries over. The math below assumes the whole effect happens in "
                  "the same week, so pulses look worse than they are. With the MMM, the loss from alternating weeks is much smaller."), icon="📈")
        decay = {c: 0.0 for c in CANAIS}

    st.markdown(L("#### 2. Pulsos ou investimento uniforme?", "#### 2. Pulses or even spending?") if com else
                L("#### 1. Pulsos ou investimento uniforme?", "#### 1. Pulses or even spending?"))
    st.markdown(md(L(f"A mesma verba do ano ({brl(sum(P['verba'].values()) * 52)}, o ritmo do seu plano), gasta de seis jeitos diferentes.",
                     f"The same annual budget ({brl(sum(P['verba'].values()) * 52)}, your plan's pace), spent in six different ways.")))
    ROT = L({"uniforme": "Igual o ano todo", "pulso": "1 semana sim, 1 não", "meses_alternados": "1 mês sim, 1 não", "trimestre": "1 mês por trimestre",
             "semestre": "Tudo em 6 meses", "um_mes": "Tudo em 1 mês"},
            {"uniforme": "Even all year", "pulso": "1 week on, 1 off", "meses_alternados": "1 month on, 1 off", "trimestre": "1 month per quarter",
             "semestre": "All in 6 months", "um_mes": "All in 1 month"})
    vis = st.selectbox(L("Ver", "View"), ["total"] + CANAIS, format_func=lambda c: L("Todas as mídias", "All channels") if c == "total" else NOME[c], key="vis_pulso")
    alvo_c = CANAIS if vis == "total" else [vis]
    vb = {c: P["verba"][c] for c in alvo_c}
    maxc = {c: float(base[f"gasto_{c}"].max()) for c in CANAIS}
    sims = []
    for q, liga in D.CALENDARIOS.items():
        n = D.simular_calendario(liga, vb, resposta, decay)
        gasto = sum(vb.values()) * 52
        val_ = sum(n[c] * LTV[c] for c in alvo_c) / 1000
        pico = max(vb[c] * 52 / np.sum(liga) / maxc[c] for c in alvo_c)
        sims.append(dict(q=q, contas=sum(n.values()), valor=val_, gasto=gasto, pico=pico))
    sims = pd.DataFrame(sims).set_index("q")
    ind = sims.valor / sims.valor["uniforme"] * 100
    f = go.Figure(go.Bar(x=[ROT[q] for q in sims.index], y=ind, text=[br(x) for x in ind], textposition="outside",
                         marker_color=[OURO if q == ind.idxmax() else ("#a9c6da" if sims.pico[q] > 1.2 else AZUL) for q in sims.index]))
    lay(f, 360, showlegend=False)
    f.update_yaxes(title=L("LTV do ano (igual o ano todo = 100)", "Annual LTV (even all year = 100)"), range=[0, 118], **EIXO)
    st.plotly_chart(f, width="stretch")
    st.dataframe(pd.DataFrame({L("Jeito de investir", "Way of spending"): [ROT[q] for q in sims.index], L("Contas no ano", "Accounts in the year"): sims.contas.values,
                               "CAC (R$)": sims.gasto.values * 1000 / sims.contas.values, L("ROI esperado (%)", "Expected ROI (%)"): (sims.valor.values / sims.gasto.values - 1) * 100,
                               L("Perde vs. uniforme (%)", "Loss vs. even (%)"): (ind.values - 100),
                               L("Confiança", "Confidence"): [L("Baixa: gasto nunca testado", "Low: spend never tested") if x > 1.2 else L("Dentro do já visto", "Within past range") for x in sims.pico]}),
                 hide_index=True, width="stretch", column_config={n: st.column_config.NumberColumn(format="%.0f") for n in
                 [L("Contas no ano", "Accounts in the year"), "CAC (R$)", L("ROI esperado (%)", "Expected ROI (%)"), L("Perde vs. uniforme (%)", "Loss vs. even (%)")]})
    caixa(L(f"<b>Resposta: investir igual rende mais.</b> Alternar semanas perde cerca de {br(100 - ind['pulso'])}%, alternar meses {br(100 - ind['meses_alternados'])}% e "
            f"pôr tudo em 1 mês {br(100 - ind['um_mes'])}%. O motivo é a saturação: num pulso, a mídia recebe o dobro de verba de uma vez e entra na parte da curva que já "
            "deitou.",
            f"<b>Answer: spending evenly earns more.</b> Alternating weeks loses about {br(100 - ind['pulso'])}%, alternating months {br(100 - ind['meses_alternados'])}% and "
            f"putting everything in 1 month {br(100 - ind['um_mes'])}%. The reason is saturation: in a pulse, the channel gets twice the money at once and lands on the "
            "flat part of the curve.") + (L(" O adstock ameniza quando a pausa é curta: por isso alternar semanas perde bem menos do que alternar meses.",
                                            " Adstock softens it when the pause is short: that's why alternating weeks loses far less than alternating months.") if com else ""))
    st.markdown(L("👉 Quer testar outro calendário? Vá para a aba **🎮 Simulador**.", "👉 Want to try another schedule? Go to the **🎮 Simulator** tab."))
    st.markdown(L("**Quando o pulso faz sentido:** verba pequena demais para manter todas as mídias no ar, lançamento ou data comercial. Nesse caso, prefira pausas "
                  "curtas.", "**When pulses make sense:** a budget too small to keep every channel on, a launch or a commercial date. In that case, prefer short "
                             "pauses."))
    if com:
        st.caption(L("O MMM do Prisma foi montado com curvas que já nascem deitando (formato C). Se uma mídia precisar de um volume mínimo para engrenar (formato S), "
                     "o pulso perde menos do que aparece aqui.",
                     "Prisma's MMM uses curves that flatten from the start (C shape). If a channel needs a minimum volume to take off (S shape), pulses lose less than "
                     "shown here."))

    st.markdown(L("#### 3. Em que época do ano intensificar?", "#### 3. What time of year to push harder?") if com else
                L("#### 2. Em que época do ano intensificar?", "#### 2. What time of year to push harder?"))
    indice = SAZ["mmm" if com else "bruto"].to_numpy()
    nomes_m = [MESES[m - 1] for m in SAZ.mes]
    f = go.Figure()
    f.add_bar(x=nomes_m, y=(SAZ.bruto - 1) * 100, name=L("Contas de cada mês (dado bruto)", "Accounts each month (raw data)"), marker_color=CINZA)
    if com:
        f.add_bar(x=nomes_m, y=(SAZ.mmm - 1) * 100, name=L("Procura natural (MMM)", "Natural demand (MMM)"), marker_color=AZUL)
    lay(f, 340, barmode="group")
    f.update_yaxes(title=L("% acima ou abaixo da média", "% above or below average"), **EIXO)
    st.plotly_chart(f, width="stretch")
    top = [nomes_m[i] for i in np.argsort(-indice)[:3]]
    if com:
        st.markdown(L(f"No dado bruto, **novembro** parece o melhor mês. O MMM mostra que não é procura: é a **promoção da Black Friday e a verba extra**. Tirando isso, as pessoas "
                      f"procuram mais em **{top[0]}, {top[1]} e {top[2]}**.",
                      f"In the raw data, **November** looks like the best month. The MMM shows it isn't demand: it's the **Black Friday promotion and the extra budget**. "
                      f"Without them, people look for it most in **{top[0]}, {top[1]} and {top[2]}**."))
    else:
        st.warning(L(f"No dado bruto, os meses mais fortes são **{top[0]}, {top[1]} e {top[2]}**. Mas sem MMM não dá para saber se foi procura, promoção ou a própria verba.",
                     f"In the raw data, the strongest months are **{top[0]}, {top[1]} and {top[2]}**. But without the MMM there's no way to tell whether it was demand, promotions "
                     "or the budget itself."), icon="📈")
    caixa(L("<b>O porém:</b> mês com mais procura não é, sozinho, mês em que o anúncio rende mais. Muita gente viria de qualquer jeito. O modelo "
            "<b>não mede</b> se o anúncio funciona melhor na alta, então isso é uma hipótese sua. Escolha abaixo e veja o que muda.",
            "<b>The catch:</b> a month with more demand isn't, by itself, a month when ads work better. Many people would come anyway. The model <b>doesn't measure</b> "
            "whether ads work better in high season, so that's your assumption. Choose below and see what changes."), "passo")
    sens = st.select_slider(L("Se a procura sobe 10%, o anúncio rende...", "If demand goes up 10%, the ad earns..."), [0.0, .5, 1.0, 1.5, 2.0], value=1.0,
                            format_func=lambda x: L("igual", "the same") if x == 0 else L(f"{br(x * 10)}% a mais", f"{br(x * 10)}% more"))
    orc_ano = orc * 52
    cv, cn = D.ajustar_fronteira(FR.gasto, FR.valor), D.ajustar_fronteira(FR.gasto, FR.contas)   # curva suave de verba × resultado
    vs_ = cv.prever
    ano, mult = D.dividir_ano(orc_ano, vs_, indice, sens, float(FR.gasto.min()), float(FR.gasto.max()))
    sem_m = 52 / 12
    igual = np.full(12, orc_ano / 12)
    ltv_mes = lambda b: vs_(b / sem_m) * mult * sem_m / 1000
    cont_mes = cn.prever(ano / sem_m) * mult * sem_m
    f = go.Figure()
    f.add_bar(x=nomes_m, y=ano / 1000, marker_color=[OURO if a > orc_ano / 12 * 1.05 else AZUL for a in ano], text=[br(a / 1000, 2) for a in ano], textposition="inside", insidetextanchor="end")
    f.add_hline(y=orc_ano / 12000, line=dict(color=CINZA_ESC, dash="dash", width=1.5))
    lay(f, 340, showlegend=False)
    f.update_yaxes(title=L("Verba do mês (R$ milhões)", "Monthly budget (R$ M)"), tickformat=",.1f", range=[0, max(ano) / 1000 * 1.15], **EIXO)
    st.plotly_chart(f, width="stretch")
    ganho_ano = (ltv_mes(ano).sum() / ltv_mes(igual).sum() - 1) * 100
    fortes = [nomes_m[i] for i in range(12) if ano[i] > orc_ano / 12 * 1.05]
    if sens == 0:
        st.success(L("**Se o anúncio rende igual o ano todo, não há mês melhor:** o certo é dividir por igual. É o que o MMM supõe.",
                     "**If ads work the same all year, there's no best month:** split it evenly. That's what the MMM assumes."), icon="📅")
    else:
        st.success(L(f"**Com essa hipótese, vale intensificar em {', '.join(fortes) if fortes else top[0]}** (barras douradas) e aliviar na baixa. O ganho sobre dividir por igual é de "
                     f"**{br(ganho_ano, 1)}%** de LTV no ano." + (" É pouco: escolher bem **onde** investir pesa muito mais do que **quando**." if ganho_ano < 1 else ""),
                     f"**Under this assumption, push harder in {', '.join(fortes) if fortes else top[0]}** (gold bars) and ease off in low season. The gain over an even split is "
                     f"**{br(ganho_ano, 1)}%** of annual LTV." + (" That's small: choosing **where** to invest matters far more than **when**." if ganho_ano < 1 else "")), icon="📅")
    with st.expander(L("Ver mês a mês: verba, contas, CAC e ROI", "See month by month: budget, accounts, CAC and ROI")):
        st.dataframe(pd.DataFrame({L("Mês", "Month"): nomes_m, L("Verba (R$ mil)", "Budget (R$ K)"): ano, L("Contas esperadas", "Expected accounts"): cont_mes,
                                   "CAC (R$)": ano * 1000 / cont_mes, L("ROI esperado (%)", "Expected ROI (%)"): (ltv_mes(ano) / ano - 1) * 100}).round(0),
                     hide_index=True, width="stretch")
    st.caption(L("Para medir de verdade, faça o mesmo teste por região na alta e na baixa e compare o efeito, como no "
                 "[Multiverso](https://multiverso-geolift.streamlit.app/). O preço da mídia também muda na alta: na Black Friday, o leilão costuma encarecer.",
                 "To really measure it, run the same regional test in high and low season and compare the effect, as in "
                 "[Multiverso](https://multiverso-geolift.streamlit.app/). Media prices also change in high season: on Black Friday, auctions tend to get pricier."))

# ================================================================== COM OU SEM
with aba[4]:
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
with aba[5]:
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
with aba[6]:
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
- **Não mede se o anúncio rende mais na alta.** Na aba “Quando investir”, isso é uma hipótese que você escolhe.
- **Não troca o teste.** Mudança grande pede confirmação: [DaVinci](https://testeabdesenho.streamlit.app/) desenha,
  [Multiverso](https://multiverso-geolift.streamlit.app/) mede por região.

#### De onde vem
Junta dois projetos. O [Prisma](https://prisma-mmm.streamlit.app/) explica o MMM a fundo e o
[Ícaro](https://icarocurvahill.streamlit.app/), as curvas por campanha. Aqui os dois usam **a mesma base**, toda sintética: o gasto das
campanhas soma exatamente o gasto da mídia em cada semana, e as curvas do MMM são as treinadas no Prisma com o Google Meridian.
""", """
#### What Dédalo doesn't do
- **It doesn't separate campaigns through the MMM.** Inside a channel it depends on what the platform shows.
- **It doesn't measure whether ads work better in high season.** In the “When to invest” tab, that's an assumption you choose.
- **It doesn't replace testing.** Big changes need confirmation: [DaVinci](https://testeabdesenho.streamlit.app/) designs the test,
  [Multiverso](https://multiverso-geolift.streamlit.app/) measures it by region.

#### Where it comes from
It brings two projects together. [Prisma](https://prisma-mmm.streamlit.app/?lang=en) explains the MMM in depth and
[Ícaro](https://icarocurvahill.streamlit.app/?lang=en), the per-campaign curves. Here both use **the same dataset**, fully synthetic: campaign
spend adds up exactly to channel spend every week, and the MMM curves are the ones trained in Prisma with Google Meridian.
"""))

# ================================================================== GLOSSÁRIO
# (termo PT, termo EN, o que é PT, o que é EN, exemplo PT, exemplo EN)
GLOSSARIO = [
    ("MMM (Marketing Mix Modeling)", "MMM (Marketing Mix Modeling)",
     "Modelo que olha o histórico da empresa toda e estima quanto cada mídia trouxe de verdade.",
     "A model that looks at the whole company's history and estimates how much each channel really brought.",
     "em semanas parecidas, sem YouTube vieram 5.000 contas; com R$ 20 mil de YouTube, 5.150. O YouTube trouxe umas 150.",
     "in similar weeks, 5,000 accounts came without YouTube and 5,150 with R$ 20K on YouTube. YouTube brought about 150."),
    ("Conta atribuída", "Attributed account", "Conta que a plataforma credita ao anúncio.", "An account the platform credits to the ad.",
     "a pessoa já ia abrir a conta, buscou o nome da empresa e clicou no anúncio. A plataforma conta como dela.",
     "someone was already going to open an account, searched for the company's name and clicked the ad. The platform takes the credit."),
    ("Conta incremental", "Incremental account", "Conta que não existiria sem a mídia.", "An account that wouldn't exist without the media.",
     "vieram 1.000 contas, mas 600 viriam de qualquer jeito. As incrementais são 400.",
     "1,000 accounts came in, but 600 would have come anyway. The incremental ones are 400."),
    ("Régua", "Yardstick", "Contas incrementais ÷ contas atribuídas. Corrige o que a plataforma mostra.",
     "Incremental accounts ÷ attributed accounts. It corrects what the platform shows.",
     "400 ÷ 1.000 = 0,40. De cada 10 contas que a plataforma mostra, 4 são da mídia.",
     "400 ÷ 1,000 = 0.40. Out of every 10 accounts the platform shows, 4 come from the media."),
    ("Curva de Hill", "Hill curve", "Curva que sobe e depois deita: quanto mais verba, menos o próximo real traz.",
     "A curve that rises and then flattens: the more budget, the less the next real brings.",
     "os primeiros R$ 30 mil trazem 500 contas, os R$ 30 mil seguintes trazem 167, os outros 83.",
     "the first R$ 30K bring 500 accounts, the next R$ 30K bring 167, and the next 83."),
    ("Curva em S", "S-shaped curve", "Curva que demora a engrenar: com pouca verba, quase não traz resultado.",
     "A curve that is slow to take off: with little budget, it barely brings results.",
     "com R$ 15 mil vêm 150 contas; com o dobro, 500. É o caso em que juntar a verba em pulsos pode valer.",
     "R$ 15K bring 150 accounts; twice that brings 500. That's when packing the budget into pulses can pay off."),
    ("Saturação", "Saturation", "Quando a curva deitou e mais verba quase não traz resultado.", "When the curve has flattened and more budget barely brings results.",
     "a campanha foi de R$ 90 mil para R$ 120 mil e só vieram 50 contas a mais: R$ 600 cada uma.",
     "the campaign went from R$ 90K to R$ 120K and only 50 more accounts came in: R$ 600 each."),
    ("Adstock", "Adstock", "O efeito do anúncio que fica para as semanas seguintes.", "The ad's effect that carries over into the following weeks.",
     "com 50% de memória, o efeito de um anúncio é 50 nesta semana, 25 na próxima, 12 na outra...",
     "with 50% carryover, an ad's effect is 50 this week, 25 next week, 12 the week after..."),
    ("Pulso", "Pulse", "Alternar períodos com e sem investimento.", "Alternating periods with and without spending.",
     "R$ 60 mil numa semana e nada na outra, em vez de R$ 30 mil nas duas.", "R$ 60K one week and nothing the next, instead of R$ 30K in both."),
    ("Faixa de 90%", "90% range", "Os valores que combinam com os dados. O número do meio é o mais provável, mas não é certeza.",
     "The values that fit the data. The middle number is the most likely one, but it isn't certain.",
     "“de 1.900 a 3.000 contas” quer dizer: prometa 1.900, trabalhe para mais.", "“1,900 to 3,000 accounts” means: promise 1,900, work for more."),
    ("CAC", "CAC", "Verba ÷ contas novas.", "Budget ÷ new accounts.", "R$ 100 mil ÷ 500 contas = R$ 200.", "R$ 100K ÷ 500 accounts = R$ 200."),
    ("LTV", "LTV", "Margem que uma conta deixa enquanto está ativa.", "The margin an account leaves while it's active.",
     "R$ 24 por mês × 50% de margem × 30 meses = R$ 360.", "R$ 24 a month × 50% margin × 30 months = R$ 360."),
    ("LTV:CAC", "LTV:CAC", "Quantas vezes o valor da conta paga o custo dela.", "How many times an account's value covers its cost.",
     "R$ 360 ÷ R$ 200 = 1,8. Abaixo de 1, dá prejuízo.", "R$ 360 ÷ R$ 200 = 1.8. Below 1, it loses money."),
    ("ROI esperado", "Expected ROI", "(LTV − verba) ÷ verba. Quanto sobra para cada real investido.", "(LTV − budget) ÷ budget. What's left for each real invested.",
     "(360 − 200) ÷ 200 = 80%. Cada R$ 1 volta e traz mais R$ 0,80.", "(360 − 200) ÷ 200 = 80%. Each R$ 1 comes back with another R$ 0.80."),
    ("ROAS ponderado (blended)", "Blended ROAS", "Receita total ÷ verba total.", "Total revenue ÷ total budget.",
     "uma campanha de R$ 10 mil com ROAS 5 e uma de R$ 90 mil com ROAS 1 dão 1,4, não a média 3.",
     "a R$ 10K campaign with ROAS 5 and a R$ 90K one with ROAS 1 give 1.4, not the average of 3."),
    ("Volta do próximo R$ 1", "Return on the next R$ 1", "Quanto o próximo real gasto traz de LTV. Abaixo de 1, não se paga.",
     "How much LTV the next real brings. Below 1, it doesn't pay off.",
     "mais R$ 1.000 trazem 3 contas de R$ 330: voltam R$ 990, ou R$ 0,99 por real.", "another R$ 1,000 brings 3 accounts worth R$ 330: R$ 990 back, or R$ 0.99 per real."),
    ("Erro no teste (MAPE)", "Test error (MAPE)", "Quanto a curva erra, em média, em semanas que ela não viu.", "How much the curve misses, on average, on weeks it hasn't seen.",
     "vieram 200 contas e a curva dizia 180: errou 10%.", "200 accounts came in and the curve said 180: it missed by 10%."),
]
with aba[7]:
    for t_pt, t_en, d_pt, d_en, e_pt, e_en in GLOSSARIO:
        st.markdown(md(L(f"**{t_pt}**: {d_pt}  \n🧪 *Exemplo:* {e_pt}", f"**{t_en}**: {d_en}  \n🧪 *Example:* {e_en}")))
st.divider()
st.caption(L("Base sintética. Por Gabriela Gatti Rodrigues.", "Synthetic data. By Gabriela Gatti Rodrigues.")
           + " · [Portfólio](https://gabigattirodrigues.github.io/)")

# ================================================================== SIMULADOR
# fica no fim do arquivo de propósito: se algo falhar aqui, as outras abas já estão na tela
def curva_canal(c):
    """Curva da mídia inteira: a do MMM ou, sem ele, a soma das curvas de Hill das campanhas."""
    if com:
        q = MMM[c]["est"]
        return D.Curva(q.beta * P_COM["ganho"][c], q.gamma, q.alpha)
    xs = np.linspace(teto["canal"][c] * .03, teto["canal"][c], 40)
    return D.ajustar_fronteira(xs, resposta(c, xs))


with aba[3]:
    st.markdown(L("### Monte o seu calendário e veja o que acontece", "### Build your own schedule and see what happens"))
    st.markdown(L("Pulso ou investimento uniforme? Mexa nos controles: a mesma verba é sempre comparada com gastar **igual toda semana**.",
                  "Pulses or even spending? Move the controls: the same budget is always compared with spending **the same every week**."))
    s1, s2 = st.columns(2, gap="large")
    with s1:
        st.markdown(L("**1. O calendário**", "**1. The schedule**"))
        tipo = st.segmented_control(L("Como montar", "How to build it"), ["pulso", "mes"], default="pulso", key="sim_tipo", label_visibility="collapsed",
                                    format_func=lambda k: {"pulso": L("Liga e pausa", "On and off"), "mes": L("Mês a mês", "Month by month")}[k]) or "pulso"
        if tipo == "pulso":
            hz = st.select_slider(L("Período (semanas)", "Period (weeks)"), [13, 26, 52], value=26)
            no_ar = st.slider(L("Semanas seguidas no ar", "Weeks on in a row"), 1, 12, 2)
            pausa = st.slider(L("Semanas de pausa", "Weeks off"), 0, 12, 2)
            resto = st.slider(L("Verba na pausa (% da semana no ar)", "Budget while off (% of an on week)"), 0, 90, 0, 10,
                              help=L("0% = desliga tudo. 30% = baixa, mas não some.", "0% = everything off. 30% = lower, but not gone."))
            pesos_s = D.calendario_pulso(hz, no_ar, pausa, resto)
        else:
            hz = 52
            st.caption(L("100 = mês normal, 200 = o dobro, 0 = parado.", "100 = a normal month, 200 = double, 0 = off."))
            pm = st.data_editor(pd.DataFrame({L("Mês", "Month"): [MESES[i] for i in range(12)], L("Peso", "Weight"): [100, 100, 100, 100, 150, 150, 100, 100, 100, 100, 200, 100]}),
                                hide_index=True, width="stretch", height=458, key=f"sim_mes_{i18n.idioma()}", disabled=[L("Mês", "Month")],
                                column_config={L("Peso", "Weight"): st.column_config.NumberColumn(min_value=0, max_value=500, step=10, required=True)})
            pesos_s = pm.iloc[:, 1].fillna(0).to_numpy(float)[np.minimum(np.arange(52) * 12 // 52, 11)]
            if pesos_s.sum() == 0:
                st.info(L("Todos os meses estão em zero. Voltei para o uniforme.", "Every month is at zero. Back to even spending."))
                pesos_s = np.ones(52)
    with s2:
        st.markdown(L("**2. A verba e as mídias**", "**2. Budget and channels**"))
        st.caption(L("Mídias que entram na conta", "Channels included"))
        cx = st.columns(2)
        quais = [c for i, c in enumerate(CANAIS) if cx[i % 2].checkbox(NOME[c], value=True, key=f"sim_midia_{c}")]
        if not quais:
            st.info(L("Nenhuma mídia marcada: usei todas.", "No channel ticked: using all of them."))
            quais = CANAIS
        pct = st.slider(L("Verba do período (% do ritmo do seu plano)", "Period budget (% of your plan's pace)"), 20, 200, 100, 10)
        st.markdown(L("**3. E se... (mexa para testar hipóteses)**", "**3. What if... (move to test assumptions)**"))
        FORM = {0: L("como no modelo", "as in the model"), 1.5: L("um pouco em S", "slightly S-shaped"), 2.0: "S", 2.5: L("S forte", "strongly S-shaped")}
        alfa = st.select_slider(L("Formato da curva", "Curve shape"), list(FORM), value=0, format_func=lambda v: FORM[v],
                                help=L("S = a mídia precisa de um volume mínimo para engrenar. No ritmo do seu plano, todas as formas trazem o mesmo número de contas.",
                                       "S = the channel needs a minimum volume to take off. At your plan's pace, every shape brings the same number of accounts."))
        muda = st.toggle(L("Escolher a memória do anúncio (adstock)", "Choose the ad's memory (adstock)"), value=not com, key=f"sim_ads_{modo}",
                         help=L("Desligado = usa a de cada mídia, medida pelo MMM.", "Off = uses each channel's own, measured by the MMM.") if com else
                         L("Sem MMM não há medida: experimente.", "Without the MMM there's no measurement: try it out."))
        if muda:
            mem = st.slider(L("Quanto do efeito passa de uma semana para a outra (%)", "How much of the effect carries over each week (%)"), 0, 90, 40 if com else 0, 5) / 100
        dec_s = {c: (mem if muda else decay[c]) for c in quais}
        sens_s = st.select_slider(L("Se a procura sobe 10%, o anúncio rende...", "If demand goes up 10%, the ad earns..."), [0.0, .5, 1.0, 1.5, 2.0], value=0.0, key="sim_sens",
                                  format_func=lambda x: L("igual", "the same") if x == 0 else L(f"{br(x * 10)}% a mais", f"{br(x * 10)}% more"))
        ini = st.selectbox(L("Começa em", "Starts in"), range(12), format_func=lambda i: MESES[i], key="sim_ini") if tipo == "pulso" and sens_s else 0

    ritmo = {c: P["verba"][c] for c in quais}
    total_s = sum(ritmo.values()) * pct / 100 * hz
    partes = {c: ritmo[c] / sum(ritmo.values()) for c in quais}
    cv_s = {c: D.com_formato(curva_canal(c), alfa or None, ritmo[c]) for c in quais}
    sem_idx = np.arange(hz + D.LAG - 1)
    idx_s = 1 + sens_s * (SAZ["mmm" if com else "bruto"].to_numpy()[(ini + (sem_idx * 12 // 52)) % 12] - 1)

    def rodar(pesos):
        g_, n_ = D.simular_semanas(pesos, total_s, partes, cv_s, dec_s, idx_s)
        tot_n = sum(x.sum() for x in n_.values())
        return dict(g=g_, sem=sum(n_.values()), contas=tot_n, valor=sum(n_[c].sum() * LTV[c] for c in quais) / 1000)

    meu, uni = rodar(pesos_s), rodar(np.ones(hz))
    dv = (meu["valor"] / uni["valor"] - 1) * 100
    st.markdown(L("#### O resultado", "#### The result"))
    k = st.columns(4)
    k[0].metric(L("Contas no período", "Accounts in the period"), br(meu["contas"]), f"{br(meu['contas'] - uni['contas'])} {L('vs. uniforme', 'vs. even')}")
    k[1].metric("CAC", reais(total_s * 1000 / meu["contas"]), f"{br((uni['contas'] / meu['contas'] - 1) * 100, 1)}%", delta_color="inverse")
    k[2].metric(L("ROI esperado", "Expected ROI"), f"{br((meu['valor'] / total_s - 1) * 100)}%", f"{br((meu['valor'] - uni['valor']) / total_s * 100, 1)} p.p.")
    k[3].metric(L("LTV do período", "LTV in the period"), brl(meu["valor"]), f"{br(dv, 1)}%")
    if abs(dv) < .5:
        st.info(L("**Empate.** Do jeito que está, tanto faz: escolha o que for mais fácil de operar.", "**It's a tie.** As it stands, either works: pick whichever is easier to run."), icon="🤝")
    elif dv > 0:
        porque = (L("a curva em S premia concentrar: no pulso, a mídia passa do volume mínimo e engrena.", "the S-shaped curve rewards concentration: in a pulse, the channel clears the minimum volume and takes off.") if alfa else
                  L("você pôs mais verba nos meses em que supôs que o anúncio rende mais.", "you put more budget in the months when you assumed ads work better."))
        st.success(L(f"**O seu calendário ganha por {br(dv, 1)}% de LTV.** Aqui, {porque}", f"**Your schedule wins by {br(dv, 1)}% of LTV.** Here, {porque}"), icon="🏆")
    else:
        st.warning(L(f"**O uniforme ganha: o seu calendário perde {br(-dv, 1)}% de LTV.** Nas semanas cheias a verba cai na parte deitada da curva, e nas pausas o efeito acaba. "
                     "Tente pausas mais curtas ou deixar um pouco de verba na pausa.",
                     f"**Even spending wins: your schedule loses {br(-dv, 1)}% of LTV.** In the heavy weeks the budget lands on the flat part of the curve, and during the breaks the "
                     "effect fades. Try shorter breaks or keeping some budget while off."), icon="📉")
    pico_c = max(quais, key=lambda c: meu["g"].max() * partes[c] / float(base[f"gasto_{c}"].max()))
    raz_p = meu["g"].max() * partes[pico_c] / float(base[f"gasto_{pico_c}"].max())
    if raz_p > 1.2:
        st.caption(L(f"⚠️ Nas semanas cheias, {NOME[pico_c]} gasta {br(raz_p, 1)}× o máximo que já gastou. É chute do modelo: trate como direção.",
                     f"⚠️ In the heavy weeks, {NOME[pico_c]} spends {br(raz_p, 1)}× its past maximum. That's a guess by the model: treat it as a direction."))

    eixo_s = np.arange(1, hz + D.LAG)
    zeros = np.zeros(D.LAG - 1)
    f = go.Figure()
    f.add_bar(x=eixo_s, y=np.r_[meu["g"], zeros], name=L("Verba do seu calendário", "Your schedule's budget"), marker_color="#a9c6da",
              hovertemplate=L("Semana %{x}<br>R$ %{y:,.0f} mil", "Week %{x}<br>R$ %{y:,.0f}K") + "<extra></extra>")
    f.add_scatter(x=eixo_s, y=meu["sem"], name=L("Contas: seu calendário", "Accounts: your schedule"), yaxis="y2", line=dict(color=OURO, width=3))
    f.add_scatter(x=eixo_s, y=uni["sem"], name=L("Contas: uniforme", "Accounts: even"), yaxis="y2", line=dict(color=CINZA_ESC, width=2, dash="dash"))
    lay(f, 420, yaxis2=dict(overlaying="y", side="right", rangemode="tozero", showgrid=False, tickmode="auto", title=L("Contas por semana", "Accounts per week"), tickformat=",.0f"))
    f.update_xaxes(title=L("Semana", "Week"), **{**EIXO, "showgrid": False})
    f.update_layout(yaxis=dict(title=L("R$ mil por semana", "R$ K per week"), rangemode="tozero", tickformat=",.0f", **{k_: v_ for k_, v_ in EIXO.items() if k_ != "zeroline"}))
    st.plotly_chart(f, width="stretch")
    st.caption(L("Repare que a linha dourada não cai a zero na hora em que a verba para: é o adstock. As últimas semanas mostram o efeito que sobra depois do fim.",
                 "Notice the gold line doesn't drop to zero the moment the budget stops: that's adstock. The last weeks show the effect left after the end."))

    # ---- a sugestão: cenário geral e campanha a campanha
    def nome_regra(r):
        a, p, resto_, k_ = r
        if p == 0:
            t = L("Uniforme, sem pausa", "Even, no breaks") if k_ == 0 else L("Sem pausa, com mais verba na alta", "No breaks, more budget in high season")
        else:
            t = L(f"{a} sem. no ar, {p} de pausa", f"{a} wk on, {p} off") + (L(f" (pausa com {resto_}%)", f" ({resto_}% while off)") if resto_ else "")
            t += L(", com mais verba na alta", ", more budget in high season") if k_ else ""
        return t

    fator = pct / 100
    max_c = {c: float(base[f"gasto_{c}"].max()) for c in quais}
    geral = D.sugerir_calendario(cv_s, {c: ritmo[c] * fator for c in quais}, dec_s, LTV, max_c, hz, idx_s)
    sug = rodar(geral["pesos"])
    g_uni, g_meu = (sug["valor"] / uni["valor"] - 1) * 100, (sug["valor"] / meu["valor"] - 1) * 100
    st.markdown(L("### 💡 O que o Dédalo sugere", "### 💡 What Dédalo suggests"))
    st.markdown(L(f"Ele testou {geral['testados']} calendários com a sua verba e as hipóteses acima, e ficou com o de maior LTV. Se o ganho sobre o uniforme "
                  "for menor que 1%, ele fica com o uniforme, que é mais simples.",
                  f"It tested {geral['testados']} schedules with your budget and the assumptions above, and kept the one with the highest LTV. If the gain over even "
                  "spending is under 1%, it stays with even, which is simpler."))
    st.markdown(L("#### Cenário geral: todas as mídias juntas", "#### Overall: all channels together"))
    if geral["regra"][1] == 0 and geral["regra"][3] == 0:
        motivo = L("Com esta verba, as mídias já passaram do ponto em que concentrar ajuda: gastar o dobro numa semana não traz o dobro de contas.",
                   "At this budget, the channels are already past the point where concentrating helps: doubling a week's spend doesn't double the accounts.")
        if sens_s:
            motivo += L(" Seguir a procura do ano também ajuda, mas menos de 1%.", " Following the year's demand also helps, but by less than 1%.")
    elif geral["regra"][1] == 0:
        motivo = L("Você supôs que o anúncio rende mais quando a procura sobe, então vale guardar verba para esses meses, sem sair do ar no resto.",
                   "You assumed ads work better when demand goes up, so it pays to save budget for those months, without going dark the rest of the time.")
    else:
        motivo = L("A verba espalhada por todas as semanas fica fraca demais para a mídia engrenar. Junta em menos semanas, ela passa do volume mínimo.",
                   "Spread across every week, the budget is too thin for the channels to take off. Packed into fewer weeks, it clears the minimum volume.")
    st.success(md(f"**{nome_regra(geral['regra'])}.** {motivo}"), icon="💡")
    k = st.columns(4)
    k[0].metric(L("Semana mais cheia", "Heaviest week"), brl(sug["g"].max()), delta=None)
    k[1].metric(L("Contas com a sugestão", "Accounts with the suggestion"), br(sug["contas"]), f"{br(sug['contas'] - meu['contas'])} {L('vs. o seu', 'vs. yours')}")
    k[2].metric(L("CAC com a sugestão", "CAC with the suggestion"), reais(total_s * 1000 / sug["contas"]), f"{br((meu['contas'] / sug['contas'] - 1) * 100, 1)}%", delta_color="inverse")
    k[3].metric(L("LTV com a sugestão", "LTV with the suggestion"), brl(sug["valor"]), f"{br(g_meu, 1)}% {L('vs. o seu', 'vs. yours')}")

    st.markdown(L("#### Campanha a campanha", "#### Campaign by campaign"))
    st.markdown(L("A mesma conta, uma campanha por vez, com a verba que o plano deu a ela. A última coluna ajuda quando **alguma coisa precisa parar**: "
                  "pause primeiro as que perdem menos.",
                  "The same calculation, one campaign at a time, with the budget the plan gave it. The last column helps when **something has to stop**: "
                  "pause the ones that lose the least first."))
    linhas_k, sug_k = [], {}
    dois = D.calendario_pulso(hz, 2, 2, 0)
    for c in quais:
        for q in CAMPS[c]:
            x0 = P["campanhas"][q]
            if x0 * fator < .05:
                continue
            esc = CONTAS_K[q] / max(ATR_K[q], 1e-9)
            cv_q = D.com_formato(D.Curva(HILL[q].beta * esc, HILL[q].gamma, HILL[q].alpha), alfa or None, x0)
            r_q = D.sugerir_calendario({q: cv_q}, {q: x0 * fator}, {q: dec_s[c]}, {q: LTV[c]}, {q: teto[q]}, hz, idx_s)
            conta = lambda w: float(D.simular_semanas(w, x0 * fator * hz, {q: 1.0}, {q: cv_q}, {q: dec_s[c]}, idx_s)[1][q].sum())
            n_uni = conta(np.ones(hz))
            sug_k[q] = dict(r_q, verba=x0 * fator, uni=n_uni, ltv=LTV[c])
            linhas_k.append({L("Campanha", "Campaign"): camp(q), L("Sugestão", "Suggestion"): nome_regra(r_q["regra"]),
                             L("Semana no ar (R$ mil)", "On week (R$ K)"): r_q["pesos"].max() * x0 * fator,
                             L("Contas", "Accounts"): r_q["contas"], "CAC (R$)": x0 * fator * hz * 1000 / max(r_q["contas"], 1e-9),
                             L("Ganho vs. uniforme (%)", "Gain vs. even (%)"): r_q["ganho"],
                             L("Se pausar 2 sim, 2 não (%)", "If paused 2 on, 2 off (%)"): (conta(dois) / n_uni - 1) * 100})
    tb = pd.DataFrame(linhas_k)
    n1, n2, col_g, col_p = tb.columns[3], "CAC (R$)", tb.columns[5], tb.columns[6]
    tb = tb.sort_values([col_g, col_p], ascending=False)
    em_pulso = [camp(q) for q, v in sug_k.items() if v["regra"][1] > 0]
    if len(em_pulso) == len(sug_k):
        st.info(L("**Todas as campanhas rendem mais em pulso neste cenário.** A verba por semana ficou fraca para todas.",
                  "**Every campaign earns more in pulses in this scenario.** The weekly budget got too thin for all of them."), icon="⚡")
    elif em_pulso:
        st.info(L(f"**Melhor em pulso ({len(em_pulso)} de {len(sug_k)}):** {', '.join(em_pulso)}. Com esta verba, vale concentrar. As outras ficam sem pausa.",
                  f"**Better in pulses ({len(em_pulso)} of {len(sug_k)}):** {', '.join(em_pulso)}. At this budget, concentrating pays off. The others run without breaks."), icon="⚡")
    else:
        st.info(L("**Nenhuma campanha pede pausa com esta verba.** Baixe a verba do período ou deixe a curva mais em S para ver quais mudam primeiro.",
                  "**No campaign calls for breaks at this budget.** Lower the period budget or make the curve more S-shaped to see which ones change first."), icon="✅")
    st.dataframe(tb, hide_index=True, width="stretch", column_config={
        tb.columns[2]: st.column_config.NumberColumn(format="%.1f"), n1: st.column_config.NumberColumn(format="%.0f"),
        n2: st.column_config.NumberColumn(format="%.0f"), col_g: st.column_config.NumberColumn(format="%+.1f"), col_p: st.column_config.NumberColumn(format="%+.1f")})
    if alfa:
        st.caption(L("⚠️ Você está testando uma curva em S, que não é a que os dados mostram. Ganhos muito grandes aqui vêm dessa hipótese.",
                     "⚠️ You're testing an S-shaped curve, which isn't the one the data shows. Very large gains here come from that assumption."))
    ver = st.selectbox(L("Ver uma campanha de perto", "Take a closer look at one campaign"), list(sug_k), format_func=camp, key="sim_ver")
    v_ = sug_k[ver]
    f = go.Figure(go.Bar(x=np.arange(1, hz + 1), y=v_["pesos"] * v_["verba"], marker_color=OURO, name=L("Sugestão", "Suggestion"),
                         hovertemplate=L("Semana %{x}<br>R$ %{y:,.1f} mil", "Week %{x}<br>R$ %{y:,.1f}K") + "<extra></extra>"))
    f.add_scatter(x=np.arange(1, hz + 1), y=np.full(hz, v_["verba"]), name=L("Uniforme", "Even"), line=dict(color=CINZA_ESC, width=2, dash="dash"), hoverinfo="skip")
    lay(f, 280)
    f.update_xaxes(title=L("Semana", "Week"), **{**EIXO, "showgrid": False})
    f.update_yaxes(title=L("R$ mil por semana", "R$ K per week"), rangemode="tozero", **EIXO)
    st.plotly_chart(f, width="stretch")
    st.caption(L("Uma campanha pode pedir pulso mesmo quando o geral pede uniforme: cada uma tem a sua curva e a sua verba. A memória (adstock) é a da mídia, porque o MMM não "
                 "separa campanhas. Calendário que passaria de 1,2× o maior gasto já visto fica fora da disputa.",
                 "A campaign may call for pulses even when the overall answer is even: each has its own curve and budget. Memory (adstock) is the channel's, because the MMM doesn't "
                 "separate campaigns. Schedules that would go over 1.2× the highest spend ever seen are left out."))

    st.markdown(L("#### Seu calendário contra os clássicos", "#### Your schedule against the classics"))
    st.markdown(L("Com as mesmas hipóteses que você escolheu acima.", "Under the same assumptions you chose above."))
    rivais = {L("⭐ O seu", "⭐ Yours"): meu, L("💡 Sugestão", "💡 Suggestion"): sug, L("Uniforme", "Even"): uni, L("1 semana sim, 1 não", "1 week on, 1 off"): rodar(D.calendario_pulso(hz, 1, 1, 0)),
              L("2 semanas sim, 2 não", "2 weeks on, 2 off"): rodar(D.calendario_pulso(hz, 2, 2, 0)), L("1 mês sim, 1 não", "1 month on, 1 off"): rodar(D.calendario_pulso(hz, 4, 4, 0)),
              L("Metade do período", "Half the period"): rodar(np.arange(hz) < hz / 2), L("Alta e baixa (pausa com 50%)", "High and low (50% while off)"): rodar(D.calendario_pulso(hz, 2, 2, 50))}
    rk = sorted(rivais.items(), key=lambda kv: kv[1]["valor"])
    f = go.Figure(go.Bar(y=[a for a, _ in rk], x=[b["valor"] / uni["valor"] * 100 for _, b in rk], orientation="h",
                         marker_color=[OURO if b is meu else VERDE if b is sug else CINZA_ESC if b is uni else AZUL for _, b in rk], text=[br(b["valor"] / uni["valor"] * 100, 1) for _, b in rk], textposition="outside"))
    lay(f, 360, showlegend=False)
    f.update_xaxes(title=L("LTV (uniforme = 100)", "LTV (even = 100)"), range=[0, max(b["valor"] for _, b in rk) / uni["valor"] * 115], **EIXO)
    st.plotly_chart(f, width="stretch")
    with st.expander(L("Três experimentos para tentar", "Three experiments to try"), expanded=True):
        st.markdown(L("""
1. **Tamanho da pausa.** Deixe 1 semana no ar e vá de 1 para 4 semanas de pausa. Veja a perda crescer.
2. **Memória.** Ligue “Escolher a memória do anúncio” e suba para 80%. O pulso perde bem menos: a pausa quase não se sente.
3. **Curva em S.** Mude o formato para S forte e baixe a verba para 30%. O pulso pode virar o jogo, porque a verba fraca o ano todo nunca engrena.
""", """
1. **Length of the break.** Keep 1 week on and go from 1 to 4 weeks off. Watch the loss grow.
2. **Memory.** Turn on “Choose the ad's memory” and raise it to 80%. Pulses lose far less: the break is barely felt.
3. **S-shaped curve.** Switch to strongly S-shaped and lower the budget to 30%. Pulses can turn the tables, because a thin budget all year never takes off.
"""))
