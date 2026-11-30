# Coletor de vendas de sessões de cinema (v2)

Coleta automaticamente, a cada 5 minutos, a programação e os mapas de assentos de um
cinema no Ingresso.com (padrão: **UCI New York City Center**, BarraShopping) e guarda
os dados prontos para análise em SQL.

## Como funciona

```
cron-job.org (a cada 5 min) ──► GitHub Actions ──► coletor ──► arquivos em dados/ (no próprio repositório)
                                                                       │
                                     no seu computador:  python -m coletor.montar_banco
                                                                       ▼
                                                           ocupacao_cinema.db (SQLite)
```

Em cada execução, o coletor:

1. Atualiza a programação a cada 6 horas: sessões novas, preços, sessões canceladas.
2. Atualiza os detalhes dos filmes uma vez por dia: estreia, país, cinemas exibindo.
3. Registra as visualizações dos trailers no YouTube uma vez por dia, se houver chave.
4. Lê o mapa de assentos das sessões que estão na hora, segundo a agenda abaixo.
5. Grava tudo em `dados/` e, uma vez por dia, gera um resumo de cobertura em `dados/resumos/`.

### Agenda de leituras de cada sessão

| Quanto falta para a sessão | Frequência |
|---|---|
| 30 a 7 dias (pré-venda) | 1 vez por dia |
| 7 dias a 48h | a cada 6h |
| 48h a 24h | a cada 3h |
| 24h a 6h | a cada 1h |
| 6h a 2h | a cada 30 min |
| 2h a 30 min | a cada 15 min |
| Últimos 30 min | a cada 5 min |
| 15 min após o início | 1 leitura |

Entre 1h e 7h da manhã, as leituras intermediárias são puladas. Os marcos com nome
(7d, 3d, 48h, 24h, 6h, 3h, 2h, 1h, 30min, 15min, 5min, início) nunca são pulados.
São cerca de 2.400 leituras por dia no UCI, com no mínimo 3 segundos entre requisições.

## Configuração (uma vez só)

### 1. Colocar o código no ramo principal

O GitHub só executa agendamentos que estão no ramo principal (`main`). Junte este ramo ao `main`.

### 2. Minutos do GitHub Actions (já resolvido: este repositório é público)

São cerca de 300 execuções por dia, de 1 a 2 minutos cada. Em **repositório público**, isso é
gratuito. Em repositório privado, ultrapassa a cota gratuita mensal. Nesse caso, torne o
repositório público ou rode o coletor em outra máquina.

### 3. Chave do YouTube (opcional)

1. Acesse https://console.cloud.google.com/ e crie um projeto (ex.: "tcc-cinema").
2. Em "APIs e serviços" → "Biblioteca", ative a **YouTube Data API v3**.
3. Em "APIs e serviços" → "Credenciais", clique em "Criar credenciais" → "Chave de API".
4. No GitHub: Settings → Secrets and variables → Actions → New repository secret,
   com o nome `YOUTUBE_API_KEY` e a chave como valor.

Sem a chave, o coletor funciona normalmente e só pula os trailers.

### 4. Chave do GitHub para o cron-job.org

1. No GitHub: foto do perfil → Settings → Developer settings → Personal access tokens →
   **Fine-grained tokens** → Generate new token.
2. Em "Repository access", escolha **Only select repositories** e marque só este repositório.
3. Em "Permissions" → "Repository permissions", dê **Actions: Read and write**. Nada mais.
4. Copie o token gerado.

### 5. Agendamento no cron-job.org

Crie uma conta gratuita em https://cron-job.org e um novo "cronjob":

- **URL:** `https://api.github.com/repos/julianavillela/cinema/actions/workflows/coletor.yml/dispatches`
- **Agendamento:** a cada 5 minutos
- Em "Advanced":
  - **Request method:** `POST`
  - **Headers:**
    - `Authorization: Bearer <seu token>`
    - `Accept: application/vnd.github+json`
    - `X-GitHub-Api-Version: 2022-11-28`
  - **Request body:** `{"ref":"main"}`
- Ative as notificações de falha por e-mail.

A resposta esperada é **204** (sucesso sem conteúdo). As execuções aparecem na aba "Actions" do repositório.

## Montar o banco para análise

No seu computador, com Python instalado:

```bash
git pull                              # baixa os dados mais recentes
python -m coletor.montar_banco        # gera ocupacao_cinema.db
```

Abra `ocupacao_cinema.db` em um programa como o **DB Browser for SQLite** ou o **DBeaver**.

As três visões prontas, que dispensam junções:

| Visão | Uma linha por | Uso |
|---|---|---|
| `vw_resumo_sessao` | sessão | previsão, comparação entre sessões (curva em colunas: `vendidos_24h`, `vendidos_1h`...) |
| `vw_curva_vendas` | leitura | gráficos de ocupação ao longo do tempo |
| `vw_compras_detalhadas` | compra provável | tamanho dos grupos |

A descrição de cada coluna está em `esquema_banco.sql`.

## Acompanhamento

- **`dados/resumos/AAAA-MM-DD.json`:** cobertura de cada dia, ou seja, quantas sessões tiveram leitura perto do início.
  Se a cobertura ficar abaixo de 90%, a execução termina com erro e o GitHub avisa por e-mail.
- **`tb_log_coleta`:** tudo o que o coletor fez, incluindo falhas e leituras perdidas.
- Sugestão: conferir o resumo uma vez por semana.

## Estrutura dos arquivos

```
coletor/
  configuracao.py    parâmetros (cinema, agenda, intervalos)
  acesso_site.py     requisições ao Ingresso.com e ao YouTube
  agenda.py          quando ler cada sessão
  processamento.py   conversão das respostas em linhas das tabelas
  armazenamento.py   gravação em CSV e memória do coletor
  executar.py        execução a cada 5 minutos
  montar_banco.py    gera o banco SQLite a partir dos CSV
  esquema_banco.sql  tabelas e visões do banco
dados/
  cadastros/         cinemas, salas, assentos e sessões (estado atual)
  eventos/AAAA-MM/   leituras, mudanças, compras, trailers e log (um arquivo por dia)
  estado/            memória do coletor entre execuções
  resumos/           cobertura diária
testes/              testes com respostas reais do site
```

## Testes

```bash
python -m unittest discover -s testes -t .
```
