from dash import Dash
from dash import html
from dash import dcc

import plotly.graph_objs as go

app = Dash(__name__)

# ============================
# DADOS MOCK
# ============================

capital = 10520

lucro_dia = 520

winrate = 61.8

score = 85

# ============================
# GRÁFICO
# ============================

grafico = go.Figure()

grafico.add_scatter(

    y=[10000, 10100, 10250, 10180, 10520],

    mode='lines'

)

# ============================
# LAYOUT
# ============================

app.layout = html.Div([

    html.H1("TRADER IA INSTITUCIONAL"),

    html.Div([

        html.H3(f"Capital: R$ {capital}"),

        html.H3(f"Lucro do Dia: R$ {lucro_dia}"),

        html.H3(f"WinRate: {winrate}%"),

        html.H3(f"Score Atual: {score}")

    ]),

    dcc.Graph(
        figure=grafico
    )

])

# ============================
# RUN
# ============================

if __name__ == '__main__':

    app.run(debug=True)