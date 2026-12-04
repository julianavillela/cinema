"""
Execução do coletor (chamada a cada 5 minutos pelo GitHub Actions).

Cada execução:
    1. Atualiza a programação a cada 6 horas (sessões novas, preços, cancelamentos).
    2. Atualiza os detalhes dos filmes uma vez por dia (estreia, país, cinemas exibindo).
    3. Registra as visualizações dos trailers no YouTube (se houver chave) e o clima de hora em hora
       do dia anterior na localização do cinema, uma vez por dia cada.
    4. Faz as leituras do mapa de assentos que estão na hora, segundo a agenda.
    5. Grava os dados em CSV e a memória do coletor em JSON.
    6. Uma vez por dia, gera o resumo de cobertura do dia anterior.

Uso:
    python -m coletor.executar

Código de saída 1 indica problema (por exemplo, cobertura baixa no resumo diário),
o que faz o GitHub avisar por e-mail.
"""

import sys
from datetime import datetime, timedelta

from coletor import acesso_site, agenda, armazenamento, configuracao, processamento

# Conversão entre status e uma letra, para guardar o estado dos assentos de forma compacta.
STATUS_PARA_LETRA = {"livre": "L", "reservado": "R", "ocupado": "O", "bloqueado": "B"}
LETRA_PARA_STATUS = {"L": "livre", "R": "reservado", "O": "ocupado", "B": "bloqueado"}

# Cobertura mínima aceitável no resumo diário (fração de sessões com leitura perto do início).
COBERTURA_MINIMA = 0.9


def registrar(log: list, etapa: str, sucesso: bool, mensagem: str):
    """Acrescenta uma linha ao log da execução e mostra a mensagem no terminal."""
    log.append({
        "momento": processamento.formatar_momento(datetime.now(configuracao.FUSO_RIO)),
        "etapa": etapa,
        "sucesso": 1 if sucesso else 0,
        "mensagem": mensagem,
    })
    print(f"[{etapa}] {mensagem}")


# --------------------------------------------------------------------------
# Estado compacto dos assentos
# --------------------------------------------------------------------------

def compactar_status(status: dict, ordem_ids: list) -> str:
    """Transforma {id_assento: status} em um texto com uma letra por assento, na ordem dada."""
    letras = []
    for id_assento in ordem_ids:
        letras.append(STATUS_PARA_LETRA.get(status.get(id_assento), "B"))
    return "".join(letras)


def descompactar_status(texto: str, ordem_ids: list) -> dict:
    """Operação inversa de compactar_status. Devolve {} se o texto não corresponder à ordem."""
    if len(texto) != len(ordem_ids):
        return {}
    status = {}
    for posicao, id_assento in enumerate(ordem_ids):
        status[id_assento] = LETRA_PARA_STATUS.get(texto[posicao], "bloqueado")
    return status


# --------------------------------------------------------------------------
# Etapas
# --------------------------------------------------------------------------

def atualizar_programacao(controle: dict, cadastros: dict, agora: datetime, log: list) -> bool:
    """Atualiza cinema, salas e sessões. Devolve False se não foi possível obter a programação."""
    dados_cinema = acesso_site.buscar_cinema(configuracao.CHAVE_CINEMA)
    if dados_cinema is None:
        registrar(log, "programacao", False, "Não foi possível obter os dados do cinema.")
        return False

    cinema = processamento.extrair_cinema(dados_cinema)
    cadastros["cinemas"][cinema["id_cinema"]] = cinema
    cadastros["salas"] = processamento.extrair_salas(dados_cinema, cadastros["salas"])
    controle["id_cinema"] = dados_cinema["id"]
    controle["id_cidade"] = dados_cinema["cityId"]

    programacao = acesso_site.buscar_programacao(controle["id_cidade"], controle["id_cinema"])
    if programacao is None:
        registrar(log, "programacao", False, "Não foi possível obter a programação.")
        return False

    sessoes_vistas = processamento.extrair_sessoes_da_programacao(programacao, controle["id_cinema"], agora)
    cadastro, novas, removidas = processamento.atualizar_cadastro_sessoes(cadastros["sessoes"], sessoes_vistas, agora)
    cadastros["sessoes"] = cadastro
    controle["ultima_programacao"] = processamento.formatar_momento(agora)

    registrar(log, "programacao", True,
              f"{len(sessoes_vistas)} sessões na programação; {novas} novas; {removidas} removidas.")
    return True


def atualizar_detalhes_filmes(controle: dict, cadastros: dict, hoje: str, log: list):
    """Busca os detalhes de cada filme em cartaz, uma vez por dia por filme."""
    consultados = controle.setdefault("detalhes_filmes_consultados_em", {})

    filmes_ativos = {}
    for registro in cadastros["sessoes"].values():
        if registro["data_sessao"] >= hoje and registro.get("chave_filme"):
            filmes_ativos[registro["id_filme"]] = registro["chave_filme"]

    quantidade = 0
    for id_filme, chave_filme in sorted(filmes_ativos.items()):
        if consultados.get(id_filme) == hoje:
            continue
        limite = configuracao.LIMITE_FILMES_POR_EXECUCAO
        if limite and quantidade >= limite:
            break

        detalhes = acesso_site.buscar_detalhes_filme(chave_filme)
        quantidade += 1
        if detalhes is None:
            registrar(log, "detalhes_filme", False, f"Falha ao obter detalhes de {chave_filme}.")
            continue

        campos = processamento.extrair_detalhes_filme(detalhes)
        processamento.aplicar_detalhes_filme(cadastros["sessoes"], id_filme, campos, hoje)
        consultados[id_filme] = hoje

    if quantidade:
        registrar(log, "detalhes_filme", True, f"Detalhes atualizados de {quantidade} filmes.")


def registrar_trailers(controle: dict, cadastros: dict, hoje: str, log: list) -> list:
    """Visualizações diárias dos trailers no YouTube (uma vez por dia)."""
    if configuracao.CHAVE_YOUTUBE == "" or controle.get("ultimo_registro_trailers") == hoje:
        return []

    videos = {}
    for registro in cadastros["sessoes"].values():
        url = registro.get("url_trailer") or ""
        if registro["data_sessao"] >= hoje and "v=" in url:
            id_video = url.split("v=")[1].split("&")[0]
            videos[id_video] = (registro["id_filme"], registro["titulo"])

    estatisticas = acesso_site.buscar_estatisticas_youtube(sorted(videos.keys()))
    linhas = []
    for id_video, numeros in estatisticas.items():
        id_filme, titulo = videos[id_video]
        linha = {"data": hoje, "id_filme": id_filme, "titulo": titulo, "id_video": id_video}
        linha.update(numeros)
        linhas.append(linha)

    controle["ultimo_registro_trailers"] = hoje
    registrar(log, "trailers", True, f"{len(linhas)} trailers registrados de {len(videos)} encontrados.")
    return linhas


def registrar_clima(controle: dict, cadastros: dict, agora: datetime, log: list) -> tuple:
    """Clima de hora em hora do dia anterior, na localização do cinema (uma vez por dia).

    Devolve (data, linhas). O dia anterior é usado porque já está completo.
    """
    ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    if controle.get("ultimo_registro_clima") == ontem:
        return ontem, []

    latitude = None
    longitude = None
    for cinema in cadastros["cinemas"].values():
        if cinema.get("latitude") and cinema.get("longitude"):
            latitude = cinema["latitude"]
            longitude = cinema["longitude"]
    if latitude is None:
        return ontem, []

    dados_clima = acesso_site.buscar_clima(latitude, longitude)
    if dados_clima is None:
        registrar(log, "clima", False, "Não foi possível obter o clima.")
        return ontem, []

    linhas = processamento.extrair_clima_do_dia(dados_clima, ontem)
    controle["ultimo_registro_clima"] = ontem
    registrar(log, "clima", True, f"Clima de {ontem}: {len(linhas)} horas registradas.")
    return ontem, linhas


def fazer_leituras(cadastros: dict, acompanhamento: dict, ordem_assentos: dict, agora: datetime, log: list) -> dict:
    """Faz as leituras de mapa que estão na hora e devolve as novas linhas de leituras, mudanças e compras."""
    novas = {"leituras": [], "mudancas_assento": [], "compras": []}

    # Sessões em ordem de horário: as mais próximas do início são lidas primeiro.
    sessoes = sorted(cadastros["sessoes"].values(), key=lambda registro: registro["data_hora_inicio"])

    quantidade = 0
    perdidas_total = 0
    adiadas = 0
    inicio_das_leituras = datetime.now(configuracao.FUSO_RIO)
    for registro in sessoes:
        if str(registro.get("removida_da_programacao")) == "1":
            continue

        id_sessao = registro["id_sessao"]
        inicio = processamento.ler_momento(registro["data_hora_inicio"])

        # Sessões encerradas não são mais acompanhadas (a memória delas já foi apagada).
        if sessao_encerrada(inicio, agora):
            continue

        vista_em = processamento.ler_momento(registro["vista_pela_primeira_vez"])
        memoria = acompanhamento.setdefault(id_sessao, {"feitos": [], "status": ""})

        escolhida, perdidas = agenda.leitura_vencida(inicio, agora, memoria["feitos"], vista_em)
        if escolhida is None:
            continue

        limite = configuracao.LIMITE_LEITURAS_POR_EXECUCAO
        if limite and quantidade >= limite:
            break

        segundos_gastos = (datetime.now(configuracao.FUSO_RIO) - inicio_das_leituras).total_seconds()
        if segundos_gastos > configuracao.TEMPO_MAXIMO_LEITURAS_SEGUNDOS:
            adiadas += 1
            continue

        mapa = acesso_site.buscar_mapa_assentos(id_sessao, registro["id_setor"])
        quantidade += 1
        if mapa is None or "lines" not in mapa:
            sessao_ja_comecou = agora >= inicio
            mapa_inexistente = acesso_site.ultimo_codigo_http == 404
            if sessao_ja_comecou and mapa_inexistente:
                # O mapa sai do ar alguns minutos após o início, quando as vendas se encerram.
                # A sessão é dada como concluída: todas as leituras planejadas ficam resolvidas.
                todas = []
                for minutos_antes, _ in agenda.leituras_planejadas(inicio):
                    todas.append(minutos_antes)
                memoria["feitos"] = todas
                registrar(log, "leitura", True, f"Sessão {id_sessao}: vendas encerradas (mapa indisponível após o início).")
            elif mapa_inexistente and agora.strftime("%Y-%m-%d") == registro["data_sessao"]:
                # Mapa sumiu no próprio dia da sessão, antes do início: provável cancelamento de
                # última hora (por exemplo, por falta de público). A sessão deixa de ser acompanhada.
                registro["cancelada_no_dia"] = 1
                if not registro.get("cancelada_em"):
                    registro["cancelada_em"] = processamento.formatar_momento(agora)
                todas = []
                for minutos_antes, _ in agenda.leituras_planejadas(inicio):
                    todas.append(minutos_antes)
                memoria["feitos"] = todas
                registrar(log, "sessao_cancelada", True,
                          f"Sessão {id_sessao}: mapa indisponível antes do início, no dia da sessão (404); provável cancelamento.")
            elif mapa_inexistente:
                # Sessão de outro dia sem mapa (provavelmente cancelada ou alterada no site; a próxima
                # atualização da programação deve marcá-la como removida). Tenta de novo só no próximo
                # horário planejado. É um comportamento esperado, por isso não conta como falha.
                memoria["feitos"] = agenda.todas_as_vencidas(inicio, agora)
                registrar(log, "sessao_sem_mapa", True,
                          f"Sessão {id_sessao}: mapa indisponível (404); nova tentativa no próximo horário planejado.")
            else:
                # Falha passageira (rede, servidor): tenta de novo na próxima execução.
                registrar(log, "leitura", False, f"Falha ao ler o mapa da sessão {id_sessao}.")
            continue

        momento = datetime.now(configuracao.FUSO_RIO)
        minutos_para_inicio = round((inicio - momento).total_seconds() / 60)
        marco = agenda.nome_do_marco(escolhida, minutos_para_inicio)
        leitura = processamento.montar_leitura(mapa, id_sessao, momento, minutos_para_inicio, marco)

        # Cadastro dos assentos e da sala (atualizado sempre que o desenho da sala mudar).
        id_sala = registro["id_sala"]
        assentos_do_mapa, dados_sala = processamento.extrair_assentos_e_sala(mapa, id_sala)
        ordem_atual = sorted(assentos_do_mapa.keys())
        if ordem_assentos.get(id_sala) != ordem_atual:
            cadastros["assentos"].update(assentos_do_mapa)
            ordem_assentos[id_sala] = ordem_atual
            sala = cadastros["salas"].setdefault(id_sala, {"id_sala": id_sala, "nome_sala": id_sala})
            sala.update(dados_sala)

        # Mudanças em relação à leitura anterior desta sessão.
        # Se o mapa voltou a existir, a sessão não foi cancelada (o 404 anterior era passageiro).
        if str(registro.get("cancelada_no_dia")) == "1":
            registro["cancelada_no_dia"] = 0
            registro["cancelada_em"] = ""

        status_atual = processamento.status_dos_assentos(mapa)
        status_anterior = descompactar_status(memoria["status"], ordem_atual)
        mudancas = processamento.comparar_leituras(status_anterior, status_atual, leitura)
        compras = processamento.identificar_compras(mudancas, cadastros["assentos"])

        novas["leituras"].append(leitura)
        novas["mudancas_assento"].extend(mudancas)
        novas["compras"].extend(compras)

        memoria["status"] = compactar_status(status_atual, ordem_atual)
        # Todas as leituras planejadas até agora ficam resolvidas: a feita agora, as perdidas
        # e as que eram anteriores ao aparecimento da sessão na programação.
        memoria["feitos"] = agenda.todas_as_vencidas(inicio, agora)
        perdidas_total += len(perdidas)

    if quantidade:
        registrar(log, "leitura", True, f"{len(novas['leituras'])} leituras feitas.")
    if adiadas:
        registrar(log, "leitura", True, f"{adiadas} leituras adiadas para a próxima execução (limite de tempo).")
    if perdidas_total:
        registrar(log, "leitura_perdida", False, f"{perdidas_total} leituras planejadas ficaram para trás.")
    return novas


def sessao_encerrada(inicio: datetime, agora: datetime) -> bool:
    """Indica se a sessão já passou do tempo de acompanhamento (30 min após o início)."""
    limite = inicio + timedelta(minutes=configuracao.MINUTOS_FIM_ACOMPANHAMENTO)
    return agora > limite


def limpar_acompanhamento(acompanhamento: dict, cadastros: dict, agora: datetime):
    """Remove da memória as sessões que já terminaram a agenda (30 min após o início) ou foram removidas."""
    for id_sessao in list(acompanhamento.keys()):
        registro = cadastros["sessoes"].get(id_sessao)
        if registro is None:
            del acompanhamento[id_sessao]
            continue
        inicio = processamento.ler_momento(registro["data_hora_inicio"])
        terminou = sessao_encerrada(inicio, agora)
        removida = str(registro.get("removida_da_programacao")) == "1"
        if terminou or removida:
            del acompanhamento[id_sessao]


def gerar_resumo_diario(controle: dict, cadastros: dict, agora: datetime, log: list) -> bool:
    """Resumo de cobertura do dia anterior. Devolve False se a cobertura ficou abaixo do mínimo."""
    ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    if controle.get("ultimo_resumo") == ontem or agora.hour < configuracao.HORA_INICIO_PAUSA + 1:
        return True

    sessoes_de_ontem = []
    for registro in cadastros["sessoes"].values():
        if registro["data_sessao"] == ontem and str(registro.get("removida_da_programacao")) != "1":
            sessoes_de_ontem.append(registro["id_sessao"])

    # A leitura do início pode cair no dia seguinte (sessões perto da meia-noite).
    leituras = armazenamento.ler_eventos_do_dia("leituras", ontem)
    leituras += armazenamento.ler_eventos_do_dia("leituras", agora.strftime("%Y-%m-%d"))

    com_leitura_final = set()
    total_leituras_ontem = 0
    for leitura in leituras:
        if leitura["momento_leitura"].startswith(ontem):
            total_leituras_ontem += 1
        if leitura["marco_antecedencia"] in ("5min", "inicio"):
            com_leitura_final.add(leitura["id_sessao"])

    cobertas = 0
    for id_sessao in sessoes_de_ontem:
        if id_sessao in com_leitura_final:
            cobertas += 1

    cobertura = 1.0
    if sessoes_de_ontem:
        cobertura = cobertas / len(sessoes_de_ontem)

    falhas = 0
    for linha in armazenamento.ler_eventos_do_dia("log_coleta", ontem):
        if linha["sucesso"] == "0":
            falhas += 1

    resumo = {
        "data": ontem,
        "sessoes": len(sessoes_de_ontem),
        "sessoes_com_leitura_no_inicio": cobertas,
        "cobertura": round(cobertura, 3),
        "leituras_feitas": total_leituras_ontem,
        "registros_de_falha_no_log": falhas,
    }
    armazenamento.gravar_estado_resumo(ontem, resumo)
    controle["ultimo_resumo"] = ontem

    sucesso = cobertura >= COBERTURA_MINIMA
    registrar(log, "resumo_diario", sucesso,
              f"{ontem}: {cobertas}/{len(sessoes_de_ontem)} sessões com leitura no início "
              f"({cobertura:.0%}); {total_leituras_ontem} leituras; {falhas} falhas no log.")
    return sucesso


# --------------------------------------------------------------------------
# Execução principal
# --------------------------------------------------------------------------

def principal() -> int:
    agora = datetime.now(configuracao.FUSO_RIO)
    hoje = agora.strftime("%Y-%m-%d")
    log = []
    tudo_certo = True

    controle = armazenamento.ler_estado("controle")
    acompanhamento = armazenamento.ler_estado("sessoes_em_acompanhamento")
    ordem_assentos = armazenamento.ler_estado("ordem_assentos")
    cadastros = {}
    for tabela in ["cinemas", "salas", "assentos", "sessoes"]:
        cadastros[tabela] = armazenamento.ler_cadastro(tabela)

    # 1. Programação
    precisa_programacao = True
    if controle.get("ultima_programacao"):
        ultima = processamento.ler_momento(controle["ultima_programacao"])
        horas_desde_ultima = (agora - ultima).total_seconds() / 3600
        precisa_programacao = horas_desde_ultima >= configuracao.HORAS_ENTRE_PROGRAMACOES
    if precisa_programacao:
        if not atualizar_programacao(controle, cadastros, agora, log):
            tudo_certo = False

    # 2. Detalhes dos filmes
    atualizar_detalhes_filmes(controle, cadastros, hoje, log)

    # 3. Trailers e clima (uma vez por dia cada)
    linhas_trailers = registrar_trailers(controle, cadastros, hoje, log)
    data_clima, linhas_clima = registrar_clima(controle, cadastros, agora, log)

    # 4. Leituras do mapa de assentos
    novas = fazer_leituras(cadastros, acompanhamento, ordem_assentos, agora, log)
    limpar_acompanhamento(acompanhamento, cadastros, agora)

    # 5. Gravação
    for tabela in ["cinemas", "salas", "assentos", "sessoes"]:
        armazenamento.gravar_cadastro(tabela, cadastros[tabela])
    for tabela, linhas in novas.items():
        armazenamento.acrescentar_eventos(tabela, hoje, linhas)
    armazenamento.acrescentar_eventos("trailer_diario", hoje, linhas_trailers)
    armazenamento.acrescentar_eventos("clima_hora", data_clima, linhas_clima)

    # 6. Resumo diário (depois de gravar, para incluir as leituras desta execução)
    if not gerar_resumo_diario(controle, cadastros, agora, log):
        tudo_certo = False

    registrar(log, "execucao", True, f"{acesso_site.total_requisicoes} requisições nesta execução.")
    armazenamento.acrescentar_eventos("log_coleta", hoje, log)
    armazenamento.gravar_estado("controle", controle)
    armazenamento.gravar_estado("sessoes_em_acompanhamento", acompanhamento)
    armazenamento.gravar_estado("ordem_assentos", ordem_assentos)

    if tudo_certo:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(principal())
