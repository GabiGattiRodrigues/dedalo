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


# ------------------------------------------------------------------ quando investir
LAG = 8      # semanas de memória do anúncio, igual ao Meridian do Prisma


def pesos_adstock(decay):
    """Quanto do efeito de R$ 1 acontece em cada semana (soma 1)."""
    w = decay ** np.arange(LAG)
    return w / w.sum()


# calendário de 52 semanas: em quais delas há investimento
CALENDARIOS = {
    "uniforme": np.ones(52), "pulso": np.arange(52) % 2 == 0, "meses_alternados": np.arange(52) % 8 < 4,
    "trimestre": np.arange(52) % 13 < 4, "semestre": np.arange(52) < 26, "um_mes": np.arange(52) < 4,
}


def simular_calendario(liga, verba, resposta, decay):
    """Contas do ano por canal gastando a mesma verba (média semanal `verba`) só nas semanas ligadas."""
    liga = np.asarray(liga, float)
    forma = liga / liga.sum() * len(liga)
    return {c: float(np.sum(resposta(c, np.convolve(forma * verba[c], pesos_adstock(decay[c]))))) for c in verba}


def dividir_ano(verba_ano, valor_semana, indice, sensib, piso, teto, passos=600):
    """Reparte a verba do ano em 12 meses. `sensib` = quanto o retorno do anúncio acompanha a procura (0 a 1)."""
    mult = 1 + sensib * (np.asarray(indice) - 1)
    sem = 52 / 12
    b = np.full(12, piso, float)
    passo = (verba_ano / sem - b.sum()) / passos
    for _ in range(passos):
        ganho = np.where(b + passo <= teto + 1e-9, mult * (valor_semana(b + passo) - valor_semana(b)), -np.inf)
        if not np.isfinite(ganho).any():
            break
        b[int(np.argmax(ganho))] += passo
    return b * sem, mult


def ajustar_fronteira(gasto, resultado):
    """Curva suave (Hill) em cima dos pontos de verba × resultado."""
    x, y = np.asarray(gasto, float), np.asarray(resultado, float)
    p, _ = curve_fit(M.hill, x, y, p0=[y.max() * 1.5, np.median(x), 1.0], bounds=([y.max() * .8, x.min() * .1, .3], [y.max() * 20, x.max() * 30, 3]), maxfev=20000)
    return Curva(*map(float, p))


# ------------------------------------------------------------------ simulador de calendário
def com_formato(curva, alfa, x0):
    """Mesma curva com outro formato (alfa > 1 = S), passando pelo mesmo ponto no gasto x0.

    Assim a comparação é justa: no ritmo normal as duas trazem o mesmo número de contas.
    """
    if alfa is None or x0 <= 0:
        return curva
    beta = float(curva.prever(x0)) * (x0**alfa + curva.gamma**alfa) / x0**alfa
    return Curva(beta, curva.gamma, alfa)


def calendario_pulso(semanas, no_ar, pausa, resto_pct):
    """Peso de cada semana: 1 no ar, resto_pct% na pausa."""
    ciclo = no_ar + pausa
    return np.where(np.arange(semanas) % ciclo < no_ar, 1.0, resto_pct / 100)


def simular_semanas(pesos, verba_total, partes, curvas, decay, indice=None):
    """Gasto e contas por canal em cada semana. `partes` = fatia da verba de cada canal (soma 1).

    As contas vão até LAG − 1 semanas depois do fim, que é quando o efeito do último gasto acaba.
    """
    pesos = np.asarray(pesos, float)
    gasto = verba_total * pesos / pesos.sum()
    mult = np.ones(len(pesos) + LAG - 1) if indice is None else np.asarray(indice)
    contas = {c: curvas[c].prever(np.convolve(gasto * partes[c], pesos_adstock(decay[c]))) * mult for c in partes}
    return gasto, contas


# ------------------------------------------------------------------ sugestão de calendário
FOLGA = 1.2      # numa semana cheia, até 20% acima do máximo que já foi gasto
GANHO_MIN = 1.0  # abaixo de 1% de ganho, fica o uniforme: é mais simples de operar


def candidatos(semanas, indice):
    """Calendários testados: liga e pausa, com ou sem verba na pausa, e (se houver) seguindo a procura do ano."""
    pulsos = [(1, 0, 0)] + [(a, p, r) for a in (1, 2, 3, 4, 6, 8) for p in (1, 2, 3, 4, 6, 8) for r in (0, 30, 50)
                            if a + p <= semanas / 2]
    ondas = (0, 1, 2, 3, 5, 8) if np.ptp(indice) > 1e-9 else (0,)
    regras = [(a, p, r, k) for k in ondas for a, p, r in pulsos]
    onda = np.asarray(indice, float)[:semanas]
    pesos = np.array([calendario_pulso(semanas, a, p, r) * onda**k for a, p, r, k in regras])
    return regras, pesos / pesos.mean(axis=1, keepdims=True)


def sugerir_calendario(curvas, verba, decay, valor, teto, semanas, indice):
    """Testa todos os candidatos e devolve o melhor. Dicionários por mídia (ou uma campanha só).

    `verba` = média semanal; `teto` = maior gasto semanal já visto. Calendário que passa muito do teto sai da
    disputa, porque ali a curva é chute.
    """
    regras, pesos = candidatos(semanas, indice)
    contas = {}
    pode = np.ones(len(regras), bool)
    for c in verba:
        w = pesos_adstock(decay[c])
        efeito = np.zeros((len(regras), semanas + LAG - 1))
        for i, wi in enumerate(w):
            efeito[:, i:i + semanas] += wi * pesos * verba[c]
        contas[c] = (curvas[c].prever(efeito) * indice).sum(axis=1)
        pode &= pesos.max(axis=1) * verba[c] <= max(FOLGA * teto[c], verba[c] * 1.0001)
    pode[0] = True
    total = sum(contas[c] * valor[c] for c in verba)
    melhor = int(np.argmax(np.where(pode, total, -np.inf)))
    if (total[melhor] / total[0] - 1) * 100 < GANHO_MIN:
        melhor = 0
    return dict(regra=regras[melhor], pesos=pesos[melhor], ganho=(total[melhor] / total[0] - 1) * 100,
                contas=float(sum(contas[c][melhor] for c in verba)), valor=float(total[melhor]), testados=int(pode.sum()))
