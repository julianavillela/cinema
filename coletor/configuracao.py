"""
Configurações do coletor de vendas de sessões de cinema.

Todos os parâmetros que podem precisar de ajuste ficam neste arquivo.
"""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

# --------------------------------------------------------------------------
# Cinema acompanhado
# --------------------------------------------------------------------------

# Identificador do cinema na URL do site: https://www.ingresso.com/cinema/<CHAVE_CINEMA>
CHAVE_CINEMA = os.environ.get("CHAVE_CINEMA", "uci-new-york-city-center")

FUSO_RIO = ZoneInfo("America/Sao_Paulo")  # Rio de Janeiro usa o mesmo fuso de São Paulo.

# --------------------------------------------------------------------------
# Pastas
# --------------------------------------------------------------------------

PASTA_RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = Path(os.environ.get("PASTA_DADOS", PASTA_RAIZ / "dados"))
PASTA_CADASTROS = PASTA_DADOS / "cadastros"   # cinemas, salas, assentos e sessões (estado atual)
PASTA_EVENTOS = PASTA_DADOS / "eventos"       # leituras, mudanças, compras, trailers e log (um arquivo por dia)
PASTA_ESTADO = PASTA_DADOS / "estado"         # memória do coletor entre uma execução e outra
PASTA_RESUMOS = PASTA_DADOS / "resumos"       # resumo diário de cobertura da coleta

# --------------------------------------------------------------------------
# Acesso ao site
# --------------------------------------------------------------------------

URL_CINEMA = "https://api-content.ingresso.com/v0/theaters/url-key/{chave}/partnership/home"
URL_PROGRAMACAO = (
    "https://api-content.ingresso.com/v0/sessions/city/{id_cidade}/theater/{id_cinema}"
    "/partnership/home/groupBy/sessionType"
)
URL_FILME = "https://api-content.ingresso.com/v0/events/url-key/{chave_filme}/partnership/home"
URL_ASSENTOS = "https://api.ingresso.com/v1/sessions/{id_sessao}/sections/{id_setor}/seats"
URL_YOUTUBE = "https://www.googleapis.com/youtube/v3/videos"

# Clima por hora na localização do cinema (Open-Meteo: gratuito e sem chave).
URL_CLIMA = "https://api.open-meteo.com/v1/forecast"
VARIAVEIS_CLIMA = "temperature_2m,apparent_temperature,precipitation,relative_humidity_2m"

CABECALHOS = {
    "User-Agent": "coletor-tcc-ocupacao/0.2 (pesquisa academica; baixa frequencia)",
    "Accept": "application/json",
    "Accept-Language": "pt-BR",
}

# Intervalo mínimo entre duas requisições ao site, para não sobrecarregá-lo.
INTERVALO_MINIMO_SEGUNDOS = 3

# Chave da API do YouTube. Sem ela, a coleta de visualizações de trailers é ignorada.
CHAVE_YOUTUBE = os.environ.get("YOUTUBE_API_KEY", "")

# --------------------------------------------------------------------------
# Frequência das tarefas
# --------------------------------------------------------------------------

HORAS_ENTRE_PROGRAMACOES = 6      # atualização da programação (descobre sessões novas e canceladas)
HORAS_ENTRE_DETALHES_FILMES = 24  # data de estreia, país, cinemas exibindo etc.

# --------------------------------------------------------------------------
# Agenda de leituras do mapa de assentos
# --------------------------------------------------------------------------
# Cada faixa diz: entre "de" e "ate" minutos antes do início, ler a cada "passo" minutos.

MINUTOS_POR_DIA = 24 * 60

FAIXAS_DA_AGENDA = [
    {"de": 30 * MINUTOS_POR_DIA, "ate": 7 * MINUTOS_POR_DIA, "passo": MINUTOS_POR_DIA},  # pré-venda: 1 vez por dia
    {"de": 7 * MINUTOS_POR_DIA, "ate": 48 * 60, "passo": 6 * 60},                         # 7 dias a 48h: a cada 6h
    {"de": 48 * 60, "ate": 24 * 60, "passo": 3 * 60},                                     # 48h a 24h: a cada 3h
    {"de": 24 * 60, "ate": 6 * 60, "passo": 60},                                          # 24h a 6h: a cada 1h
    {"de": 6 * 60, "ate": 2 * 60, "passo": 30},                                           # 6h a 2h: a cada 30 min
    {"de": 2 * 60, "ate": 30, "passo": 15},                                               # 2h a 30 min: a cada 15 min
    {"de": 30, "ate": 0, "passo": 5},                                                     # últimos 30 min: a cada 5 min
]

# Leituras extras depois do início, para ver quem compra atrasado.
# O site costuma tirar o mapa do ar entre 10 e 20 minutos após o início; por isso as leituras são cedo.
MINUTOS_APOS_INICIO = [5, 10]

# Tempo após o início a partir do qual a sessão não é mais acompanhada.
MINUTOS_FIM_ACOMPANHAMENTO = 30

# Marcos com nome: usados nas colunas "vendidos_24h", "vendidos_1h" etc. da visão de resumo.
# Esses marcos nunca são pulados pela pausa da madrugada.
MARCOS_COM_NOME = {
    7 * MINUTOS_POR_DIA: "7d",
    3 * MINUTOS_POR_DIA: "3d",
    48 * 60: "48h",
    24 * 60: "24h",
    6 * 60: "6h",
    3 * 60: "3h",
    2 * 60: "2h",
    60: "1h",
    30: "30min",
    15: "15min",
    5: "5min",
    0: "inicio",
    -5: "apos_5min",
    -10: "apos_10min",
}

# Pausa da madrugada: leituras sem nome que cairiam nesse horário são puladas,
# pois quase não há vendas e assim se economizam requisições.
HORA_INICIO_PAUSA = 1
HORA_FIM_PAUSA = 7

# Tempo máximo de leituras por execução. As sessões mais próximas do início são lidas primeiro;
# o que não couber fica para a execução seguinte (5 minutos depois).
TEMPO_MAXIMO_LEITURAS_SEGUNDOS = 4 * 60

# Se uma execução falhar, as leituras planejadas que ficaram para trás não são repetidas:
# o coletor faz apenas a leitura mais recente que já venceu e registra as anteriores como perdidas.

# --------------------------------------------------------------------------
# Limites usados apenas em testes
# --------------------------------------------------------------------------

LIMITE_LEITURAS_POR_EXECUCAO = int(os.environ.get("LIMITE_LEITURAS", "0"))  # 0 = sem limite
LIMITE_FILMES_POR_EXECUCAO = int(os.environ.get("LIMITE_FILMES", "0"))      # 0 = sem limite
