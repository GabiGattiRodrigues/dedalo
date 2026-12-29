"""Abre cada canal da base do Prisma em campanhas.

O gasto das campanhas soma exatamente o gasto do canal em toda semana, então o MMM
treinado no Prisma continua valendo aqui. As contas atribuídas imitam o que a
plataforma mostra: canais de fundo de funil recebem crédito demais (gente que abriria
a conta de qualquer jeito) e canais de alcance recebem crédito de menos.
"""
from pathlib import Path

import numpy as np
import pandas as pd

PASTA = Path(__file__).parent
SEED = 7
# canal: (quanto a plataforma credita ÷ efeito verdadeiro, {campanha: (fatia do gasto, eficiência, saturação, formato)})
# saturação = gasto de meia-carga ÷ gasto médio da campanha; menor = satura antes
CANAIS = {
    "google_search": (1.90, {"Marca": (.30, 1.5, .5, .9), "Genérica": (.50, 1.0, 1.4, 1.0), "Concorrente": (.20, .6, 1.0, 1.1)}),
    "meta": (1.25, {"Feed": (.50, 1.0, .7, .9), "Reels": (.30, 1.25, 1.6, 1.1), "Stories": (.20, .7, .9, 1.0)}),
    "tiktok": (.80, {"Spark Ads": (.55, 1.2, 1.5, 1.2), "In-Feed": (.45, .8, .8, 1.1)}),
    "youtube": (.45, {"In-Stream": (.65, .9, 1.0, 1.2), "Shorts": (.35, 1.2, 1.5, 1.0)}),
    "afiliados": (1.70, {"Cupons": (.60, 1.2, .6, .9), "Conteúdo": (.40, .8, 1.5, 1.1)}),
    "display_programatico": (1.50, {"Prospecção": (.60, .7, 1.2, 1.1), "Remarketing": (.40, 1.5, .5, .9)}),
}


def hill(x, b, g, a):
    return b * x**a / (x**a + g**a)


def gerar():
    rng = np.random.default_rng(SEED)
    base = pd.read_csv(PASTA / "mmm_base.csv")
    curvas = pd.read_csv(PASTA / "mmm_curvas.csv")
    n, partes = len(base), []
    for canal, (credito, camps) in CANAIS.items():
        total = base[f"gasto_{canal}"].to_numpy()
        # fatias andam devagar de semana a semana e sempre somam 1
        logs = []
        for fatia, *_ in camps.values():
            z = np.zeros(n)
            for t in range(1, n):
                z[t] = .9 * z[t - 1] + rng.normal(0, .16)
            logs.append(np.log(fatia) + z)
        w = np.exp(logs)
        w = w / w.sum(axis=0)
        gastos = np.round(w * total, 2)
        gastos[-1] = np.round(total - gastos[:-1].sum(axis=0), 2)
        brutas = []
        for g, (_, efic, sat, forma) in zip(gastos, camps.values()):
            brutas.append(hill(g, efic * g.mean(), sat * g.mean(), forma))
        # escala: a soma atribuída = crédito da plataforma × efeito verdadeiro do canal
        verdade = curvas[(curvas.canal == canal) & (curvas.multiplicador == 1)].verdade.iloc[0]
        escala = credito * verdade / np.sum(brutas)
        for nome, g, b in zip(camps, gastos, brutas):
            contas = np.round(b * escala * rng.lognormal(0, .08, n)).astype(int)
            partes.append(pd.DataFrame({"semana": base.semana, "canal": canal, "campanha": f"{canal}|{nome}",
                                        "gasto_mil": g, "contas_abertas": contas}))
    df = pd.concat(partes, ignore_index=True)
    soma = df.groupby(["semana", "canal"]).gasto_mil.sum().unstack()
    for canal in CANAIS:
        assert np.allclose(soma[canal].to_numpy(), base[f"gasto_{canal}"], atol=.001), canal
    assert (df.gasto_mil >= 0).all()
    assert (df.groupby("semana").contas_abertas.sum().to_numpy() < base.novas_contas).all()
    return df


if __name__ == "__main__":
    df = gerar()
    df.to_csv(PASTA / "campanhas.csv", index=False)
    print(df.groupby("campanha")[["gasto_mil", "contas_abertas"]].mean().round(1))
