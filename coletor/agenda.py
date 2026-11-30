"""
Agenda de leituras do mapa de assentos.

Para cada sessão, a agenda é uma lista de "minutos antes do início" em que o mapa
deve ser lido: poucas leituras quando falta muito tempo e muitas perto do início.
"""

from datetime import datetime, timedelta

from coletor import configuracao


def minutos_planejados() -> list:
    """Lista, em ordem decrescente, os minutos antes do início em que há leitura planejada."""
    minutos = set()
    for faixa in configuracao.FAIXAS_DA_AGENDA:
        valor = faixa["de"]
        while valor >= faixa["ate"]:
            minutos.add(valor)
            valor -= faixa["passo"]

    # Leituras depois do início (valores negativos).
    for minutos_depois in configuracao.MINUTOS_APOS_INICIO:
        minutos.add(-minutos_depois)
    return sorted(minutos, reverse=True)


def nome_do_marco(minutos_planejados: int, minutos_reais: int) -> str:
    """Nome do marco (ex.: '24h') ou 'intermediaria'.

    A leitura só recebe o nome do marco se foi feita perto do horário planejado
    (até 3 minutos ou 10% da antecedência, o que for maior). Assim, uma leitura muito
    atrasada não distorce colunas como "vendidos_inicio" da visão de resumo.
    """
    nome = configuracao.MARCOS_COM_NOME.get(minutos_planejados)
    if nome is None:
        return "intermediaria"

    tolerancia = max(3, abs(minutos_planejados) * 0.10)
    if abs(minutos_reais - minutos_planejados) > tolerancia:
        return "intermediaria"
    return nome


def cai_na_pausa_da_madrugada(momento: datetime) -> bool:
    """Indica se o horário está na pausa da madrugada."""
    return configuracao.HORA_INICIO_PAUSA <= momento.hour < configuracao.HORA_FIM_PAUSA


def leituras_planejadas(inicio_sessao: datetime) -> list:
    """Lista de (minutos_antes, momento_planejado) de uma sessão, já sem as leituras da pausa da madrugada.

    Marcos com nome (7d, 24h, 1h...) nunca são retirados, para que as colunas da visão de resumo
    estejam sempre preenchidas.
    """
    planejadas = []
    for minutos_antes in minutos_planejados():
        momento = inicio_sessao - timedelta(minutes=minutos_antes)
        tem_nome = minutos_antes in configuracao.MARCOS_COM_NOME
        if cai_na_pausa_da_madrugada(momento) and not tem_nome:
            continue
        planejadas.append((minutos_antes, momento))
    return planejadas


def leitura_vencida(inicio_sessao: datetime, agora: datetime, minutos_ja_feitos: list, vista_em: datetime):
    """Decide se a sessão precisa de leitura agora.

    Parâmetros:
        inicio_sessao: horário de início da sessão.
        agora: momento atual.
        minutos_ja_feitos: leituras planejadas já realizadas ou já registradas como perdidas.
        vista_em: quando a sessão apareceu na programação pela primeira vez.

    Devolve (minutos_antes_escolhido, lista_de_minutos_perdidos):
    - minutos_antes_escolhido: a leitura planejada mais recente que já venceu e ainda não foi feita,
      ou None se não há leitura a fazer;
    - lista_de_minutos_perdidos: leituras mais antigas que também venceram e não foram feitas
      (por falha de alguma execução). Elas não são repetidas, apenas registradas.
      Leituras planejadas para antes de a sessão aparecer na programação não contam como perdidas.
    """
    vencidas = []
    for minutos_antes, momento in leituras_planejadas(inicio_sessao):
        if momento <= agora and minutos_antes not in minutos_ja_feitos:
            vencidas.append((minutos_antes, momento))

    if not vencidas:
        return None, []

    # A lista está em ordem decrescente de minutos; a última é a mais recente.
    escolhida = vencidas[-1][0]

    perdidas = []
    for minutos_antes, momento in vencidas[:-1]:
        if momento >= vista_em:
            perdidas.append(minutos_antes)

    return escolhida, perdidas


def todas_as_vencidas(inicio_sessao: datetime, agora: datetime) -> list:
    """Minutos de todas as leituras planejadas que já venceram (usado para marcar o que ficou para trás)."""
    resultado = []
    for minutos_antes, momento in leituras_planejadas(inicio_sessao):
        if momento <= agora:
            resultado.append(minutos_antes)
    return resultado
