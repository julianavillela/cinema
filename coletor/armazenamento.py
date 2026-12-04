"""
Gravação dos dados em arquivos CSV e da memória do coletor em JSON.

Os dados ficam em arquivos de texto (CSV) para que possam ser guardados no GitHub
sem conflitos; o banco SQLite para análise é montado depois por "montar_banco.py".

- Cadastros (cinemas, salas, assentos, sessões): um arquivo por tabela, sempre com o estado atual.
- Eventos (leituras, mudanças, compras, trailers, log): um arquivo por tabela por dia, só acrescentando linhas.
"""

import csv
import json
from pathlib import Path

from coletor import configuracao

# Colunas de cada arquivo, na mesma ordem e com os mesmos nomes das tabelas do banco.
COLUNAS = {
    "cinemas": ["id_cinema", "nome_cinema", "rede", "bairro", "cidade", "uf", "latitude", "longitude"],
    "salas": [
        "id_sala", "id_cinema", "nome_sala", "nome_completo_sala", "tipo_sala", "capacidade_mapa",
        "capacidade_declarada", "capacidade_ancine", "registro_ancine", "quantidade_linhas_mapa",
        "quantidade_colunas_mapa", "linha_tela",
    ],
    "assentos": [
        "id_assento", "id_sala", "rotulo", "fileira", "numero", "linha_mapa", "coluna_mapa",
        "distancia_tela", "distancia_centro", "tipo_assento", "descricao_tipo",
    ],
    "sessoes": [
        "id_sessao", "id_sala", "id_setor", "data_sessao", "data_cinematografica", "hora_inicio",
        "data_hora_inicio", "dia_semana", "id_filme", "chave_filme", "tipo_conteudo", "titulo", "titulo_original",
        "generos", "classificacao_indicativa", "descritores_classificacao", "duracao_minutos",
        "distribuidora", "pais_origem", "eh_nacional", "data_estreia", "ano_lancamento",
        "eh_relancamento", "diretor", "elenco", "url_trailer", "cinemas_exibindo",
        "filme_cadastrado_em", "id_ancine_filme", "idioma", "formato", "tipos_sessao", "tags",
        "acessibilidade", "preco_inteira", "preco_inteira_ultimo", "em_pre_venda",
        "sessao_habilitada", "mensagem_bloqueio", "vista_pela_primeira_vez",
        "vista_pela_ultima_vez", "removida_da_programacao", "cancelada_no_dia", "cancelada_em",
    ],
    "leituras": [
        "id_leitura", "id_sessao", "momento_leitura", "minutos_para_inicio", "marco_antecedencia",
        "assentos_ocupados", "assentos_reservados", "assentos_livres", "assentos_bloqueados",
        "assentos_total", "carrinhos_ativos", "taxa_ocupacao", "mapa_criado_em",
    ],
    "mudancas_assento": [
        "id_sessao", "id_assento", "id_leitura", "momento_leitura", "minutos_para_inicio",
        "status_anterior", "status_novo", "tipo_evento",
    ],
    "compras": [
        "id_sessao", "id_leitura", "momento_leitura", "minutos_para_inicio",
        "quantidade_assentos", "fileira", "assentos", "evidencia",
    ],
    "trailer_diario": ["data", "id_filme", "titulo", "id_video", "visualizacoes", "curtidas", "comentarios"],
    "clima_hora": ["data_hora", "temperatura_c", "sensacao_termica_c", "chuva_mm", "umidade_pct"],
    "log_coleta": ["momento", "etapa", "sucesso", "mensagem"],
}

# Chave usada para atualizar os cadastros (uma linha por chave).
CHAVE_DO_CADASTRO = {
    "cinemas": "id_cinema",
    "salas": "id_sala",
    "assentos": "id_assento",
    "sessoes": "id_sessao",
}


# --------------------------------------------------------------------------
# Cadastros
# --------------------------------------------------------------------------

def caminho_cadastro(tabela: str) -> Path:
    return configuracao.PASTA_CADASTROS / f"{tabela}.csv"


def ler_cadastro(tabela: str) -> dict:
    """Lê um cadastro e devolve {chave: linha}, onde cada linha é um dicionário."""
    caminho = caminho_cadastro(tabela)
    registros = {}
    if not caminho.exists():
        return registros

    coluna_chave = CHAVE_DO_CADASTRO[tabela]
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        for linha in csv.DictReader(arquivo):
            registros[linha[coluna_chave]] = linha
    return registros


def gravar_cadastro(tabela: str, registros: dict):
    """Regrava o cadastro inteiro, ordenado pela chave, para facilitar a comparação entre versões."""
    caminho = caminho_cadastro(tabela)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with open(caminho, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS[tabela], extrasaction="ignore")
        escritor.writeheader()
        for chave in sorted(registros.keys()):
            escritor.writerow(registros[chave])


# --------------------------------------------------------------------------
# Eventos
# --------------------------------------------------------------------------

def acrescentar_eventos(tabela: str, data: str, linhas: list):
    """Acrescenta linhas ao arquivo do dia, ex.: dados/eventos/2026-12/2026-12-01_leituras.csv."""
    if not linhas:
        return

    mes = data[:7]
    caminho = configuracao.PASTA_EVENTOS / mes / f"{data}_{tabela}.csv"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    arquivo_novo = not caminho.exists()

    with open(caminho, "a", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS[tabela], extrasaction="ignore")
        if arquivo_novo:
            escritor.writeheader()
        for linha in linhas:
            escritor.writerow(linha)


def ler_eventos_do_dia(tabela: str, data: str) -> list:
    """Lê todas as linhas de um arquivo diário de eventos (lista vazia se não existir)."""
    caminho = configuracao.PASTA_EVENTOS / data[:7] / f"{data}_{tabela}.csv"
    if not caminho.exists():
        return []
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


# --------------------------------------------------------------------------
# Memória do coletor
# --------------------------------------------------------------------------

def ler_estado(nome: str) -> dict:
    """Lê um arquivo de estado (dicionário vazio se ainda não existir)."""
    caminho = configuracao.PASTA_ESTADO / f"{nome}.json"
    if not caminho.exists():
        return {}
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)


def gravar_estado_resumo(data: str, resumo: dict):
    """Grava o resumo de cobertura de um dia, ex.: dados/resumos/2026-12-01.json."""
    caminho = configuracao.PASTA_RESUMOS / f"{data}.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(resumo, arquivo, ensure_ascii=False, indent=2)


def gravar_estado(nome: str, conteudo: dict):
    """Grava um arquivo de estado com uma chave por linha, o que deixa as diferenças entre versões pequenas."""
    caminho = configuracao.PASTA_ESTADO / f"{nome}.json"
    caminho.parent.mkdir(parents=True, exist_ok=True)

    linhas = []
    for chave in sorted(conteudo.keys()):
        valor = json.dumps(conteudo[chave], ensure_ascii=False, separators=(",", ":"))
        linhas.append(f"{json.dumps(chave)}:{valor}")

    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write("{\n" + ",\n".join(linhas) + "\n}\n")
