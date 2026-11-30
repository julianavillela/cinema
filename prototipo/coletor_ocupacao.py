"""
Protótipo de coleta de ocupação de salas de cinema a partir do Ingresso.com.

Fluxo:
    1. Consulta a programação do dia de um cinema (API pública de conteúdo).
    2. Agenda a coleta de cada sessão para N minutos antes do início (padrão: 5).
    3. No horário agendado, baixa o mapa de assentos da sessão e conta os assentos
       por status.
    4. Grava o resultado em um banco SQLite.

Uso (exemplos):
    python coletor_ocupacao.py --cinema kinoplex-tijuca --apenas-listar
    python coletor_ocupacao.py --cinema kinoplex-tijuca --limite-sessoes 2

Entradas: identificador do cinema na URL do site (ex.: "kinoplex-tijuca").
Saída: tabela "coletas" no arquivo SQLite indicado em --banco.

Observação: protótipo para estudo de viabilidade. Mantém intervalo mínimo entre
requisições e não deve ser usado para coleta em larga escala sem autorização.
"""

import argparse
import sqlite3
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# --------------------------------------------------------------------------
# Configurações
# --------------------------------------------------------------------------

FUSO_RIO = ZoneInfo("America/Sao_Paulo")  # Rio de Janeiro usa o mesmo fuso de São Paulo.

URL_CINEMA = "https://api-content.ingresso.com/v0/theaters/url-key/{chave_url}/partnership/home"
URL_PROGRAMACAO = (
    "https://api-content.ingresso.com/v0/sessions/city/{id_cidade}/theater/{id_cinema}"
    "/partnership/home/groupBy/sessionType?date={data}"
)
URL_ASSENTOS = "https://api.ingresso.com/v1/sessions/{id_sessao}/sections/{id_setor}/seats"

CABECALHOS = {
    "User-Agent": "coletor-tcc-ocupacao/0.1 (pesquisa academica; baixa frequencia)",
    "Accept": "application/json",
    "Accept-Language": "pt-BR",
}

# Intervalo mínimo entre duas requisições quaisquer, para não sobrecarregar o site.
INTERVALO_MINIMO_SEGUNDOS = 3

# Status que o mapa de assentos retorna e como cada um é classificado na contagem.
#   Occupied         -> ingresso vendido
#   Reserved         -> assento preso em um carrinho de compra ainda não concluído
#   PhysicalDistance -> assento bloqueado pelo cinema (não está à venda)
#   Available        -> livre
STATUS_OCUPADO = "Occupied"
STATUS_RESERVADO = "Reserved"
STATUS_LIVRE = "Available"

# Momento da última requisição, usado para respeitar o intervalo mínimo.
momento_ultima_requisicao = 0.0


# --------------------------------------------------------------------------
# Acesso ao site
# --------------------------------------------------------------------------

def baixar_json(url: str):
    """Faz uma requisição GET respeitando o intervalo mínimo e devolve o JSON.

    Devolve None quando a resposta não é bem-sucedida, para que o chamador
    decida o que fazer sem interromper o restante da coleta.
    """
    global momento_ultima_requisicao

    tempo_desde_ultima = time.time() - momento_ultima_requisicao
    if tempo_desde_ultima < INTERVALO_MINIMO_SEGUNDOS:
        time.sleep(INTERVALO_MINIMO_SEGUNDOS - tempo_desde_ultima)

    try:
        resposta = requests.get(url, headers=CABECALHOS, timeout=30)
    except requests.RequestException as erro:
        print(f"  Falha de rede ao acessar {url}: {erro}")
        return None
    finally:
        momento_ultima_requisicao = time.time()

    if resposta.status_code != 200:
        # 403 ou 429 indicam bloqueio ou excesso de requisições: não insistir.
        print(f"  Resposta {resposta.status_code} em {url}")
        return None

    return resposta.json()


def buscar_cinema(chave_url: str):
    """Obtém id, nome e cidade do cinema a partir do identificador usado na URL do site."""
    dados = baixar_json(URL_CINEMA.format(chave_url=chave_url))
    if dados is None:
        return None

    cinema = {
        "id_cinema": dados["id"],
        "id_cidade": dados["cityId"],
        "nome": dados["name"],
        "rede": dados["corporation"],
    }
    return cinema


def listar_sessoes_do_dia(cinema: dict, data: str) -> list:
    """Lista as sessões de um cinema em uma data (formato AAAA-MM-DD).

    Cada sessão vem com filme, sala, horário de início e o setor usado para
    consultar o mapa de assentos.
    """
    url = URL_PROGRAMACAO.format(
        id_cidade=cinema["id_cidade"],
        id_cinema=cinema["id_cinema"],
        data=data,
    )
    dados = baixar_json(url)
    if not dados:
        return []

    sessoes = []
    for dia in dados:
        for filme in dia["movies"]:
            for grupo in filme["sessionTypes"]:
                for sessao in grupo["sessions"]:
                    # Sessões sem escolha de lugar não possuem mapa de assentos.
                    if not sessao.get("hasSeatSelection", True):
                        continue
                    if not sessao.get("enabled", True):
                        continue

                    # "realDate" é o horário efetivo; difere de "date" em sessões após a meia-noite.
                    horario_inicio = datetime.fromisoformat(sessao["realDate"]["localDate"])

                    sessoes.append({
                        "id_sessao": sessao["id"],
                        "id_setor": sessao["defaultSector"],
                        "filme": filme["title"],
                        "sala": sessao["room"],
                        "tipo": "/".join(sessao["type"]),
                        "horario_inicio": horario_inicio,
                    })

    sessoes.sort(key=lambda s: s["horario_inicio"])
    return sessoes


def contar_assentos(mapa: dict) -> dict:
    """Conta os assentos do mapa por status.

    "assentos_totais" considera todos os assentos desenhados no mapa, inclusive
    os bloqueados. O campo "totalSeats" da API é guardado à parte, pois nem
    sempre coincide com a quantidade de assentos desenhados.
    """
    contagem = {
        "assentos_totais": 0,
        "assentos_ocupados": 0,
        "assentos_reservados": 0,
        "assentos_livres": 0,
        "assentos_bloqueados": 0,
        "capacidade_declarada": mapa.get("totalSeats"),
    }

    for fileira in mapa["lines"]:
        for assento in fileira["seats"]:
            contagem["assentos_totais"] += 1
            status = assento["status"]
            if status == STATUS_OCUPADO:
                contagem["assentos_ocupados"] += 1
            elif status == STATUS_RESERVADO:
                contagem["assentos_reservados"] += 1
            elif status == STATUS_LIVRE:
                contagem["assentos_livres"] += 1
            else:
                # PhysicalDistance e qualquer outro status desconhecido.
                contagem["assentos_bloqueados"] += 1

    return contagem


# --------------------------------------------------------------------------
# Banco de dados
# --------------------------------------------------------------------------

def criar_banco(caminho: str) -> sqlite3.Connection:
    """Abre (ou cria) o banco SQLite e garante que a tabela de coletas exista."""
    conexao = sqlite3.connect(caminho)
    conexao.execute(
        """
        CREATE TABLE IF NOT EXISTS coletas (
            id                    INTEGER PRIMARY KEY AUTOINCREMENT,
            data                  TEXT,     -- data da sessão (AAAA-MM-DD)
            cinema                TEXT,
            sala                  TEXT,
            filme                 TEXT,
            horario               TEXT,     -- horário de início (HH:MM)
            assentos_totais       INTEGER,  -- assentos desenhados no mapa, incluindo bloqueados
            assentos_ocupados     INTEGER,  -- status Occupied (vendidos)
            momento_da_coleta     TEXT,     -- data e hora local da coleta (ISO 8601)
            id_sessao             TEXT,
            tipo_sessao           TEXT,
            assentos_reservados   INTEGER,  -- presos em carrinhos não finalizados
            assentos_livres       INTEGER,
            assentos_bloqueados   INTEGER,  -- não colocados à venda pelo cinema
            capacidade_declarada  INTEGER   -- campo totalSeats informado pela API
        )
        """
    )
    conexao.commit()
    return conexao


def salvar_coleta(conexao: sqlite3.Connection, cinema: dict, sessao: dict, contagem: dict):
    """Grava uma linha na tabela de coletas."""
    momento_da_coleta = datetime.now(FUSO_RIO).isoformat(timespec="seconds")

    conexao.execute(
        """
        INSERT INTO coletas (
            data, cinema, sala, filme, horario,
            assentos_totais, assentos_ocupados, momento_da_coleta,
            id_sessao, tipo_sessao, assentos_reservados, assentos_livres,
            assentos_bloqueados, capacidade_declarada
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            sessao["horario_inicio"].strftime("%Y-%m-%d"),
            cinema["nome"],
            sessao["sala"],
            sessao["filme"],
            sessao["horario_inicio"].strftime("%H:%M"),
            contagem["assentos_totais"],
            contagem["assentos_ocupados"],
            momento_da_coleta,
            sessao["id_sessao"],
            sessao["tipo"],
            contagem["assentos_reservados"],
            contagem["assentos_livres"],
            contagem["assentos_bloqueados"],
            contagem["capacidade_declarada"],
        ),
    )
    conexao.commit()


# --------------------------------------------------------------------------
# Agendamento
# --------------------------------------------------------------------------

def coletar_sessao(conexao: sqlite3.Connection, cinema: dict, sessao: dict):
    """Baixa o mapa de assentos de uma sessão, conta os assentos e salva no banco."""
    url = URL_ASSENTOS.format(id_sessao=sessao["id_sessao"], id_setor=sessao["id_setor"])
    mapa = baixar_json(url)
    if mapa is None:
        print(f"  Sessão {sessao['id_sessao']} não coletada.")
        return

    contagem = contar_assentos(mapa)
    salvar_coleta(conexao, cinema, sessao, contagem)

    print(
        f"  {sessao['horario_inicio']:%H:%M} | {sessao['sala']} | {sessao['filme']}: "
        f"{contagem['assentos_ocupados']} ocupados de {contagem['assentos_totais']} "
        f"(reservados {contagem['assentos_reservados']}, bloqueados {contagem['assentos_bloqueados']})"
    )


def executar_agenda(conexao: sqlite3.Connection, cinema: dict, sessoes: list, minutos_antes: int):
    """Percorre as sessões em ordem de horário e coleta cada uma N minutos antes do início.

    Sessões que já começaram são ignoradas. Se o horário de coleta já passou,
    mas a sessão ainda não começou, a coleta é feita imediatamente.
    """
    for sessao in sessoes:
        momento_coleta = sessao["horario_inicio"] - timedelta(minutes=minutos_antes)
        agora = datetime.now(FUSO_RIO)

        if agora >= sessao["horario_inicio"]:
            print(f"Ignorada (já começou): {sessao['horario_inicio']:%H:%M} {sessao['filme']}")
            continue

        espera_segundos = (momento_coleta - agora).total_seconds()
        if espera_segundos > 0:
            print(f"Aguardando até {momento_coleta:%H:%M:%S} para coletar "
                  f"{sessao['horario_inicio']:%H:%M} {sessao['filme']}...")
            time.sleep(espera_segundos)

        coletar_sessao(conexao, cinema, sessao)


# --------------------------------------------------------------------------
# Execução principal
# --------------------------------------------------------------------------

def ler_argumentos():
    """Lê as opções de linha de comando."""
    parser = argparse.ArgumentParser(description="Coleta a ocupação das sessões de um cinema no Ingresso.com.")
    parser.add_argument("--cinema", default="kinoplex-tijuca",
                        help="Identificador do cinema na URL do site (ex.: kinoplex-tijuca).")
    parser.add_argument("--data", default=None, help="Data no formato AAAA-MM-DD (padrão: hoje).")
    parser.add_argument("--minutos-antes", type=int, default=5,
                        help="Quantos minutos antes do início a coleta é feita.")
    parser.add_argument("--banco", default="ocupacao_cinemas.db", help="Arquivo SQLite de saída.")
    parser.add_argument("--limite-sessoes", type=int, default=None,
                        help="Coleta apenas as N próximas sessões (útil para testes).")
    parser.add_argument("--apenas-listar", action="store_true",
                        help="Lista as sessões do dia e encerra, sem coletar assentos.")
    return parser.parse_args()


def main():
    argumentos = ler_argumentos()

    data = argumentos.data
    if data is None:
        data = datetime.now(FUSO_RIO).strftime("%Y-%m-%d")

    cinema = buscar_cinema(argumentos.cinema)
    if cinema is None:
        print("Cinema não encontrado ou site indisponível.")
        return
    print(f"Cinema: {cinema['nome']} (rede {cinema['rede']}, id {cinema['id_cinema']}) - data {data}")

    sessoes = listar_sessoes_do_dia(cinema, data)
    print(f"{len(sessoes)} sessões com mapa de assentos encontradas.")

    # Mantém apenas sessões futuras antes de aplicar o limite.
    agora = datetime.now(FUSO_RIO)
    sessoes_futuras = []
    for sessao in sessoes:
        if sessao["horario_inicio"] > agora:
            sessoes_futuras.append(sessao)

    if argumentos.limite_sessoes is not None:
        sessoes_futuras = sessoes_futuras[:argumentos.limite_sessoes]

    for sessao in sessoes:
        print(f"  {sessao['horario_inicio']:%H:%M} | {sessao['sala']} | {sessao['tipo']} | {sessao['filme']}")

    if argumentos.apenas_listar:
        return

    conexao = criar_banco(argumentos.banco)
    executar_agenda(conexao, cinema, sessoes_futuras, argumentos.minutos_antes)
    conexao.close()
    print("Coleta encerrada.")


if __name__ == "__main__":
    main()
