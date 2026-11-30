"""
Acesso ao Ingresso.com e à API do YouTube.

Toda requisição passa por "baixar_json", que respeita o intervalo mínimo entre
requisições e registra falhas sem interromper o restante da execução.
"""

import time

import requests

from coletor import configuracao

# Momento da última requisição, usado para respeitar o intervalo mínimo.
momento_ultima_requisicao = 0.0

# Quantidade de requisições feitas nesta execução (informada no log).
total_requisicoes = 0

# Código HTTP da última resposta (0 em caso de falha de rede). Permite distinguir, por exemplo,
# um mapa que deixou de existir (404) de uma falha passageira.
ultimo_codigo_http = 0


def baixar_json(url: str, parametros: dict = None):
    """Faz um GET e devolve o JSON da resposta, ou None em caso de falha.

    Respostas 403 ou 429 indicam bloqueio ou excesso de requisições; nesses casos
    a função não insiste, para não agravar a situação.
    """
    global momento_ultima_requisicao
    global total_requisicoes
    global ultimo_codigo_http

    tempo_desde_ultima = time.time() - momento_ultima_requisicao
    if tempo_desde_ultima < configuracao.INTERVALO_MINIMO_SEGUNDOS:
        time.sleep(configuracao.INTERVALO_MINIMO_SEGUNDOS - tempo_desde_ultima)

    total_requisicoes += 1
    ultimo_codigo_http = 0
    try:
        resposta = requests.get(url, params=parametros, headers=configuracao.CABECALHOS, timeout=30)
    except requests.RequestException as erro:
        print(f"  Falha de rede em {url}: {erro}")
        return None
    finally:
        momento_ultima_requisicao = time.time()

    ultimo_codigo_http = resposta.status_code
    if resposta.status_code != 200:
        print(f"  Resposta {resposta.status_code} em {url}")
        return None

    try:
        return resposta.json()
    except ValueError:
        print(f"  Resposta sem JSON válido em {url}")
        return None


def buscar_cinema(chave_cinema: str):
    """Dados do cinema: id, cidade, rede, bairro e salas."""
    return baixar_json(configuracao.URL_CINEMA.format(chave=chave_cinema))


def buscar_programacao(id_cidade: str, id_cinema: str):
    """Programação de todos os dias disponíveis, incluindo sessões em pré-venda."""
    url = configuracao.URL_PROGRAMACAO.format(id_cidade=id_cidade, id_cinema=id_cinema)
    return baixar_json(url)


def buscar_detalhes_filme(chave_filme: str):
    """Detalhes do filme: data de estreia, país de origem, diretor, elenco etc."""
    return baixar_json(configuracao.URL_FILME.format(chave_filme=chave_filme))


def buscar_mapa_assentos(id_sessao: str, id_setor: str):
    """Mapa de assentos de uma sessão, com o status de cada assento."""
    url = configuracao.URL_ASSENTOS.format(id_sessao=id_sessao, id_setor=id_setor)
    return baixar_json(url)


def buscar_clima(latitude: float, longitude: float):
    """Clima por hora dos últimos 2 dias e de hoje, na coordenada informada (horário do Rio)."""
    parametros = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": configuracao.VARIAVEIS_CLIMA,
        "timezone": "America/Sao_Paulo",
        "past_days": 2,
        "forecast_days": 1,
    }
    return baixar_json(configuracao.URL_CLIMA, parametros)


def buscar_estatisticas_youtube(ids_videos: list) -> dict:
    """Visualizações, curtidas e comentários de até 50 vídeos por consulta.

    Devolve um dicionário {id_video: {"visualizacoes": ..., "curtidas": ..., "comentarios": ...}}.
    Sem chave configurada, devolve um dicionário vazio.
    """
    estatisticas = {}
    if configuracao.CHAVE_YOUTUBE == "":
        return estatisticas

    for inicio in range(0, len(ids_videos), 50):
        lote = ids_videos[inicio:inicio + 50]
        parametros = {
            "part": "statistics",
            "id": ",".join(lote),
            "key": configuracao.CHAVE_YOUTUBE,
        }
        dados = baixar_json(configuracao.URL_YOUTUBE, parametros)
        if dados is None:
            continue
        for video in dados.get("items", []):
            numeros = video.get("statistics", {})
            estatisticas[video["id"]] = {
                "visualizacoes": numeros.get("viewCount"),
                "curtidas": numeros.get("likeCount"),
                "comentarios": numeros.get("commentCount"),
            }
    return estatisticas
