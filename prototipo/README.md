# Protótipo: coletor de ocupação de salas (Ingresso.com)

Coleta, para um cinema e um dia, a quantidade de assentos ocupados de cada sessão
N minutos antes do início (padrão: 5) e grava em SQLite.

## Instalação

```bash
pip install -r requirements.txt
```

## Uso

```bash
# Lista as sessões de hoje, sem coletar assentos
python coletor_ocupacao.py --cinema kinoplex-tijuca --apenas-listar

# Coleta todas as sessões restantes do dia, 5 minutos antes de cada uma.
# O processo fica em execução até a última sessão.
python coletor_ocupacao.py --cinema kinoplex-tijuca

# Teste rápido: apenas as 2 próximas sessões, coletando imediatamente
# (um valor alto em --minutos-antes faz o horário de coleta já ter passado)
python coletor_ocupacao.py --cinema kinoplex-tijuca --limite-sessoes 2 --minutos-antes 120
```

O valor de `--cinema` é o trecho da URL do site:
`https://www.ingresso.com/cinema/`**`kinoplex-tijuca`**`?city=rio-de-janeiro`.

## Como funciona

1. `buscar_cinema`: converte o identificador da URL em id do cinema e da cidade.
2. `listar_sessoes_do_dia`: lê a programação do dia (filme, sala, horário, setor) e descarta
   sessões sem escolha de assento.
3. `executar_agenda`: percorre as sessões em ordem de horário e espera (`time.sleep`) até
   N minutos antes de cada uma. Sessões que já começaram são ignoradas.
4. `coletar_sessao`: baixa o mapa de assentos, conta os status com `contar_assentos` e grava
   com `salvar_coleta`.
5. `baixar_json`: toda requisição passa por ela, o que garante no mínimo 3 s entre requisições
   e interrompe a coleta da sessão diante de erros (403/429 não são repetidos).

## Tabela `coletas`

| Coluna | Descrição |
|---|---|
| `data`, `cinema`, `sala`, `filme`, `horario` | Identificação da sessão |
| `assentos_totais` | Assentos desenhados no mapa, incluindo os bloqueados |
| `assentos_ocupados` | Status `Occupied` (vendidos) |
| `momento_da_coleta` | Data e hora local da coleta |
| `assentos_reservados` | Status `Reserved` (carrinhos em andamento) |
| `assentos_livres` | Status `Available` |
| `assentos_bloqueados` | Status `PhysicalDistance` ou desconhecido (não vendáveis) |
| `capacidade_declarada` | Campo `totalSeats` da API, que difere do número de assentos desenhados |
| `id_sessao`, `tipo_sessao` | Id da sessão no Ingresso.com e tipo (ex.: Normal/Legendado) |

Consulta de exemplo, com a taxa de ocupação sobre a capacidade ofertada:

```sql
SELECT
    data,
    cinema,
    sala,
    filme,
    horario,
    assentos_ocupados,
    assentos_totais - assentos_bloqueados AS capacidade_ofertada,
    ROUND(100.0 * assentos_ocupados / (assentos_totais - assentos_bloqueados), 1) AS taxa_ocupacao_pct
FROM coletas
ORDER BY data, cinema, horario;
```

## Para rodar todos os dias

O script cobre um dia por execução. Para coletar diariamente, agende-o uma vez por dia
(por exemplo às 10h) com o `cron` (Linux/macOS) ou o Agendador de Tarefas (Windows), em uma
máquina que fique ligada até a última sessão.

Consulte `../RELATORIO_VIABILIDADE.md` antes de ampliar a coleta: termos de uso, limites de
volume e limitações dos dados.
