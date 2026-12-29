# Dédalo: quanto investir em cada mídia, do canal até a campanha

A área tem uma verba para o mês. O **MMM** decide quanto vai para cada mídia e as **curvas de Hill** decidem quanto vai para
cada campanha. Para quem ainda não tem MMM, há o modo **só curva de Hill**.

📓 **Código explicado passo a passo:** [abrir no Colab](https://colab.research.google.com/github/GabiGattiRodrigues/dedalo/blob/main/dedalo.ipynb) (com de-para em SQL).

🌐 Português e inglês: botão no topo (ou `?lang=en` na URL).

## O que tem
- **O plano do mês:** verba por mídia e por campanha, CAC, LTV, ROI esperado, ROAS ponderado, tempo para se pagar, verba necessária para uma
  meta e até onde o próximo real ainda se paga.
- **Como a verba é decidida:** passo a passo com os números da tela, no modo com MMM e no modo só curva de Hill.
- **Quando investir:** adstock de cada mídia, pulsos × investimento uniforme e em que época do ano intensificar.
- **Simulador:** monte o seu calendário (pulso, pausa, mês a mês), mude adstock, formato da curva e sazonalidade e compare com o uniforme. No fim, ele **sugere o melhor calendário** para o cenário geral e para cada campanha, e mostra quais perdem menos se algo precisar parar.
- **Com ou sem MMM:** as duas decisões lado a lado e qual acerta mais na base simulada.
- **Dá para confiar?** Faixa de erro do MMM por mídia e os limites do método.

## Como funciona
1. O MMM estima quantas contas cada mídia trouxe de verdade (incrementais). As curvas vêm do
   [Prisma](https://prisma-mmm.streamlit.app/), treinadas com o Google Meridian e calibradas com experimento.
2. A verba é dividida entre as mídias para trazer o máximo de LTV.
3. Dentro de cada mídia, curvas de Hill por campanha (o método do [Ícaro](https://icarocurvahill.streamlit.app/)) fazem a divisão.

## Conversa com a Abigail
A [Abigail](https://dashboardinteligente.streamlit.app/?agente=marketing), agente de Marketing e CRM do Dashboard Inteligente, explica o que
aconteceu com as campanhas; o Dédalo decide para onde vai a verba.

## Base
Toda sintética. É a base do Prisma, com cada mídia aberta em campanhas: o gasto das campanhas soma exatamente o da mídia em cada
semana. LTV, margem e tempo de vida são valores inventados e editáveis na tela.

## Imagem da capa
Retirada de [blog.voeventonorte.com.br](https://blog.voeventonorte.com.br/mitogrego_dedalo_icaro/), que não informa o autor da pintura.

## Rodar
`pip install -r requirements.txt` e `streamlit run app.py`. Para refazer a base: `python dados/gerar_campanhas.py`.

## English
**Dédalo: how much to invest in each channel, down to the campaign.** An MMM (Google Meridian, trained in Prisma) splits the monthly
budget across channels, and per-campaign Hill curves split it inside each one. There's also a Hill-only mode for companies without an
MMM. Fully synthetic data.

Gabriela Gatti Rodrigues · [Portfólio](https://gabigattirodrigues.github.io/) · [LinkedIn](https://linkedin.com/in/gabriela-gatti-rodrigues)
