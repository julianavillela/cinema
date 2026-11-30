"""
Monta o banco SQLite para análise a partir dos arquivos CSV gerados pelo coletor.

Uso:
    python -m coletor.montar_banco                  # gera ocupacao_cinema.db na pasta atual
    python -m coletor.montar_banco meu_banco.db     # escolhe o nome do arquivo

O banco é recriado do zero a cada execução, com as tabelas (tb_) e as visões (vw_)
definidas em esquema_banco.sql.
"""

import csv
import sqlite3
import sys
from pathlib import Path

from coletor import configuracao

ARQUIVO_ESQUEMA = Path(__file__).resolve().parent / "esquema_banco.sql"

# Arquivo de origem (nome usado nos CSV) e tabela de destino no banco.
TABELAS_DE_CADASTRO = {
    "cinemas": "tb_cinemas",
    "salas": "tb_salas",
    "assentos": "tb_assentos",
    "sessoes": "tb_sessoes",
}
TABELAS_DE_EVENTOS = {
    "leituras": "tb_leituras",
    "mudancas_assento": "tb_mudancas_assento",
    "compras": "tb_compras",
    "trailer_diario": "tb_trailer_diario",
    "clima_hora": "tb_clima_hora",
    "log_coleta": "tb_log_coleta",
}


def colunas_da_tabela(conexao: sqlite3.Connection, tabela: str) -> list:
    """Nomes das colunas de uma tabela do banco."""
    colunas = []
    for linha in conexao.execute(f"PRAGMA table_info({tabela})"):
        colunas.append(linha[1])
    return colunas


def carregar_csv(conexao: sqlite3.Connection, caminho: Path, tabela: str) -> int:
    """Insere as linhas de um CSV na tabela, usando apenas as colunas que existem nos dois.

    Textos vazios viram NULL, para que contas como AVG ignorem valores ausentes.
    """
    colunas_banco = colunas_da_tabela(conexao, tabela)

    with open(caminho, encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        colunas = []
        for coluna in leitor.fieldnames or []:
            if coluna in colunas_banco:
                colunas.append(coluna)

        marcadores = ", ".join(["?"] * len(colunas))
        comando = f"INSERT OR REPLACE INTO {tabela} ({', '.join(colunas)}) VALUES ({marcadores})"

        quantidade = 0
        for linha in leitor:
            valores = []
            for coluna in colunas:
                valor = linha[coluna]
                if valor == "":
                    valor = None
                valores.append(valor)
            conexao.execute(comando, valores)
            quantidade += 1
    return quantidade


def principal():
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("ocupacao_cinema.db")
    if destino.exists():
        destino.unlink()

    conexao = sqlite3.connect(destino)
    conexao.executescript(ARQUIVO_ESQUEMA.read_text(encoding="utf-8"))

    for nome_arquivo, tabela in TABELAS_DE_CADASTRO.items():
        caminho = configuracao.PASTA_CADASTROS / f"{nome_arquivo}.csv"
        if caminho.exists():
            quantidade = carregar_csv(conexao, caminho, tabela)
            print(f"{tabela}: {quantidade} linhas")

    for nome_arquivo, tabela in TABELAS_DE_EVENTOS.items():
        quantidade = 0
        for caminho in sorted(configuracao.PASTA_EVENTOS.glob(f"*/*_{nome_arquivo}.csv")):
            quantidade += carregar_csv(conexao, caminho, tabela)
        print(f"{tabela}: {quantidade} linhas")

    # Os dados gravados antes de 30/11/2026 registravam "ocupado -> livre" como 'outro'.
    # A correção abaixo deixa todo o histórico com a classificação atual ('cancelamento').
    conexao.execute(
        """
        UPDATE tb_mudancas_assento
        SET tipo_evento = 'cancelamento'
        WHERE status_anterior = 'ocupado'
            AND status_novo = 'livre'
        """
    )

    conexao.commit()
    conexao.close()
    print(f"Banco gerado em {destino.resolve()}")


if __name__ == "__main__":
    principal()
