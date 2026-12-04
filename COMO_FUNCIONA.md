# Como funciona o coletor — explicação para iniciantes

Este guia explica, sem pressa e com exemplos, o que o coletor faz, onde os dados ficam
e o que você precisa fazer (e quando). Não é preciso saber programar para entender.

---

## 1. A ideia em uma frase

> A cada 5 minutos, um programa olha o site do Ingresso.com, vê quantos lugares já foram
> vendidos nas sessões do UCI do BarraShopping e anota tudo em planilhas guardadas no GitHub.

Depois, quando você quiser analisar, junta essas planilhas num banco de dados e usa SQL.

---

## 2. Uma comparação para entender

Imagine que você contratou um **estagiário muito organizado** para acompanhar as vendas do cinema.

- Ele **não fica no cinema o dia todo**. Um **despertador** o acorda a cada 5 minutos.
- Ao acordar, ele **abre o caderno** para lembrar o que já fez.
- Olha a **agenda** para saber quais sessões precisa conferir agora.
- Para cada uma, tira uma **"foto" da sala** (o mapa de assentos) e compara com a foto anterior,
  para ver quais lugares foram vendidos desde a última vez.
- **Anota tudo nas planilhas**, atualiza o caderno e **volta a dormir**.

No coletor, cada parte dessa história tem um nome:

| Na história | No coletor |
|---|---|
| O despertador | **cron-job.org** (avisa a cada 5 minutos) |
| O lugar onde o estagiário trabalha | **GitHub Actions** (um computador do GitHub que liga, faz o trabalho e desliga) |
| O estagiário | **O programa em Python** (pasta `coletor/`) |
| O caderno de memória | Pasta `dados/estado/` |
| As planilhas | Pasta `dados/` (arquivos `.csv`, que abrem até no Excel) |
| A foto da sala | O **mapa de assentos** de cada sessão no site |

---

## 3. Palavras que aparecem bastante

| Palavra | O que significa |
|---|---|
| **API** | O "balcão de informações" do site: em vez de abrir a página bonita, o programa pede os dados direto, já organizados. |
| **JSON** | O formato em que o site entrega os dados (texto organizado em campos, tipo `"preco": 59.27`). |
| **CSV** | Uma planilha em formato de texto. Abre no Excel ou no Google Sheets. |
| **SQLite / banco de dados** | Um arquivo único (`.db`) com várias tabelas, onde você faz consultas em SQL. |
| **Visão (view)** | Uma consulta SQL já pronta, que funciona como uma tabela. Ex.: `vw_resumo_sessao`. |
| **GitHub** | O site onde ficam o código e os dados do projeto (o repositório `cinema`). |
| **GitHub Actions** | Um serviço do GitHub que roda programas automaticamente, nos computadores deles. |
| **Commit** | Um "salvamento" no GitHub, com data e hora. O coletor faz um a cada execução. |
| **Leitura** | Cada vez que o coletor tira a "foto" de uma sessão. |
| **Marco** | Uma leitura em um momento combinado, como "24 horas antes" ou "1 hora antes". |

---

## 4. O que acontece a cada 5 minutos, passo a passo

### Passo 1 — O despertador toca
O **cron-job.org** avisa o GitHub: "pode rodar o coletor". O GitHub liga um computador,
coloca o programa nele e começa. Leva 1 a 2 minutos no total.

> Se o cron-job.org falhar, o próprio GitHub roda o coletor a cada 30 minutos, de reserva.

### Passo 2 — Abrir o caderno
O programa lê a pasta `dados/estado/` para lembrar:
- quando foi a última vez que olhou a programação;
- quais sessões está acompanhando e quais leituras já fez de cada uma;
- como estava cada assento na última foto de cada sessão.

### Passo 3 — Ver a programação (só a cada 6 horas)
Se faz 6 horas ou mais desde a última vez, o programa olha a **programação completa** do cinema
(todas as datas à venda, inclusive pré-vendas). Para cada sessão anota: filme, sala, data, hora,
dublado ou legendado, formato (2D, IMAX, 4DX...), preço, gênero, classificação etc.

Depois compara com o que já conhecia:
- **Sessão nova?** Entra na lista, com a data e hora em que apareceu.
- **Sessão que já existia?** Atualiza o preço e a data em que foi vista pela última vez.
- **Sessão que sumiu antes de começar?** Marca como **removida** (provável cancelamento).

### Passo 4 — Detalhes dos filmes (uma vez por dia)
Para cada filme em cartaz, busca informações extras: **data de estreia**, **país de origem**,
se é **relançamento**, diretor, elenco e **em quantos cinemas está passando**.

### Passo 5 — Trailers e clima (uma vez por dia)
- **Trailers (se houver chave do YouTube):** anota quantas **visualizações, curtidas e comentários**
  cada trailer tem naquele dia.
- **Clima:** anota, para cada hora do dia anterior, a **temperatura**, a **sensação térmica**, a **chuva**
  e a **umidade** na localização do cinema (Barra da Tijuca). A fonte é a Open-Meteo, gratuita.
  Na tabela de sessões aparecem prontas a temperatura e a chuva da hora da sessão e a chuva
  das 3 horas anteriores.

### Passo 6 — Tirar as fotos das sessões (a parte principal)
O programa passa pelas sessões, **da mais próxima para a mais distante**, e pergunta à agenda:
"está na hora de tirar foto desta?". Veja a agenda na seção 5.

Quando está na hora:

1. **Tira a foto**: baixa o mapa de assentos da sessão.
2. **Conta**: quantos lugares ocupados, reservados (no carrinho de alguém), livres e bloqueados.
3. **Compara com a foto anterior** e anota cada lugar que mudou:
   - estava livre e agora está ocupado → **venda**;
   - estava livre e agora está reservado → **alguém abriu um carrinho**;
   - estava reservado e voltou a ficar livre → **desistência**;
   - estava ocupado e voltou a ficar livre → **cancelamento** (ingresso cancelado, estornado ou troca de lugar).
4. **Descobre quem comprou junto**: lugares vendidos no mesmo intervalo, na mesma fileira e lado a lado
   provavelmente foram uma compra só (um casal, uma família...).
5. **Guarda no caderno** como a sala estava, para comparar na próxima vez.

> **Na primeira foto de uma sessão** não existe "foto anterior". Então o programa anota quem já estava
> sentado como **situação inicial**. Assim dá para saber a história completa da sessão.

> **Se o mapa sumir no próprio dia, antes do início**, a sessão provavelmente foi cancelada (por exemplo,
> por falta de público). O programa marca a sessão como **cancelada no dia**, anota a hora em que percebeu
> e para de acompanhá-la. Na tabela de sessões aparecem `cancelada_no_dia`, `cancelada_em` e
> `minutos_antes_cancelamento`.

> **Depois que o filme começa**, o site tira o mapa do ar (entre 10 e 20 minutos após o início).
> Quando isso acontece, o programa entende que as vendas acabaram e para de acompanhar a sessão.

### Passo 7 — Anotar nas planilhas
Tudo o que foi coletado vai para arquivos `.csv` na pasta `dados/`:
- **cadastros** (cinemas, salas, assentos, sessões): sempre com a versão mais atual;
- **eventos** (leituras, mudanças de assentos, compras, trailers, log): um arquivo por dia,
  e o programa só **acrescenta** linhas, nunca apaga.

### Passo 8 — Conferir o dia anterior (uma vez por dia)
De madrugada, o programa faz um **resumo do dia anterior**: quantas sessões houve e quantas
tiveram foto perto do horário de início. Se menos de 90% tiveram, ele **termina com erro**
de propósito, e o **GitHub manda um e-mail** para você saber que algo não foi bem.

### Passo 9 — Salvar no GitHub e desligar
O GitHub salva a pasta `dados/` no repositório (um **commit**) e desliga o computador.
Daqui a 5 minutos, tudo recomeça.

---

## 5. A agenda: quando cada sessão é fotografada

Quanto mais perto do horário da sessão, mais fotos — porque é quando mais se vende.

| Quanto falta para a sessão começar | De quanto em quanto tempo |
|---|---|
| De 30 a 7 dias (pré-venda) | 1 vez por dia |
| De 7 dias a 48 horas | a cada 6 horas |
| De 48 a 24 horas | a cada 3 horas |
| De 24 a 6 horas | a cada 1 hora |
| De 6 a 2 horas | a cada 30 minutos |
| De 2 horas a 30 minutos | a cada 15 minutos |
| Últimos 30 minutos | a cada 5 minutos |
| 5 e 10 minutos depois do início | 2 fotos (para ver quem comprou atrasado) |

Três regras extras:

- **Madrugada (1h às 7h):** quase ninguém compra, então as fotos "comuns" desse horário são puladas.
  Os **marcos** (7 dias, 3 dias, 48h, 24h, 6h, 3h, 2h, 1h, 30 min, 15 min, 5 min, início) **nunca são pulados**.
- **Se o coletor falhar por um tempo**, ele não tenta tirar todas as fotos atrasadas de uma vez:
  tira só a mais recente e anota as outras como **perdidas** (isso aparece no log).
- **Nome da foto:** se a foto foi tirada perto de um marco, ela recebe o nome dele (ex.: `24h`).
  Se atrasou muito, recebe o nome `intermediaria`, para não confundir a análise.

### Exemplo: uma sessão de quarta-feira às 20:40

| Quando | O que acontece |
|---|---|
| Quarta da semana anterior | A sessão aparece na programação → primeira foto (situação inicial) |
| Nos dias seguintes | Fotos a cada 6 horas (sem as da madrugada) |
| Terça, 20:40 | Foto do marco **24h** |
| Quarta, 14:40 | Foto do marco **6h** |
| Quarta, 19:40 | Foto do marco **1h** |
| Quarta, 20:10 a 20:40 | Fotos de 5 em 5 minutos (marcos **30min**, **15min**, **5min**, **início**) |
| Quarta, 20:45 e 20:50 | Fotos **5 e 10 min depois do início** |
| Quarta, ~21:00 | O mapa sai do ar → a sessão é encerrada. Tudo fica guardado nas planilhas. |

São cerca de 60 a 70 fotos por sessão, e cerca de 2.400 por dia no UCI inteiro.

---

## 6. Preciso deixar o computador ligado?

**Não.** A coleta acontece inteira nos computadores do GitHub, com o seu desligado.

Você só usa o seu computador quando quiser **olhar os dados** — pode ser uma vez por semana
ou só no fim do período. Os dados ficam guardados no GitHub esperando por você.

---

## 7. Como olhar os dados

### Opção fácil: pelo próprio site do GitHub
Entre no repositório `cinema` → pasta `dados/` → clique em qualquer arquivo `.csv`.
O GitHub mostra como tabela. Dá para baixar e abrir no Excel.

### Opção completa: o banco de dados para usar SQL
Faça isso no seu computador quando quiser analisar (precisa do Git e do Python instalados):

```bash
git pull                          # 1. baixa do GitHub os dados mais recentes
python -m coletor.montar_banco    # 2. junta todas as planilhas em um banco: ocupacao_cinema.db
```

Depois abra o arquivo `ocupacao_cinema.db` num programa como o **DB Browser for SQLite**
(gratuito) e use SQL. Comece pelas três visões prontas, que já juntam tudo e dispensam JOIN:

| Visão | Uma linha por | Para que serve |
|---|---|---|
| `vw_resumo_sessao` | sessão | Quase tudo: previsão de demanda, comparar sessões, filmes, horários |
| `vw_curva_vendas` | foto (leitura) | Gráficos de como a sala foi enchendo |
| `vw_compras_detalhadas` | compra | Tamanho dos grupos (sozinho, casal, família) |

Exemplo de consulta:

```sql
-- Ocupação média no início da sessão, por dia da semana.
SELECT
    dia_semana,
    ROUND(AVG(1.0 * vendidos_inicio / capacidade_mapa), 3) AS ocupacao_media
FROM vw_resumo_sessao
WHERE vendidos_inicio IS NOT NULL
GROUP BY dia_semana;
```

---

## 8. O que você precisa fazer — e quando

| Quando | O quê |
|---|---|
| **Uma vez só, no começo** | Configurar o cron-job.org e (se quiser) a chave do YouTube — passo a passo em `coletor/README.md`. O clima não precisa de configuração. |
| **Uma vez por semana (5 minutos)** | Abrir `dados/resumos/` no GitHub e ver se a cobertura está perto de 100% |
| **Se chegar e-mail de erro do GitHub** | Abrir a aba "Actions" do repositório e ver a mensagem (ou pedir ajuda) |
| **Quando quiser analisar** | `git pull` + `python -m coletor.montar_banco` e usar SQL |

---

## 9. Perguntas frequentes

**E se o site do Ingresso.com mudar?**
O coletor vai começar a falhar, a cobertura vai cair e você recebe o e-mail do GitHub.
Os dados já coletados continuam guardados; só é preciso ajustar o código.

**O coletor pode atrapalhar o cinema ou o site?**
Não. Ele só **olha** os mapas (não abre carrinho, não reserva lugar) e espera pelo menos
3 segundos entre um pedido e outro. São cerca de 2.400 consultas por dia, menos do que
alguns usuários navegando no site.

**Os dados ficam públicos?**
Sim, porque o repositório é público (isso é o que torna o GitHub Actions gratuito).
São só contagens de assentos e informações da programação — nenhum dado de quem comprou.

**Como pauso a coleta?**
No GitHub: aba "Actions" → "Coletor de vendas" → "Disable workflow". Para voltar, "Enable workflow".
Se estiver usando o cron-job.org, pause o agendamento lá também.

**Onde mudo o cinema, a agenda ou o horário da madrugada?**
No arquivo `coletor/configuracao.py`. Cada opção tem um comentário explicando.

---

## 10. Mapa dos arquivos

```
cinema/
├── COMO_FUNCIONA.md          ← este guia
├── RELATORIO_VIABILIDADE.md  ← estudo de viabilidade (Ingresso.com e ANCINE)
├── coletor/                  ← o programa
│   ├── configuracao.py         parâmetros (cinema, agenda, horários)
│   ├── executar.py             o "roteiro" dos passos 1 a 9
│   ├── agenda.py               decide quando fotografar cada sessão
│   ├── acesso_site.py          conversa com o Ingresso.com, o YouTube e a Open-Meteo (clima)
│   ├── processamento.py        transforma as respostas do site em linhas de planilha
│   ├── armazenamento.py        grava e lê as planilhas e o caderno de memória
│   ├── montar_banco.py         gera o banco de dados para análise
│   ├── esquema_banco.sql       tabelas e visões do banco (com explicação de cada coluna)
│   └── README.md               passo a passo da configuração
├── dados/                    ← criado pelo coletor
│   ├── cadastros/              cinemas, salas, assentos, sessões
│   ├── eventos/                leituras, mudanças, compras, trailers, clima, log (um arquivo por dia)
│   ├── estado/                 caderno de memória do coletor (não precisa mexer)
│   └── resumos/                cobertura de cada dia
├── testes/                   ← testes automáticos do programa
└── prototipo/                ← primeira versão, usada no estudo de viabilidade
```
