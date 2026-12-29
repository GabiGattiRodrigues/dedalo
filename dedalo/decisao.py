"""O caminho da verba: o MMM divide entre canais, as curvas de Hill dividem dentro do canal.

Gasto sempre em R$ mil por semana. Contas = incrementais (o que a mídia trouxe de verdade, segundo o MMM).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from dedalo import modelo as M

MESES_ROAS = 12
# receita por conta por mês (R$), margem (%), meses ativa. Valores inventados, editáveis na tela.
PREMISSAS = {
    "google_search": (24.0, 50.0, 30), "meta": (22.0, 50.0, 28), "tiktok": (17.0, 50.0, 26),
    "youtube": (22.0, 50.0, 30), "afiliados": (17.0, 50.0, 24), "display_programatico": (20.0, 50.0, 26),
}


@dataclass
class Curva:
    beta: float
    gamma: float
    alpha: float

    def prever(self, x):
        return M.hill(x, self.beta, self.gamma, self.alpha)

    def marginal(self, x):
        return M.hill_derivada(x, self.beta, self.gamma, self.alpha)


def curvas_mmm(tab: pd.DataFrame, semanas: int) -> dict[str, dict[str, Curva]]:
    """Passa os pontos exportados pelo Meridian (total do período) para uma curva semanal por canal.

    est = estimativa, lo/hi = intervalo de 90%, verdade = efeito real da simulação.
    """
    saida = {}
    for canal, d in tab.groupby("canal", sort=False):
        d = d[d.gasto_mil > 0]
        x = d.gasto_mil.to_numpy() / semanas
        saida[canal] = {}
        for col in ("est", "lo", "hi", "verdade"):
            y = d[col].to_numpy() / semanas
            p, _ = curve_fit(M.hill, x, y, p0=[y.max() * 1.5, np.median(x), 1.0], sigma=np.maximum(y, 1),
                             bounds=([y.max() * .5, x.min() * .1, .3], [y.max() * 20, x.max() * 30, 3]), maxfev=20000)
            saida[canal][col] = Curva(*map(float, p))
    return saida


def valor_por_conta(receita_mes, margem_pct, meses):
    margem = receita_mes * margem_pct / 100
    return dict(ltv=margem * meses, receita_12m=receita_mes * min(MESES_ROAS, meses), margem_mes=margem)


def planejar(orc, canais, mmm, camps, hill_c, hoje, piso, teto, ltv):
    """Divide `orc` (R$ mil/semana) em dois passos.

    1. Entre canais: maximiza LTV pelas curvas do MMM.
    2. Dentro do canal: maximiza contas pelas curvas de campanha.
    O ganho do passo 2 (mistura nova ÷ mistura de hoje) multiplica o que o MMM prevê para o canal,
    porque o MMM foi treinado com a mistura que existia.
    """
    piso_c = np.array([sum(piso[k] for k in camps[c]) for c in canais])
    teto_c = np.array([teto["canal"][c] for c in canais])
    verba = M.alocar_verba([mmm[c]["est"] for c in canais], orc, teto_c, piso_c, pesos=np.array([ltv[c] for c in canais]))
    gasto_k, ganho = {}, {}
    for c, b in zip(canais, verba):
        ks = camps[c]
        x = M.alocar_verba([hill_c[k] for k in ks], b, np.array([teto[k] for k in ks]), np.array([piso[k] for k in ks]))
        h = np.array([hoje[k] for k in ks])
        prop = h * b / h.sum()
        soma = lambda v: sum(float(hill_c[k].prever(g)) for k, g in zip(ks, v))
        ganho[c] = max(soma(x) / max(soma(prop), 1e-9), 1.0) if b > 0 else 1.0
        gasto_k.update(dict(zip(ks, x)))
    verba = dict(zip(canais, verba))
    contas = {c: float(mmm[c]["est"].prever(verba[c])) * ganho[c] for c in canais}
    return dict(verba=verba, campanhas=gasto_k, ganho=ganho, contas=contas)


def resumo(gasto, contas, val):
    """Métricas do conjunto; gasto e contas por canal."""
    g = sum(gasto.values()) * 1000
    n = sum(contas.values())
    s = lambda k: sum(contas[c] * val[c][k] for c in contas)
    return dict(contas=n, cac=g / n, roas=s("receita_12m") / g, ltv_cac=s("ltv") / g, payback=g / s("margem_mes"),
                sobra_mil=(s("ltv") - g) / 1000, valor=s("ltv"))


def planejar_sem_mmm(orc, canais, camps, hill_c, piso, teto, ltv):
    """Para quem não tem MMM: uma divisão só, entre todas as campanhas, acreditando nas contas da plataforma."""
    ks = [k for c in canais for k in camps[c]]
    pesos = np.array([ltv[c] for c in canais for _ in camps[c]])
    x = M.alocar_verba([hill_c[k] for k in ks], orc, np.array([teto[k] for k in ks]), np.array([piso[k] for k in ks]),
                       pesos=pesos)
    gasto = dict(zip(ks, x))
    return dict(campanhas=gasto, verba={c: sum(gasto[k] for k in camps[c]) for c in canais},
                contas={c: sum(float(hill_c[k].prever(gasto[k])) for k in camps[c]) for c in canais})
