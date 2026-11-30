"""
Conversão das respostas do site em linhas das tabelas do banco.

Nenhuma função deste arquivo faz requisições: elas recebem o JSON já baixado,
o que permite testá-las com arquivos de exemplo.
"""

from datetime import datetime

from coletor import configuracao

# Tradução dos status de assento informados pelo site.
TRADUCAO_STATUS = {
    "Available": "livre",
    "Reserved": "reservado",
    "Occupied": "ocupado",
    "PhysicalDistance": "bloqueado",
}

# Tradução dos tipos de assento informados pelo site.
TRADUCAO_TIPO_ASSENTO = {
    "Regular": "Comum",
    "SuperSeatLeft": "Par esquerdo",
    "SuperSeatRight": "Par direito",
    "Couple": "Casal",
    "Disability": "Cadeirante",
    "Companion": "Acompanhante",
    "Obese": "Obeso",
    "ReducedMobility": "Mobilidade reduzida",
}

IDIOMAS = ["Dublado", "Legendado", "Nacional"]

DIAS_DA_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def formatar_momento(momento: datetime) -> str:
    """Data e hora local no formato 'AAAA-MM-DD HH:MM:SS'."""
    return momento.astimezone(configuracao.FUSO_RIO).strftime("%Y-%m-%d %H:%M:%S")


def ler_momento(texto: str) -> datetime:
    """Converte 'AAAA-MM-DD HH:MM:SS' (horário do Rio) em datetime com fuso."""
    return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").replace(tzinfo=configuracao.FUSO_RIO)


def juntar_lista(valores) -> str:
    """Transforma uma lista em texto separado por vírgulas (texto vazio se a lista estiver vazia)."""
    if not valores:
        return ""
    textos = []
    for valor in valores:
        if isinstance(valor, dict):
            # Alguns campos vêm como lista de objetos; usa o nome quando existir.
            textos.append(str(valor.get("name") or valor.get("title") or valor))
        else:
            textos.append(str(valor))
    return ", ".join(textos)


# --------------------------------------------------------------------------
# Cinema e salas
# --------------------------------------------------------------------------

def extrair_cinema(dados_cinema: dict) -> dict:
    """Linha da tabela de cinemas, incluindo a localização usada para buscar o clima."""
    localizacao = dados_cinema.get("geolocation") or {}
    return {
        "id_cinema": dados_cinema["id"],
        "nome_cinema": dados_cinema["name"],
        "rede": dados_cinema.get("corporation"),
        "bairro": dados_cinema.get("neighborhood"),
        "cidade": dados_cinema.get("cityName"),
        "uf": dados_cinema.get("uf"),
        "latitude": localizacao.get("lat"),
        "longitude": localizacao.get("lng"),
    }


def extrair_clima_do_dia(dados_clima: dict, data: str) -> list:
    """Linhas da tabela de clima (uma por hora) para a data informada, no formato 'AAAA-MM-DD'."""
    horas = dados_clima.get("hourly") or {}
    linhas = []
    for posicao, momento in enumerate(horas.get("time", [])):
        # O momento vem como 'AAAA-MM-DDTHH:MM', já no horário do Rio.
        if not momento.startswith(data):
            continue
        linhas.append({
            "data_hora": momento.replace("T", " ") + ":00",
            "temperatura_c": horas["temperature_2m"][posicao],
            "sensacao_termica_c": horas["apparent_temperature"][posicao],
            "chuva_mm": horas["precipitation"][posicao],
            "umidade_pct": horas["relative_humidity_2m"][posicao],
        })
    return linhas


def montar_id_sala(id_cinema: str, nome_sala: str) -> str:
    """Identificador da sala, ex.: '1220-Sala 13'."""
    return f"{id_cinema}-{nome_sala}"


def tipo_da_sala(nome_completo: str) -> str:
    """Tipo da sala a partir do nome completo, ex.: 'UCI New York 8 - De Lux' -> 'De Lux'."""
    if " - " in nome_completo:
        return nome_completo.split(" - ", 1)[1].strip()
    return "Comum"


def extrair_salas(dados_cinema: dict, salas_existentes: dict) -> dict:
    """Atualiza nome completo e tipo de cada sala, preservando as informações vindas do mapa."""
    salas = dict(salas_existentes)
    for sala in dados_cinema.get("rooms") or []:
        id_sala = montar_id_sala(dados_cinema["id"], sala["name"])
        registro = dict(salas.get(id_sala, {}))
        nome_completo = sala.get("fullName") or sala["name"]
        registro["id_sala"] = id_sala
        registro["id_cinema"] = dados_cinema["id"]
        registro["nome_sala"] = sala["name"]
        registro["nome_completo_sala"] = nome_completo
        registro["tipo_sala"] = tipo_da_sala(nome_completo)
        salas[id_sala] = registro
    return salas


# --------------------------------------------------------------------------
# Programação
# --------------------------------------------------------------------------

def separar_idioma_e_formato(tipos: list) -> tuple:
    """Separa os tipos da sessão em idioma (Dublado/Legendado/Nacional) e formato (2D, 3D, XD...)."""
    idioma = ""
    formatos = []
    for tipo in tipos:
        nome = tipo.get("name", "")
        if nome in IDIOMAS:
            idioma = nome
        elif nome == "Normal":
            formatos.append("2D")
        else:
            formatos.append(nome)
    return idioma, ", ".join(formatos)


def primeiro_trailer_youtube(filme: dict) -> str:
    """Link do primeiro trailer do YouTube informado para o filme (texto vazio se não houver)."""
    for trailer in filme.get("trailers") or []:
        if trailer.get("type") == "YouTube" and trailer.get("url"):
            return trailer["url"]
    return ""


def extrair_sessoes_da_programacao(programacao: list, id_cinema: str, agora: datetime) -> list:
    """Lista de linhas da tabela de sessões a partir da programação (sem os detalhes do filme)."""
    momento_agora = formatar_momento(agora)
    sessoes = []

    for dia in programacao:
        for filme in dia.get("movies", []):
            for grupo in filme.get("sessionTypes", []):
                for sessao in grupo.get("sessions", []):
                    if not sessao.get("hasSeatSelection", True):
                        continue

                    inicio = datetime.fromisoformat(sessao["realDate"]["localDate"]).astimezone(configuracao.FUSO_RIO)
                    idioma, formato = separar_idioma_e_formato(sessao.get("types") or [])

                    aliases = []
                    for tipo in sessao.get("types") or []:
                        aliases.append(tipo.get("alias") or tipo.get("name"))

                    sessoes.append({
                        "id_sessao": sessao["id"],
                        "id_sala": montar_id_sala(id_cinema, sessao["room"]),
                        "id_setor": sessao.get("defaultSector"),
                        "data_sessao": inicio.strftime("%Y-%m-%d"),
                        "data_cinematografica": sessao["date"]["localDate"][:10],
                        "hora_inicio": inicio.strftime("%H:%M"),
                        "data_hora_inicio": formatar_momento(inicio),
                        "dia_semana": DIAS_DA_SEMANA[inicio.weekday()],
                        "id_filme": filme.get("id"),
                        "chave_filme": filme.get("urlKey"),
                        "tipo_conteudo": filme.get("type"),
                        "titulo": filme.get("title"),
                        "titulo_original": filme.get("originalTitle"),
                        "generos": juntar_lista(filme.get("genres")),
                        "classificacao_indicativa": filme.get("contentRating"),
                        "descritores_classificacao": juntar_lista(filme.get("ratingDescriptors")),
                        "duracao_minutos": filme.get("duration"),
                        "distribuidora": filme.get("distributor"),
                        "eh_relancamento": 1 if filme.get("isReexhibition") else 0,
                        "ano_lancamento": filme.get("releaseYear"),
                        "url_trailer": primeiro_trailer_youtube(filme),
                        "id_ancine_filme": filme.get("ancineId") or "",
                        "idioma": idioma,
                        "formato": formato,
                        "tipos_sessao": ", ".join(aliases),
                        "tags": juntar_lista(filme.get("tags")),
                        "acessibilidade": juntar_lista(filme.get("accessibilityHubs")),
                        "preco_inteira": sessao.get("price"),
                        "em_pre_venda": 1 if filme.get("inPreSale") else 0,
                        "sessao_habilitada": 1 if sessao.get("enabled", True) else 0,
                        "mensagem_bloqueio": sessao.get("blockMessage") or "",
                        "vista_em": momento_agora,
                    })
    return sessoes


def atualizar_cadastro_sessoes(cadastro: dict, sessoes_vistas: list, agora: datetime) -> tuple:
    """Junta as sessões vistas agora ao cadastro existente.

    - Sessão nova: entra com todos os campos e "vista_pela_primeira_vez".
    - Sessão já conhecida: atualiza "vista_pela_ultima_vez", o último preço, a habilitação e a mensagem.
    - Sessão futura que sumiu da programação: marcada como removida (provável cancelamento).

    Devolve (cadastro_atualizado, quantidade_de_novas, quantidade_de_removidas).
    """
    novas = 0
    removidas = 0
    ids_vistos = set()

    for sessao in sessoes_vistas:
        id_sessao = sessao["id_sessao"]
        ids_vistos.add(id_sessao)

        if id_sessao not in cadastro:
            registro = dict(sessao)
            registro["preco_inteira_ultimo"] = sessao["preco_inteira"]
            registro["vista_pela_primeira_vez"] = sessao["vista_em"]
            registro["vista_pela_ultima_vez"] = sessao["vista_em"]
            registro["removida_da_programacao"] = 0
            cadastro[id_sessao] = registro
            novas += 1
        else:
            registro = cadastro[id_sessao]
            registro["preco_inteira_ultimo"] = sessao["preco_inteira"]
            registro["sessao_habilitada"] = sessao["sessao_habilitada"]
            registro["mensagem_bloqueio"] = sessao["mensagem_bloqueio"]
            registro["vista_pela_ultima_vez"] = sessao["vista_em"]
            registro["removida_da_programacao"] = 0
            # Campos do filme podem ser corrigidos pelo site depois; mantém a versão mais recente.
            for campo in ["generos", "classificacao_indicativa", "descritores_classificacao", "duracao_minutos",
                          "distribuidora", "url_trailer", "tags", "acessibilidade", "chave_filme"]:
                if sessao.get(campo):
                    registro[campo] = sessao[campo]

    # Sessões que ainda não começaram (com folga de 30 min) e não apareceram mais na programação.
    for id_sessao, registro in cadastro.items():
        if id_sessao in ids_vistos:
            continue
        inicio = ler_momento(registro["data_hora_inicio"])
        minutos_para_inicio = (inicio - agora).total_seconds() / 60
        if minutos_para_inicio > 30 and str(registro.get("removida_da_programacao")) != "1":
            registro["removida_da_programacao"] = 1
            removidas += 1

    return cadastro, novas, removidas


def extrair_detalhes_filme(detalhes: dict) -> dict:
    """Campos do filme que só existem na página de detalhes."""
    estreia = ""
    if detalhes.get("premiereDate") and detalhes["premiereDate"].get("localDate"):
        estreia = detalhes["premiereDate"]["localDate"][:10]

    pais = detalhes.get("countryOrigin") or ""
    eh_nacional = 1 if "brasil" in pais.lower() else 0

    return {
        "tipo_conteudo": detalhes.get("type"),
        "pais_origem": pais,
        "eh_nacional": eh_nacional,
        "data_estreia": estreia,
        "eh_relancamento": 1 if detalhes.get("isReexhibition") else 0,
        "diretor": detalhes.get("director") or juntar_lista(detalhes.get("directors")),
        "elenco": detalhes.get("cast") or "",
        "cinemas_exibindo": detalhes.get("countIsPlaying"),
        "filme_cadastrado_em": detalhes.get("creationDate") or "",
        "id_ancine_filme": detalhes.get("ancineId") or "",
    }


def aplicar_detalhes_filme(cadastro: dict, id_filme: str, campos: dict, hoje: str):
    """Copia os detalhes do filme para as sessões dele.

    "cinemas_exibindo" só é atualizado em sessões de hoje em diante, para que cada sessão
    guarde o valor do próprio dia (o das sessões passadas fica congelado).
    """
    for registro in cadastro.values():
        if registro.get("id_filme") != id_filme:
            continue
        for campo, valor in campos.items():
            if campo == "cinemas_exibindo":
                if registro["data_sessao"] >= hoje:
                    registro[campo] = valor
            elif campo == "id_ancine_filme":
                if valor:
                    registro[campo] = valor
            else:
                registro[campo] = valor


# --------------------------------------------------------------------------
# Mapa de assentos
# --------------------------------------------------------------------------

def extrair_assentos_e_sala(mapa: dict, id_sala: str) -> tuple:
    """Linhas da tabela de assentos e informações da sala que vêm do mapa.

    A distância até a tela é calculada a partir da posição da tela no desenho do mapa,
    que pode ficar em cima ou embaixo.
    """
    tela = mapa.get("stage") or {}
    linha_tela = None
    centro_tela = None
    if tela.get("upperLeft") and tela.get("lowerRight"):
        linha_tela = tela["upperLeft"]["line"]
        centro_tela = (tela["upperLeft"]["column"] + tela["lowerRight"]["column"]) / 2

    assentos = {}
    for fileira in mapa["lines"]:
        for assento in fileira["seats"]:
            partes_rotulo = assento["label"].split()
            letra = partes_rotulo[0]
            numero = partes_rotulo[1] if len(partes_rotulo) > 1 else ""

            distancia_tela = None
            distancia_centro = None
            if linha_tela is not None:
                distancia_tela = abs(linha_tela - assento["line"])
                distancia_centro = round(abs(assento["column"] - centro_tela))

            assentos[assento["id"]] = {
                "id_assento": assento["id"],
                "id_sala": id_sala,
                "rotulo": assento["label"],
                "fileira": letra,
                "numero": numero,
                "linha_mapa": assento["line"],
                "coluna_mapa": assento["column"],
                "distancia_tela": distancia_tela,
                "distancia_centro": distancia_centro,
                "tipo_assento": TRADUCAO_TIPO_ASSENTO.get(assento["type"], assento["type"]),
                "descricao_tipo": assento.get("typeDescription"),
            }

    limites = mapa.get("bounds") or {}
    dados_sala = {
        "capacidade_mapa": len(assentos),
        "capacidade_declarada": mapa.get("totalSeats"),
        "quantidade_linhas_mapa": limites.get("lines"),
        "quantidade_colunas_mapa": limites.get("columns"),
        "linha_tela": linha_tela,
    }
    return assentos, dados_sala


def status_dos_assentos(mapa: dict) -> dict:
    """Dicionário {id_assento: status traduzido} de uma leitura."""
    status = {}
    for fileira in mapa["lines"]:
        for assento in fileira["seats"]:
            status[assento["id"]] = TRADUCAO_STATUS.get(assento["status"], assento["status"])
    return status


def montar_leitura(mapa: dict, id_sessao: str, momento: datetime, minutos_para_inicio: int, marco: str) -> dict:
    """Linha da tabela de leituras, com a contagem de assentos por status."""
    contagem = {"livre": 0, "reservado": 0, "ocupado": 0, "bloqueado": 0}
    for status in status_dos_assentos(mapa).values():
        if status in contagem:
            contagem[status] += 1
        else:
            # Status desconhecido: tratado como bloqueado (fora de venda).
            contagem["bloqueado"] += 1

    total = sum(contagem.values())
    vendaveis = total - contagem["bloqueado"]
    taxa = 0.0
    if vendaveis > 0:
        taxa = round(contagem["ocupado"] / vendaveis, 4)

    return {
        "id_leitura": f"{id_sessao}-{momento.strftime('%Y%m%d%H%M%S')}",
        "id_sessao": id_sessao,
        "momento_leitura": formatar_momento(momento),
        "minutos_para_inicio": minutos_para_inicio,
        "marco_antecedencia": marco,
        "assentos_ocupados": contagem["ocupado"],
        "assentos_reservados": contagem["reservado"],
        "assentos_livres": contagem["livre"],
        "assentos_bloqueados": contagem["bloqueado"],
        "assentos_total": total,
        "carrinhos_ativos": mapa.get("activeReservations"),
        "taxa_ocupacao": taxa,
        "mapa_criado_em": mapa.get("created"),
    }


def comparar_leituras(status_anterior: dict, status_atual: dict, leitura: dict) -> list:
    """Linhas da tabela de mudanças de assento entre duas leituras.

    Na primeira leitura da sessão (status_anterior vazio), registra como "situacao_inicial"
    os assentos que já estavam ocupados ou reservados.
    """
    mudancas = []
    primeira_leitura = len(status_anterior) == 0

    for id_assento, status in status_atual.items():
        if primeira_leitura:
            if status in ("ocupado", "reservado"):
                antes = "inicio_coleta"
                evento = "situacao_inicial"
            else:
                continue
        else:
            antes = status_anterior.get(id_assento, "inicio_coleta")
            if status == antes:
                continue
            if status == "ocupado":
                evento = "venda"
            elif status == "reservado":
                evento = "reserva"
            elif antes == "reservado" and status == "livre":
                evento = "desistencia"
            elif antes == "ocupado" and status == "livre":
                # Ingresso já vendido que voltou a ficar disponível: cancelamento, estorno ou troca de lugar.
                evento = "cancelamento"
            else:
                evento = "outro"

        mudancas.append({
            "id_sessao": leitura["id_sessao"],
            "id_assento": id_assento,
            "id_leitura": leitura["id_leitura"],
            "momento_leitura": leitura["momento_leitura"],
            "minutos_para_inicio": leitura["minutos_para_inicio"],
            "status_anterior": antes,
            "status_novo": status,
            "tipo_evento": evento,
        })
    return mudancas


def mesma_compra(assento_anterior: dict, assento_atual: dict) -> bool:
    """Indica se dois assentos vendidos no mesmo intervalo parecem ser da mesma compra.

    Regra: mesma fileira do mapa e lado a lado. O espaço entre dois pares de poltronas
    (um 'Par direito' seguido de um 'Par esquerdo') também é aceito; corredores não.
    """
    if assento_anterior["linha_mapa"] != assento_atual["linha_mapa"]:
        return False

    distancia = int(assento_atual["coluna_mapa"]) - int(assento_anterior["coluna_mapa"])
    if distancia == 1:
        return True

    entre_pares = (
        assento_anterior["tipo_assento"] == "Par direito"
        and assento_atual["tipo_assento"] == "Par esquerdo"
    )
    return distancia == 2 and entre_pares


def identificar_compras(mudancas: list, cadastro_assentos: dict) -> list:
    """Agrupa as vendas de uma leitura em compras prováveis (linhas da tabela de compras).

    A evidência é "carrinho" quando todos os assentos do grupo estavam reservados na leitura
    anterior (o que indica um mesmo carrinho) e "vizinhanca" nos demais casos.
    """
    vendas = []
    for mudanca in mudancas:
        if mudanca["tipo_evento"] != "venda":
            continue
        assento = cadastro_assentos.get(mudanca["id_assento"])
        if assento is None:
            continue
        vendas.append({
            "linha_mapa": int(assento["linha_mapa"]),
            "coluna_mapa": int(assento["coluna_mapa"]),
            "tipo_assento": assento["tipo_assento"],
            "rotulo": assento["rotulo"],
            "fileira": assento["fileira"],
            "estava_reservado": mudanca["status_anterior"] == "reservado",
            "mudanca": mudanca,
        })

    vendas.sort(key=lambda venda: (venda["linha_mapa"], venda["coluna_mapa"]))

    grupos = []
    for venda in vendas:
        if grupos and mesma_compra(grupos[-1][-1], venda):
            grupos[-1].append(venda)
        else:
            grupos.append([venda])

    compras = []
    for grupo in grupos:
        todos_reservados = True
        rotulos = []
        for venda in grupo:
            rotulos.append(venda["rotulo"])
            if not venda["estava_reservado"]:
                todos_reservados = False

        primeira = grupo[0]["mudanca"]
        compras.append({
            "id_sessao": primeira["id_sessao"],
            "id_leitura": primeira["id_leitura"],
            "momento_leitura": primeira["momento_leitura"],
            "minutos_para_inicio": primeira["minutos_para_inicio"],
            "quantidade_assentos": len(grupo),
            "fileira": grupo[0]["fileira"],
            "assentos": ", ".join(rotulos),
            "evidencia": "carrinho" if todos_reservados else "vizinhanca",
        })
    return compras
