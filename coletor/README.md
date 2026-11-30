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
3. Uma vez por dia, registra as visualizações dos trailers no YouTube (se houver chave) e o clima
   de hora em hora do dia anterior (temperatura, sensação térmica, chuva e umidade) na localização do cinema.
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
| 5 e 10 min após o início | 2 leituras |

Entre 1h e 7h da manhã, as leituras intermediárias são puladas. Os marcos com nome
(7d, 3d, 48h, 24h, 6h, 3h, 2h, 1h, 30min, 15min, 5min, início) nunca são pulados.
São cerca de 2.400 leituras por dia no UCI, com no mínimo 3 segundos entre requisições.

## Configuração (uma vez só)

O código já está no ramo principal (`main`) e o repositório é público, então o GitHub Actions
é gratuito e o agendamento de reserva (a cada 30 minutos) já funciona sozinho. Falta ligar o
"despertador" de 5 em 5 minutos e, se quiser, a chave do YouTube. O clima não precisa de configuração.

> Os nomes dos botões podem variar um pouco conforme a versão dos sites.

### Parte 1 — Criar a chave do GitHub (token) para o cron-job.org

O token é uma senha restrita: ela só permite ao cron-job.org mandar o GitHub rodar o coletor.

1. Entre no GitHub e clique na sua **foto** (canto superior direito) → **Settings**.
2. No menu da esquerda, lá embaixo, clique em **Developer settings**.
3. Clique em **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
4. Preencha:
   - **Token name:** `cron-job coletor cinema`
   - **Expiration:** escolha uma data depois do fim do TCC (ex.: daqui a 1 ano).
   - **Repository access:** marque **Only select repositories** e escolha **cinema**.
   - **Permissions** → **Repository permissions** → **Actions:** escolha **Read and write**.
     Não mude mais nada (a permissão "Metadata: Read-only" aparece sozinha; é normal).
5. Clique em **Generate token** e **copie o token** (começa com `github_pat_`).
   Ele só aparece uma vez. Guarde-o num lugar seguro e **não publique em lugar nenhum**.

### Parte 2 — Criar o agendamento no cron-job.org

Pode usar a mesma conta que você já tem: o cron-job.org não limita o número de agendamentos
por conta (pede apenas uso razoável), e cada agendamento funciona de forma independente.

1. Entre em https://console.cron-job.org e clique em **Create cronjob**.
2. Aba **Common** (ou "Comum"):
   - **Title:** `Coletor cinema`
   - **URL:** `https://api.github.com/repos/julianavillela/cinema/actions/workflows/coletor.yml/dispatches`
   - **Execution schedule:** **Every 5 minutes**.
3. Aba **Advanced** (ou "Avançado"):
   - **Request method:** `POST`
   - **Headers** — adicione 4 linhas (nome → valor):
     - `Authorization` → `Bearer SEU_TOKEN_AQUI` (a palavra Bearer, um espaço e o token)
     - `Accept` → `application/vnd.github+json`
     - `X-GitHub-Api-Version` → `2022-11-28`
     - `Content-Type` → `application/json`
   - **Request body:** `{"ref":"main"}`
4. Aba **Notifications:** marque para receber e-mail **quando a execução falhar**.
5. Clique em **Test run** (se disponível). A resposta esperada é **204** (significa "deu certo, sem conteúdo").
6. Clique em **Create** / **Save**.

Para conferir: no GitHub, abra o repositório **cinema** → aba **Actions**. Devem aparecer
execuções "Coletor de vendas" a cada 5 minutos, com um círculo verde quando dão certo.

Se aparecer **401** ou **403**, o token está errado ou sem a permissão "Actions: Read and write".
Se aparecer **404**, confira a URL (nome do usuário, do repositório e do arquivo `coletor.yml`).

### Parte 3 — Chave do YouTube (opcional)

1. Entre em https://console.cloud.google.com com sua conta Google e aceite os termos, se pedir.
2. No topo, clique no seletor de projetos → **Novo projeto** → nome `tcc-cinema` → **Criar**.
   Confira se o projeto novo está selecionado no topo.
3. Menu (☰) → **APIs e serviços** → **Biblioteca** → busque **YouTube Data API v3** → **Ativar**.
4. Menu (☰) → **APIs e serviços** → **Credenciais** → **Criar credenciais** → **Chave de API**.
   Copie a chave (uma sequência longa de letras e números).
5. Recomendado: clique na chave criada → **Restrições de API** → **Restringir chave** →
   marque só **YouTube Data API v3** → **Salvar**. Assim a chave só serve para isso.
6. No GitHub: repositório **cinema** → **Settings** → **Secrets and variables** → **Actions** →
   **New repository secret**:
   - **Name:** `YOUTUBE_API_KEY`
   - **Secret:** cole a chave → **Add secret**.

Não é preciso cartão de crédito: a cota gratuita é de 10.000 unidades por dia e o coletor usa
poucas (cada consulta de até 50 trailers custa 1 unidade). Sem a chave, o coletor funciona
normalmente e só pula os trailers.

### Clima (automático)

O coletor busca, uma vez por dia, o clima de hora em hora do dia anterior na localização do
cinema informada pelo Ingresso.com (para o UCI New York City Center: Av. das Américas, Barra da Tijuca).
A fonte é a **Open-Meteo**, gratuita e sem chave. Os dados vêm de um modelo meteorológico em grade
de alguns quilômetros, não de um pluviômetro: para chuva, que varia muito entre bairros, é uma
aproximação. Se precisar de mais precisão, a estação **Barra/Riocentro** do Sistema Alerta Rio
pode ser usada depois como complemento.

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
  acesso_site.py     requisições ao Ingresso.com, ao YouTube e à Open-Meteo (clima)
  agenda.py          quando ler cada sessão
  processamento.py   conversão das respostas em linhas das tabelas
  armazenamento.py   gravação em CSV e memória do coletor
  executar.py        execução a cada 5 minutos
  montar_banco.py    gera o banco SQLite a partir dos CSV
  esquema_banco.sql  tabelas e visões do banco
dados/
  cadastros/         cinemas, salas, assentos e sessões (estado atual)
  eventos/AAAA-MM/   leituras, mudanças, compras, trailers, clima e log (um arquivo por dia)
  estado/            memória do coletor entre execuções
  resumos/           cobertura diária
testes/              testes com respostas reais do site
```

## Testes

```bash
python -m unittest discover -s testes -t .
```
