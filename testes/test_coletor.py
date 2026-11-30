"""
Testes do coletor com respostas reais do site, salvas em testes/exemplos/.

Uso:
    python -m unittest discover -s testes -v
"""

import json
import unittest
from datetime import datetime
from pathlib import Path

from coletor import agenda, configuracao, executar, processamento

PASTA_EXEMPLOS = Path(__file__).resolve().parent / "exemplos"
FUSO = configuracao.FUSO_RIO


def ler_exemplo(nome: str):
    with open(PASTA_EXEMPLOS / nome, encoding="utf-8") as arquivo:
        return json.load(arquivo)


class TesteAgenda(unittest.TestCase):

    def test_marcos_com_nome_estao_na_agenda(self):
        minutos = agenda.minutos_planejados()
        for marco in [7 * 1440, 3 * 1440, 1440, 360, 60, 30, 5, 0, -5, -10]:
            self.assertIn(marco, minutos)

    def test_pausa_da_madrugada_retira_leituras_sem_nome(self):
        inicio = datetime(2026, 12, 2, 14, 0, tzinfo=FUSO)
        momentos = [momento for _, momento in agenda.leituras_planejadas(inicio)]
        # 24h antes (14:00 da véspera) é marco com nome; 03:00 do dia é leitura sem nome na pausa.
        self.assertIn(datetime(2026, 12, 1, 14, 0, tzinfo=FUSO), momentos)
        self.assertNotIn(datetime(2026, 12, 2, 3, 0, tzinfo=FUSO), momentos)

    def test_escolhe_a_leitura_mais_recente_e_registra_as_perdidas(self):
        inicio = datetime(2026, 12, 2, 14, 0, tzinfo=FUSO)
        vista_em = datetime(2026, 11, 30, 12, 0, tzinfo=FUSO)
        agora = datetime(2026, 12, 2, 13, 47, tzinfo=FUSO)
        # Já foi feita a leitura de 1h antes; as de 45 e 30 min venceram.
        escolhida, perdidas = agenda.leitura_vencida(inicio, agora, [60], vista_em)
        self.assertEqual(escolhida, 15)
        self.assertNotIn(60, perdidas)
        self.assertIn(30, perdidas)

    def test_leituras_antes_de_a_sessao_aparecer_nao_contam_como_perdidas(self):
        inicio = datetime(2026, 12, 2, 14, 0, tzinfo=FUSO)
        vista_em = datetime(2026, 12, 2, 10, 0, tzinfo=FUSO)
        agora = datetime(2026, 12, 2, 10, 2, tzinfo=FUSO)
        escolhida, perdidas = agenda.leitura_vencida(inicio, agora, [], vista_em)
        self.assertEqual(escolhida, 240)
        self.assertEqual(perdidas, [])


    def test_depois_de_uma_leitura_so_volta_a_ler_no_proximo_horario_planejado(self):
        inicio = datetime(2026, 12, 2, 14, 0, tzinfo=FUSO)
        vista_em = datetime(2026, 12, 2, 10, 0, tzinfo=FUSO)

        primeira = datetime(2026, 12, 2, 10, 2, tzinfo=FUSO)
        escolhida, _ = agenda.leitura_vencida(inicio, primeira, [], vista_em)
        self.assertEqual(escolhida, 240)
        feitos = agenda.todas_as_vencidas(inicio, primeira)

        # 10:20: nada a fazer (a próxima leitura planejada é às 10:30, 3h30 antes).
        escolhida, _ = agenda.leitura_vencida(inicio, datetime(2026, 12, 2, 10, 20, tzinfo=FUSO), feitos, vista_em)
        self.assertIsNone(escolhida)

        # 10:31: lê a de 3h30 antes.
        escolhida, perdidas = agenda.leitura_vencida(inicio, datetime(2026, 12, 2, 10, 31, tzinfo=FUSO), feitos, vista_em)
        self.assertEqual(escolhida, 210)
        self.assertEqual(perdidas, [])

    def test_sessao_encerrada_30_minutos_apos_o_inicio(self):
        inicio = datetime(2026, 12, 2, 14, 0, tzinfo=FUSO)
        self.assertFalse(executar.sessao_encerrada(inicio, datetime(2026, 12, 2, 14, 25, tzinfo=FUSO)))
        self.assertTrue(executar.sessao_encerrada(inicio, datetime(2026, 12, 2, 14, 35, tzinfo=FUSO)))

    def test_leitura_atrasada_nao_recebe_nome_do_marco(self):
        self.assertEqual(agenda.nome_do_marco(0, -2), "inicio")
        self.assertEqual(agenda.nome_do_marco(0, -11), "intermediaria")
        self.assertEqual(agenda.nome_do_marco(1440, 1400), "24h")
        self.assertEqual(agenda.nome_do_marco(45, 44), "intermediaria")


class TesteProgramacao(unittest.TestCase):

    def test_extrai_sessoes_com_idioma_formato_e_preco(self):
        programacao = ler_exemplo("programacao.json")
        agora = datetime(2026, 11, 28, 12, 0, tzinfo=FUSO)
        sessoes = processamento.extrair_sessoes_da_programacao(programacao, "512", agora)
        self.assertEqual(len(sessoes), 21)

        primeira = sessoes[0]
        self.assertEqual(primeira["titulo"], "Jogos Vorazes: Amanhecer Na Colheita")
        self.assertEqual(primeira["idioma"], "Legendado")
        self.assertEqual(primeira["formato"], "2D")
        self.assertEqual(primeira["hora_inicio"], "13:10")
        self.assertEqual(primeira["dia_semana"], "sábado")
        self.assertEqual(primeira["generos"], "Ação, Aventura")
        self.assertAlmostEqual(primeira["preco_inteira"], 59.27)
        self.assertTrue(primeira["url_trailer"].startswith("https://www.youtube.com/"))

    def test_sessao_que_some_da_programacao_e_marcada_como_removida(self):
        programacao = ler_exemplo("programacao.json")
        agora = datetime(2026, 11, 28, 12, 0, tzinfo=FUSO)
        sessoes = processamento.extrair_sessoes_da_programacao(programacao, "512", agora)
        cadastro, novas, _ = processamento.atualizar_cadastro_sessoes({}, sessoes, agora)
        self.assertEqual(novas, 21)

        # Nova programação sem a sessão das 21:20.
        sem_uma = []
        for sessao in sessoes:
            if sessao["hora_inicio"] != "21:20":
                sem_uma.append(sessao)
        cadastro, novas, removidas = processamento.atualizar_cadastro_sessoes(cadastro, sem_uma, agora)
        self.assertEqual(novas, 0)
        self.assertEqual(removidas, 1)


class TesteClima(unittest.TestCase):

    def test_extrai_apenas_as_horas_do_dia_pedido(self):
        dados = {
            "hourly": {
                "time": ["2026-11-28T23:00", "2026-11-29T00:00", "2026-11-29T01:00", "2026-11-30T00:00"],
                "temperature_2m": [23.0, 22.4, 22.3, 21.0],
                "apparent_temperature": [26.0, 25.3, 25.1, 24.0],
                "precipitation": [0.0, 4.7, 2.4, 0.0],
                "relative_humidity_2m": [90, 98, 98, 80],
            }
        }
        linhas = processamento.extrair_clima_do_dia(dados, "2026-11-29")
        self.assertEqual(len(linhas), 2)
        self.assertEqual(linhas[0]["data_hora"], "2026-11-29 00:00:00")
        self.assertEqual(linhas[0]["chuva_mm"], 4.7)


class TesteMapaDeAssentos(unittest.TestCase):

    def setUp(self):
        self.mapa_1 = ler_exemplo("mapa_leitura_1.json")
        self.mapa_2 = ler_exemplo("mapa_leitura_2.json")
        self.assentos, self.dados_sala = processamento.extrair_assentos_e_sala(self.mapa_1, "1220-Sala 13")

    def test_dados_da_sala(self):
        self.assertEqual(self.dados_sala["capacidade_mapa"], 363)
        self.assertEqual(self.dados_sala["capacidade_declarada"], 398)
        self.assertEqual(self.dados_sala["linha_tela"], 19)

    def test_contagem_da_leitura(self):
        momento = datetime(2026, 11, 29, 19, 50, 41, tzinfo=FUSO)
        leitura = processamento.montar_leitura(self.mapa_1, "87785266", momento, 49, "intermediaria")
        self.assertEqual(leitura["assentos_ocupados"], 74)
        self.assertEqual(leitura["assentos_bloqueados"], 5)
        self.assertEqual(leitura["assentos_total"], 363)
        self.assertEqual(leitura["id_leitura"], "87785266-20261129195041")

    def test_primeira_leitura_registra_situacao_inicial(self):
        momento = datetime(2026, 11, 29, 19, 50, 41, tzinfo=FUSO)
        leitura = processamento.montar_leitura(self.mapa_1, "87785266", momento, 49, "intermediaria")
        mudancas = processamento.comparar_leituras({}, processamento.status_dos_assentos(self.mapa_1), leitura)
        self.assertEqual(len(mudancas), 74)
        self.assertEqual(mudancas[0]["tipo_evento"], "situacao_inicial")

    def test_vendas_entre_leituras_e_grupo_de_quatro(self):
        momento = datetime(2026, 11, 29, 19, 55, 5, tzinfo=FUSO)
        leitura = processamento.montar_leitura(self.mapa_2, "87785266", momento, 45, "intermediaria")
        status_1 = processamento.status_dos_assentos(self.mapa_1)
        status_2 = processamento.status_dos_assentos(self.mapa_2)
        mudancas = processamento.comparar_leituras(status_1, status_2, leitura)

        vendas = []
        for mudanca in mudancas:
            if mudanca["tipo_evento"] == "venda":
                vendas.append(mudanca)
        self.assertEqual(len(vendas), 6)

        compras = processamento.identificar_compras(mudancas, self.assentos)
        tamanhos = sorted(compra["quantidade_assentos"] for compra in compras)
        self.assertEqual(tamanhos, [1, 1, 4])

        for compra in compras:
            if compra["quantidade_assentos"] == 4:
                self.assertEqual(compra["assentos"], "L 3, L 4, L 5, L 6")

    def test_classificacao_dos_eventos(self):
        momento = datetime(2026, 11, 30, 14, 0, tzinfo=FUSO)
        leitura = processamento.montar_leitura(self.mapa_2, "87785266", momento, 0, "inicio")
        antes = {"a": "livre", "b": "reservado", "c": "ocupado", "d": "livre"}
        depois = {"a": "ocupado", "b": "livre", "c": "livre", "d": "reservado"}
        eventos = {}
        for mudanca in processamento.comparar_leituras(antes, depois, leitura):
            eventos[mudanca["id_assento"]] = mudanca["tipo_evento"]
        self.assertEqual(eventos, {"a": "venda", "b": "desistencia", "c": "cancelamento", "d": "reserva"})

    def test_estado_compacto_ida_e_volta(self):
        status = processamento.status_dos_assentos(self.mapa_1)
        ordem = sorted(status.keys())
        texto = executar.compactar_status(status, ordem)
        self.assertEqual(len(texto), 363)
        self.assertEqual(executar.descompactar_status(texto, ordem), status)


if __name__ == "__main__":
    unittest.main()
