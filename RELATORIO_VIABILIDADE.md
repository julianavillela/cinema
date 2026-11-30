# Estudo de viabilidade técnica: coleta de ocupação de salas no Ingresso.com

Data do estudo: 28/11/2026 · Cinema de teste: Kinoplex Tijuca (Rio de Janeiro)

## Veredito

**Viável com ressalvas.** A programação e o mapa de assentos de cada sessão podem ser
obtidos por meio de requisições HTTP simples que retornam JSON. Não é preciso login,
navegador nem JavaScript. O protótipo coletou sessões reais e gravou os resultados em SQLite.
As ressalvas não são técnicas. Elas tratam de termos de uso, do significado de alguns status
de assento e da cobertura das vendas físicas, e estão detalhadas abaixo.

---

## 1. Como o site obtém os dados

| Etapa | Requisição | Formato | Precisa de JS? |
|---|---|---|---|
| Dados do cinema (id, cidade, rede, salas) | `GET https://api-content.ingresso.com/v0/theaters/url-key/{chave}/partnership/home` | JSON | Não |
| Programação do dia (filmes, salas, horários, id da sessão, setor) | `GET https://api-content.ingresso.com/v0/sessions/city/{id_cidade}/theater/{id_cinema}/partnership/home/groupBy/sessionType?date=AAAA-MM-DD` | JSON | Não |
| Mapa de assentos de uma sessão | `GET https://api.ingresso.com/v1/sessions/{id_sessao}/sections/{id_setor}/seats` | JSON | Não |

- **Programação:** o site (Next.js) renderiza a página do cinema no servidor. O HTML já traz as
  sessões, como dados estruturados `ScreeningEvent` e no payload do React, mas a API de
  conteúdo acima devolve as mesmas informações de forma mais limpa. Cada sessão traz `id`,
  `room` (sala), `realDate` (horário), `defaultSector` (setor usado no mapa),
  `hasSeatSelection` e o link de checkout.
- **Mapa de assentos:** foi identificado com Playwright, abrindo a página de checkout
  (`checkout.ingresso.com/?sessionId=...`) e registrando o tráfego. O endpoint `.../seats`
  responde a um `GET` simples, sem cookie, token ou cabeçalho `Origin`, com
  `cache-control: no-cache`. Cada assento vem com `status` e `type`.
- **Conclusão:** **Playwright não é necessário para a coleta.** Ele só foi usado na
  descoberta. A biblioteca `requests` resolve tudo.
- Observação: ao abrir o checkout no navegador, o site cria um carrinho vazio
  (`POST /v1/carts`). O protótipo **não** faz isso: consulta apenas o mapa e não reserva
  assentos nem cria carrinhos.

### Status de assento encontrados

| Status na API | Interpretação | Como o protótipo conta |
|---|---|---|
| `Available` | Livre | `assentos_livres` |
| `Occupied` | Vendido | `assentos_ocupados` |
| `Reserved` | Preso em um carrinho em andamento (reserva temporária) | `assentos_reservados` |
| `PhysicalDistance` | Bloqueado pelo cinema, não está à venda (nome herdado da época do distanciamento) | `assentos_bloqueados` |

Tipos de assento (`type`): `Regular`, `Disability`, `Companion`, `Obese`, `ReducedMobility`.

## 2. Teste pequeno

Foram 10 requisições na etapa de teste, com no mínimo 3 s de intervalo. As 4 primeiras foram
feitas por um script de teste e as 6 restantes pelo protótipo.

| Sessão | Sala | Coleta | Desenhados no mapa | Ocupados | Reservados | Bloqueados | Livres | `totalSeats` da API |
|---|---|---|---|---|---|---|---|---|
| Feito Pipa, 13:00 | Sala 03 | 12:12 | 196 | 10 | 1 | 44 | 141 | 227 |
| Feito Pipa, 13:00 | Sala 03 | 12:19 | 196 | 10 | 2 | 44 | 140 | 227 |
| Jogos Vorazes, 13:10 | Sala 05 | 12:12 | 261 | 10 | 2 | 12 | 237 | 296 |
| Jogos Vorazes, 13:10 | Sala 05 | 12:19 | 261 | 10 | 0 | 12 | 239 | 296 |
| Pecadora, 13:30 | Sala 04 | 12:12 | 196 | 3 | 0 | 7 | 186 | 226 |

- Taxa de ocupação sobre a capacidade ofertada (totais menos bloqueados) na coleta das 12:19:
  Feito Pipa 10/152 = 6,6% e Jogos Vorazes 10/249 = 4,0%.
- Entre 12:12 e 12:19 as reservas mudaram nas duas sessões repetidas. A resposta é atual, sem
  cache aparente.
- A coleta de teste foi feita de 40 a 50 minutos antes das sessões, e não 5 minutos antes.
  O agendamento de 5 minutos está implementado no protótipo, mas não foi exercido no teste.
- Fora da etapa de teste, houve ainda 4 requisições de programação (Cinemark Botafogo e UCI
  New York City Center) para verificar a cobertura, mais as cargas de página da fase de
  descoberta. Nenhum outro mapa de assentos foi consultado.

## 3. Protótipo

Arquivo `prototipo/coletor_ocupacao.py`, ver `prototipo/README.md`.

## 4. Riscos

| Risco | Avaliação |
|---|---|
| **Bloqueio / rate limit** | Nenhum bloqueio no teste, mesmo com User-Agent identificado como coletor acadêmico. As APIs são públicas e usadas pelo próprio site. Há risco de bloqueio por IP se o volume crescer. A mitigação é manter o intervalo mínimo e um volume baixo, parar diante de 403/429 (o protótipo já faz isso) e rodar de um único IP. |
| **Captcha** | O checkout carrega o reCAPTCHA do Google, mas ele não é exigido para ler o mapa de assentos. O mais provável é que proteja a compra. Isso pode mudar. |
| **Mudança no site** | Risco **médio/alto** ao longo de um semestre. Os endpoints não são documentados (`v0`/`v1`) e podem mudar sem aviso. O checkout já passou por migração (`isNewCheckout: true`). Mitigação: código isolado em poucas funções, log de falhas e verificação diária de que a coleta retornou dados. |
| **Termos de uso** | **Não verificados.** A página de termos (`sac.ingresso.com`) ficou inacessível neste ambiente. O `robots.txt` não proíbe as páginas de cinema e de sessão (bloqueia apenas filtros, pagamento, fanshop etc.), mas não cobre as APIs, e termos de plataformas brasileiras costumam vedar acesso automatizado. **Recomendação:** ler os termos antes de começar e, idealmente, pedir autorização à Ingresso.com ou à rede exibidora, citando o uso acadêmico e o baixo volume. Isso também fortalece a seção de metodologia do TCC. Os dados coletados não envolvem informação pessoal (LGPD). |
| **Cobertura de redes** | Boa no Rio. A lista de cinemas do Rio no site inclui Kinoplex, UCI, Cinemark, Cinépolis, Cinesystem, Estação, Cineflix, Cine Araújo, CineCarioca, IMS, Odeon e outras. Nas três unidades verificadas (Kinoplex, Cinemark e UCI), 100% das sessões tinham mapa de assentos via checkout do Ingresso.com. Cinemas que vendam apenas por outro canal ficam de fora. Convém verificar cada cinema da amostra com `--apenas-listar`. |

## 5. Limitações dos dados

- **Bilheteria física:** o mapa parece vir do sistema de bilheteria do próprio cinema, pois a
  API expõe `boxOfficeId`, `theaterBoxOfficeId` e `boxOfficeSeatTypes`. Nesse caso, vendas no
  balcão, totem e app da rede deveriam aparecer como `Occupied`. **Isso não foi provado.**
  Para validar: comprar um ingresso na bilheteria e conferir o mapa logo depois, ou comparar
  o mapa do Ingresso.com com o do site ou app da rede para a mesma sessão.
- **Assentos bloqueados:** **não** entram como ocupados. O status é diferente
  (`PhysicalDistance`) e o protótipo grava em coluna separada. No teste, eles foram de 3% a 22%
  dos assentos do mapa. Para a taxa de ocupação, recomenda-se usar como denominador
  `assentos_totais - assentos_bloqueados`, a capacidade efetivamente ofertada.
- **Reservados:** representam carrinhos em andamento e oscilam de minuto a minuto. Eles podem
  ou não virar venda, por isso são gravados à parte.
- **Capacidade declarada × mapa:** o campo `totalSeats` da API é maior que o número de assentos
  desenhados (227 × 196, 296 × 261). O motivo não foi identificado. Uma hipótese é a lotação
  registrada incluir assentos fora do mapa de venda. As duas medidas são gravadas.
- **5 minutos antes não é o público final:** vendas de última hora no balcão, durante os
  trailers e após o início ficam de fora. A coleta mede "ocupação 5 min antes", e isso deve ser
  explicitado no TCC. Opcionalmente, uma segunda coleta em uma amostra pequena, cerca de 15 min
  após o início, permite estimar esse viés.
- **Ingresso por assento:** meia-entrada, cortesias e pacotes não são distinguíveis. Só se sabe
  que o assento está ocupado.
- **Validação externa sugerida:** a ANCINE recebe de todos os exibidores dados de público pelo
  Sistema de Controle de Bilheteria (SCB) e publica relatórios de bilheteria diária em dados
  abertos. A granularidade pública parece ser obra/sala/dia, e não sessão. Mesmo assim, pode
  servir para validar o total diário por sala.

## 6. Volume estimado

- O Rio de Janeiro (capital) tem cerca de 40 cinemas listados no site. Nas três unidades
  verificadas, houve de 21 a 58 sessões por dia, o que dá uma ordem de grandeza de **1.000 a
  1.300 sessões/dia** na cidade inteira.
- Custo da coleta: **1 requisição por sessão** (mapa) mais **2 por cinema por dia** (cadastro e
  programação). Na cidade inteira, isso dá cerca de 1.100 a 1.400 requisições/dia, espalhadas
  entre 12h e 23h, uma média de ~2 por minuto. Para comparação, um único usuário que abre o
  checkout gera mais de 10 requisições.
- Com o intervalo mínimo de 3 s, a vazão máxima é de 20 coletas/min. Isso absorve os picos de
  sessões que começam ao mesmo tempo, como às 19h–21h, com no máximo 1 a 2 minutos de atraso.
- **Recomendação para o TCC:** começar com uma amostra de **3 a 5 cinemas**, cerca de 100 a 250
  sessões/dia, combinando redes e regiões diferentes (Zona Sul, Norte, Oeste e Centro). Esse
  volume é desprezível para o site, suficiente para análise estatística ao longo de algumas
  semanas e reduz o risco de bloqueio. Expandir só depois de esclarecer os termos de uso.

---

## 7. Comparação com os dados abertos da ANCINE (verificado em 28/11/2026)

**A ANCINE já publica o público final de cada sessão.** O conjunto "Relatório de bilheteria
diária de obras informadas pelas exibidoras" traz uma linha por sessão:

- Campos: `DATA_EXIBICAO`, `SESSAO` (data e hora), `TITULO_BRASIL`, `CPB_ROE`, `AUDIO`, `LEGENDADA`,
  `REGISTRO_SALA`, `NOME_SALA`, `PUBLICO` ("público presente na sessão"), exibidora, município, UF
  e `TIPO_PROJECAO`.
- Cobertura: todas as exibidoras do país, que são obrigadas a enviar os dados (IN 123/2015).
  Inclui todos os canais de venda e as vendas de última hora.
- Histórico: desde 2014. O arquivo, de 1,2 GB compactado, é dividido em semanas
  (`...-AAAA-MM-sNN.csv`).
- Atraso: cerca de 1 semana. Em 28/11/2026 já havia dados completos até 21/11/2026.
- Rio de Janeiro (capital), de 08 a 21/11/2026: 10.826 sessões, 204 salas e 12 exibidoras.

**A capacidade também está publicada.** O conjunto "Salas de Exibição e Complexos Registrados"
traz `ASSENTOS_SALA` e os assentos para cadeirantes, mobilidade reduzida e obesos. Cruzando as
duas bases, a ocupação média das sessões do Rio entre 08 e 21/11/2026 foi de **13,8%**, e 64
sessões ficaram com 90% ou mais da lotação.

**Divergência de capacidade:** no Kinoplex Tijuca, a capacidade registrada na ANCINE não bate
com o mapa do Ingresso.com. Na Sala 03 são 199 assentos na ANCINE, 196 no mapa e 227 no campo
`totalSeats`. Na Sala 05 são 266, 261 e 296.

### O que a ANCINE não tem e só o Ingresso.com fornece

| Dado | ANCINE | Ingresso.com |
|---|---|---|
| Público final por sessão | Sim | Não (só a ocupação no momento da coleta) |
| **Evolução das vendas ao longo do tempo** (antecedência da compra) | Não | Sim, com coletas repetidas da mesma sessão |
| **Posição dos assentos escolhidos** (fileira e coluna) | Não | Sim |
| **Preço da sessão** | Não (a base por sessão não tem renda) | Sim (campo `price` da programação) |
| Assentos bloqueados / capacidade efetivamente ofertada | Não | Sim |
| Tempo real | Não (cerca de 1 semana de atraso) | Sim |
| Histórico | Desde 2014 | Só a partir do início da coleta |

### Implicação para o TCC

Um TCC que use o Ingresso.com só para medir a ocupação 5 minutos antes repete, com menos
qualidade, o que a ANCINE já publica. O valor novo da coleta está em três frentes:

1. **Curva de vendas:** coletar a mesma sessão várias vezes, por exemplo 72 h, 24 h, 6 h, 1 h e
   5 min antes, e usar a ANCINE como verdade do público final. Exemplo de pergunta: "com que
   antecedência é possível prever o público final de uma sessão?". O tema se aplica a previsão
   de demanda, programação de salas e revenue management.
2. **Escolha de assentos:** padrões espaciais de ocupação, como fileiras e posições preferidas e
   a ordem em que a sala enche.
3. **Preço × ocupação:** preço por sessão (Ingresso.com) cruzado com o público final (ANCINE),
   cobrindo dias promocionais, formatos e horários.

A ANCINE também resolve a dúvida sobre a bilheteria física. Comparar a última coleta do
Ingresso.com com o `PUBLICO` da ANCINE para a mesma sessão mede quanto das vendas não aparece
no mapa a 5 minutos do início.
