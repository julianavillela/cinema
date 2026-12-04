-- =====================================================================
-- Esquema do banco de dados do coletor de vendas de sessões de cinema.
--
-- Organização:
--   tb_  -> tabelas preenchidas pelo coletor (dados limpos, em português)
--   vw_  -> visões prontas para análise (consultas já montadas)
--
-- Convenções:
--   - Datas e horas em horário local do Rio de Janeiro, formato 'AAAA-MM-DD HH:MM:SS'.
--   - Campos "sim/não" usam 1 (sim) e 0 (não).
--   - "minutos_para_inicio" é positivo antes da sessão e negativo depois do início.
-- =====================================================================


-- ---------------------------------------------------------------------
-- Cadastros
-- ---------------------------------------------------------------------

-- Um registro por cinema acompanhado.
CREATE TABLE IF NOT EXISTS tb_cinemas (
    id_cinema       TEXT PRIMARY KEY,   -- id do cinema no Ingresso.com
    nome_cinema     TEXT,
    rede            TEXT,               -- ex.: UCI, Cinemark, Kinoplex
    bairro          TEXT,
    cidade          TEXT,
    uf              TEXT,
    latitude        REAL,               -- localização do cinema, usada para buscar o clima
    longitude       REAL
);

-- Um registro por sala de cada cinema.
CREATE TABLE IF NOT EXISTS tb_salas (
    id_sala             TEXT PRIMARY KEY,   -- id_cinema + nome da sala (ex.: '1220-Sala 13')
    id_cinema           TEXT REFERENCES tb_cinemas (id_cinema),
    nome_sala               TEXT,           -- ex.: 'Sala 13'
    nome_completo_sala      TEXT,           -- ex.: 'UCI New York 8 - De Lux'
    tipo_sala               TEXT,           -- 'Comum', 'De Lux', 'IMAX', 'XD' etc., extraído do nome completo
    capacidade_mapa         INTEGER,        -- assentos desenhados no mapa de venda
    capacidade_declarada    INTEGER,        -- campo totalSeats do mapa (nem sempre igual ao desenhado)
    capacidade_ancine       INTEGER,        -- assentos registrados na ANCINE (preenchido depois)
    registro_ancine         TEXT,           -- código da sala na ANCINE, para cruzar com o público oficial
    quantidade_linhas_mapa  INTEGER,        -- tamanho do desenho do mapa
    quantidade_colunas_mapa INTEGER,
    linha_tela              INTEGER         -- linha do mapa em que fica a tela
);

-- Um registro por sessão (filme + sala + data e hora), já com as informações do filme,
-- para que a maior parte das análises não precise de junções.
CREATE TABLE IF NOT EXISTS tb_sessoes (
    id_sessao                   TEXT PRIMARY KEY,   -- id da sessão no Ingresso.com
    id_sala                     TEXT REFERENCES tb_salas (id_sala),

    id_setor                    TEXT,               -- setor do mapa de assentos (usado na consulta ao mapa)

    -- Data e horário
    data_sessao                 TEXT,               -- 'AAAA-MM-DD' (data real do início)
    data_cinematografica        TEXT,               -- dia de programação do cinema; difere da data real em sessões após a meia-noite
    hora_inicio                 TEXT,               -- 'HH:MM'
    data_hora_inicio            TEXT,               -- 'AAAA-MM-DD HH:MM:SS'
    dia_semana                  TEXT,               -- ex.: 'domingo'

    -- Filme
    id_filme                    TEXT,               -- id do filme no Ingresso.com
    chave_filme                 TEXT,               -- identificador do filme na URL do site, ex.: 'jogos-vorazes-amanhecer-na-colheita'
    tipo_conteudo               TEXT,               -- 'Filme' ou outro tipo de evento (ex.: show transmitido ao vivo)
    titulo                      TEXT,
    titulo_original             TEXT,
    generos                     TEXT,               -- ex.: 'Ação, Aventura'
    classificacao_indicativa    TEXT,               -- ex.: '14 anos'
    descritores_classificacao   TEXT,               -- ex.: 'Drogas Lícitas, Violência'
    duracao_minutos             INTEGER,
    distribuidora               TEXT,
    pais_origem                 TEXT,               -- ex.: 'Estados Unidos', 'Brasil'
    eh_nacional                 INTEGER,            -- 1 se o país de origem é o Brasil
    data_estreia                TEXT,               -- data de estreia no Brasil, 'AAAA-MM-DD'
    ano_lancamento              INTEGER,
    eh_relancamento             INTEGER,            -- 1 se é reexibição de filme antigo
    diretor                     TEXT,
    elenco                      TEXT,
    url_trailer                 TEXT,               -- link do trailer no YouTube (permite medir visualizações depois)
    cinemas_exibindo            INTEGER,            -- campo countIsPlaying do site no dia da sessão; indica o tamanho do
                                                    -- lançamento (provavelmente nº de cinemas exibindo; a confirmar)
    filme_cadastrado_em         TEXT,               -- quando o filme foi cadastrado no site (antecedência da divulgação)
    id_ancine_filme             TEXT,               -- código da obra na ANCINE (CPB/ROE). A API costuma devolvê-lo vazio;
                                                    -- o cruzamento com a ANCINE é feito por sala + data + horário,
                                                    -- e o código é preenchido nessa etapa.

    -- Características da sessão
    idioma                      TEXT,               -- 'Dublado', 'Legendado' ou 'Nacional'
    formato                     TEXT,               -- ex.: '2D', '3D', 'XD', 'IMAX', 'D-BOX'
    tipos_sessao                TEXT,               -- lista original de tipos informada pelo site, ex.: '2D, LEG'
    tags                        TEXT,               -- marcações do site, ex.: 'Estreia', 'Sessão especial'
    acessibilidade              TEXT,               -- recursos de acessibilidade informados (ex.: audiodescrição, Libras)
    preco_inteira               REAL,               -- preço da inteira na primeira vez em que a sessão foi vista, em R$
    preco_inteira_ultimo        REAL,               -- preço da inteira na última vez em que foi vista (mostra mudanças de preço)
    em_pre_venda                INTEGER,            -- 1 se o filme estava em pré-venda quando a sessão foi vista
    sessao_habilitada           INTEGER,            -- 0 se o site marcou a sessão como indisponível
    mensagem_bloqueio           TEXT,               -- aviso exibido pelo site quando a sessão está bloqueada

    -- Acompanhamento da programação
    vista_pela_primeira_vez     TEXT,               -- quando a sessão apareceu na programação
    vista_pela_ultima_vez       TEXT,               -- última vez em que a sessão constava na programação
    removida_da_programacao     INTEGER,            -- 1 se sumiu da programação antes do horário (provável cancelamento)
    cancelada_no_dia            INTEGER,            -- 1 se o mapa de assentos sumiu no próprio dia da sessão, antes do início
                                                    -- (provável cancelamento de última hora, por exemplo por falta de público)
    cancelada_em                TEXT                -- quando o coletor percebeu o cancelamento ('AAAA-MM-DD HH:MM:SS')
);

-- Um registro por assento físico de cada sala.
CREATE TABLE IF NOT EXISTS tb_assentos (
    id_assento      TEXT PRIMARY KEY,   -- id do assento no Ingresso.com
    id_sala         TEXT REFERENCES tb_salas (id_sala),
    rotulo          TEXT,               -- como aparece no ingresso, ex.: 'L 3'
    fileira         TEXT,               -- letra da fileira, ex.: 'L'
    numero          INTEGER,            -- número do assento na fileira
    linha_mapa      INTEGER,            -- posição vertical no desenho do mapa (a tela pode ficar em cima ou embaixo)
    coluna_mapa     INTEGER,            -- posição horizontal; saltos indicam corredor ou espaço
    distancia_tela  INTEGER,            -- quantas linhas do mapa separam o assento da tela (1 = primeira fileira)
    distancia_centro INTEGER,           -- colunas de distância até o centro da tela (0 = centro)
    tipo_assento    TEXT,               -- 'Comum', 'Par esquerdo', 'Par direito', 'Casal',
                                        -- 'Cadeirante', 'Acompanhante', 'Obeso', 'Mobilidade reduzida'
    descricao_tipo  TEXT                -- descrição original do cinema, ex.: 'Namoradeira Simples', 'SuperSeat Esquerda'
);


-- ---------------------------------------------------------------------
-- Coleta
-- ---------------------------------------------------------------------

-- Uma linha por leitura do mapa de assentos de uma sessão.
CREATE TABLE IF NOT EXISTS tb_leituras (
    id_leitura              TEXT PRIMARY KEY,   -- id_sessao + momento da leitura, ex.: '87785266-20261129195041'
    id_sessao               TEXT REFERENCES tb_sessoes (id_sessao),
    momento_leitura         TEXT,       -- 'AAAA-MM-DD HH:MM:SS'
    minutos_para_inicio     INTEGER,
    marco_antecedencia      TEXT,       -- marco planejado da agenda: '7d', '3d', '48h', '24h', '6h', '3h', '2h',
                                        -- '1h', '30min', '15min', '5min', 'inicio', 'apos_5min', 'apos_10min' ou 'intermediaria'
    assentos_ocupados       INTEGER,    -- vendidos
    assentos_reservados     INTEGER,    -- presos em carrinhos ainda não pagos
    assentos_livres         INTEGER,
    assentos_bloqueados     INTEGER,    -- fora de venda
    assentos_total          INTEGER,    -- desenhados no mapa
    carrinhos_ativos        INTEGER,    -- campo activeReservations: compras em andamento no momento
    taxa_ocupacao           REAL,       -- ocupados / (total - bloqueados), entre 0 e 1
    mapa_criado_em          TEXT        -- campo "created" do mapa (registrado por precaução; significado a confirmar)
);

-- Uma linha por mudança de status de um assento entre duas leituras.
-- Guarda só o que mudou, para não repetir o mapa inteiro a cada leitura.
-- Na primeira leitura de cada sessão, os assentos já ocupados ou reservados entram com
-- status_anterior = 'inicio_coleta'; assim a história completa da sessão pode ser reconstruída.
CREATE TABLE IF NOT EXISTS tb_mudancas_assento (
    id_mudanca              INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sessao               TEXT REFERENCES tb_sessoes (id_sessao),
    id_assento              TEXT REFERENCES tb_assentos (id_assento),
    id_leitura              TEXT REFERENCES tb_leituras (id_leitura),  -- leitura em que a mudança foi vista
    momento_leitura         TEXT,
    minutos_para_inicio     INTEGER,
    status_anterior         TEXT,       -- 'livre', 'reservado', 'ocupado', 'bloqueado' ou 'inicio_coleta'
    status_novo             TEXT,
    tipo_evento             TEXT        -- 'venda' (livre/reservado -> ocupado), 'reserva' (-> reservado),
                                        -- 'desistencia' (reservado -> livre), 'cancelamento' (ocupado -> livre:
                                        -- ingresso cancelado, estornado ou troca de lugar), 'situacao_inicial' ou 'outro'
);

-- Uma linha por compra provável: assentos vendidos no mesmo intervalo,
-- na mesma fileira e lado a lado (tolerando o espaço entre poltronas em par).
CREATE TABLE IF NOT EXISTS tb_compras (
    id_compra               INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sessao               TEXT REFERENCES tb_sessoes (id_sessao),
    id_leitura              TEXT REFERENCES tb_leituras (id_leitura),
    momento_leitura         TEXT,
    minutos_para_inicio     INTEGER,
    quantidade_assentos     INTEGER,
    fileira                 TEXT,
    assentos                TEXT,       -- ex.: 'L 3, L 4, L 5, L 6'
    evidencia               TEXT        -- 'carrinho' (reservados juntos antes) ou 'vizinhanca'
);


-- ---------------------------------------------------------------------
-- Dados externos (preenchidos depois da coleta)
-- ---------------------------------------------------------------------

-- Público oficial de cada sessão, segundo a ANCINE.
CREATE TABLE IF NOT EXISTS tb_publico_ancine (
    id_sessao           TEXT PRIMARY KEY REFERENCES tb_sessoes (id_sessao),
    publico_ancine      INTEGER
);

-- Visualizações diárias dos trailers no YouTube (uma linha por trailer por dia).
CREATE TABLE IF NOT EXISTS tb_trailer_diario (
    data                TEXT,           -- 'AAAA-MM-DD'
    id_filme            TEXT,
    titulo              TEXT,
    id_video            TEXT,           -- id do vídeo no YouTube
    visualizacoes       INTEGER,
    curtidas            INTEGER,
    comentarios         INTEGER,
    PRIMARY KEY (data, id_video)
);

-- Clima por hora (chuva e temperatura).
-- Fonte: Open-Meteo (modelo meteorológico em grade de alguns quilômetros), na localização do cinema.
-- Não é medição de pluviômetro: para chuva, que varia muito entre bairros, é uma aproximação.
CREATE TABLE IF NOT EXISTS tb_clima_hora (
    data_hora           TEXT PRIMARY KEY,   -- 'AAAA-MM-DD HH:00:00', horário do Rio
    temperatura_c       REAL,               -- temperatura do ar a 2 m do chão
    sensacao_termica_c  REAL,
    chuva_mm            REAL,               -- chuva acumulada na hora anterior ao horário indicado
    umidade_pct         REAL                -- umidade relativa do ar, em %
);

-- Calendário com feriados e períodos especiais.
CREATE TABLE IF NOT EXISTS tb_calendario (
    data                TEXT PRIMARY KEY,   -- 'AAAA-MM-DD'
    dia_semana          TEXT,
    eh_feriado          INTEGER,
    nome_feriado        TEXT,
    eh_ferias_escolares INTEGER,
    eh_carnaval         INTEGER
);

-- Registro de funcionamento do coletor, para identificar falhas.
CREATE TABLE IF NOT EXISTS tb_log_coleta (
    id_log      INTEGER PRIMARY KEY AUTOINCREMENT,
    momento     TEXT,
    etapa       TEXT,       -- ex.: 'programacao', 'leitura'
    sucesso     INTEGER,
    mensagem    TEXT
);


-- =====================================================================
-- Visões prontas para análise
-- =====================================================================

-- Tudo de uma sessão em uma única linha: cadastro, curva de vendas em colunas
-- e indicadores de grupos e desistências. É a base principal para os modelos de previsão.
DROP VIEW IF EXISTS vw_resumo_sessao;
CREATE VIEW vw_resumo_sessao AS

WITH curva AS (
    -- Ocupados em cada marco da agenda; se houver mais de uma leitura no marco, usa a maior contagem.
    SELECT
        id_sessao,
        MAX(CASE WHEN marco_antecedencia = '7d'    THEN assentos_ocupados END) AS vendidos_7d,
        MAX(CASE WHEN marco_antecedencia = '3d'    THEN assentos_ocupados END) AS vendidos_3d,
        MAX(CASE WHEN marco_antecedencia = '24h'   THEN assentos_ocupados END) AS vendidos_24h,
        MAX(CASE WHEN marco_antecedencia = '6h'    THEN assentos_ocupados END) AS vendidos_6h,
        MAX(CASE WHEN marco_antecedencia = '3h'    THEN assentos_ocupados END) AS vendidos_3h,
        MAX(CASE WHEN marco_antecedencia = '1h'    THEN assentos_ocupados END) AS vendidos_1h,
        MAX(CASE WHEN marco_antecedencia = '30min' THEN assentos_ocupados END) AS vendidos_30min,
        MAX(CASE WHEN marco_antecedencia = '5min'  THEN assentos_ocupados END) AS vendidos_5min,
        MAX(CASE WHEN marco_antecedencia = 'inicio' THEN assentos_ocupados END) AS vendidos_inicio,
        MAX(assentos_ocupados) AS vendidos_maximo,
        COUNT(*) AS quantidade_leituras
    FROM tb_leituras
    GROUP BY id_sessao
),

compras AS (
    SELECT
        id_sessao,
        COUNT(*) AS total_compras,
        SUM(CASE WHEN quantidade_assentos = 1 THEN 1 ELSE 0 END) AS compras_individuais,
        SUM(CASE WHEN quantidade_assentos = 2 THEN 1 ELSE 0 END) AS compras_duplas,
        SUM(CASE WHEN quantidade_assentos >= 3 THEN 1 ELSE 0 END) AS compras_grupos_3_ou_mais
    FROM tb_compras
    GROUP BY id_sessao
),

desistencias AS (
    SELECT
        id_sessao,
        COUNT(*) AS assentos_desistidos
    FROM tb_mudancas_assento
    WHERE tipo_evento = 'desistencia'
    GROUP BY id_sessao
),

clima_sessao AS (
    -- Clima na hora de início da sessão e chuva acumulada nas 3 horas anteriores ao início.
    SELECT
        s.id_sessao,
        MAX(CASE WHEN ch.data_hora = strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio) THEN ch.temperatura_c END)      AS temperatura_c_inicio,
        MAX(CASE WHEN ch.data_hora = strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio) THEN ch.sensacao_termica_c END) AS sensacao_termica_c_inicio,
        MAX(CASE WHEN ch.data_hora = strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio) THEN ch.chuva_mm END)           AS chuva_mm_hora_inicio,
        ROUND(SUM(CASE WHEN ch.data_hora < strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio) THEN ch.chuva_mm ELSE 0 END), 1) AS chuva_mm_3h_antes
    FROM tb_sessoes s
    INNER JOIN tb_clima_hora ch
        ON ch.data_hora >= strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio, '-3 hours')
        AND ch.data_hora <= strftime('%Y-%m-%d %H:00:00', s.data_hora_inicio)
    GROUP BY s.id_sessao
)

SELECT
    s.id_sessao,
    s.data_sessao,
    s.hora_inicio,
    s.dia_semana,
    c.nome_cinema,
    sa.nome_sala,
    sa.tipo_sala,
    sa.capacidade_mapa,
    sa.capacidade_ancine,
    sa.registro_ancine,
    s.tipo_conteudo,
    s.titulo,
    s.generos,
    s.classificacao_indicativa,
    s.duracao_minutos,
    s.distribuidora,
    s.pais_origem,
    s.eh_nacional,
    s.eh_relancamento,
    s.data_estreia,
    -- Semanas desde a estreia: 0 na semana de estreia, 1 na seguinte, e assim por diante.
    CAST((julianday(s.data_sessao) - julianday(s.data_estreia)) / 7 AS INTEGER) AS semanas_desde_estreia,
    s.cinemas_exibindo,
    s.id_ancine_filme,
    s.idioma,
    s.formato,
    s.tags,
    s.preco_inteira,
    s.preco_inteira_ultimo,
    s.em_pre_venda,
    s.removida_da_programacao,
    s.cancelada_no_dia,
    s.cancelada_em,
    -- Antecedência, em minutos, com que o cancelamento foi percebido (vazio se não houve cancelamento).
    CAST((julianday(s.data_hora_inicio) - julianday(s.cancelada_em)) * 24 * 60 AS INTEGER) AS minutos_antes_cancelamento,
    cv.vendidos_7d,
    cv.vendidos_3d,
    cv.vendidos_24h,
    cv.vendidos_6h,
    cv.vendidos_3h,
    cv.vendidos_1h,
    cv.vendidos_30min,
    cv.vendidos_5min,
    cv.vendidos_inicio,
    cv.vendidos_maximo,
    pa.publico_ancine,
    COALESCE(cp.total_compras, 0)              AS total_compras,
    COALESCE(cp.compras_individuais, 0)        AS compras_individuais,
    COALESCE(cp.compras_duplas, 0)             AS compras_duplas,
    COALESCE(cp.compras_grupos_3_ou_mais, 0)   AS compras_grupos_3_ou_mais,
    COALESCE(d.assentos_desistidos, 0)         AS assentos_desistidos,
    cl.temperatura_c_inicio,
    cl.sensacao_termica_c_inicio,
    cl.chuva_mm_hora_inicio,
    cl.chuva_mm_3h_antes,
    cv.quantidade_leituras
FROM tb_sessoes s
INNER JOIN tb_salas sa
    ON s.id_sala = sa.id_sala
INNER JOIN tb_cinemas c
    ON sa.id_cinema = c.id_cinema
LEFT JOIN curva cv
    ON s.id_sessao = cv.id_sessao
LEFT JOIN compras cp
    ON s.id_sessao = cp.id_sessao
LEFT JOIN desistencias d
    ON s.id_sessao = d.id_sessao
LEFT JOIN tb_publico_ancine pa
    ON s.id_sessao = pa.id_sessao
LEFT JOIN clima_sessao cl
    ON s.id_sessao = cl.id_sessao;


-- Curva de vendas no formato "uma linha por leitura", com nome do filme e da sala.
-- Própria para gráficos de ocupação ao longo do tempo.
DROP VIEW IF EXISTS vw_curva_vendas;
CREATE VIEW vw_curva_vendas AS
SELECT
    l.id_sessao,
    s.titulo,
    sa.nome_sala,
    s.data_hora_inicio,
    s.dia_semana,
    s.idioma,
    s.formato,
    s.em_pre_venda,
    l.momento_leitura,
    l.minutos_para_inicio,
    l.marco_antecedencia,
    l.assentos_ocupados,
    l.assentos_reservados,
    l.carrinhos_ativos,
    l.taxa_ocupacao
FROM tb_leituras l
INNER JOIN tb_sessoes s
    ON l.id_sessao = s.id_sessao
INNER JOIN tb_salas sa
    ON s.id_sala = sa.id_sala;


-- Compras prováveis com o contexto da sessão, para estudar o tamanho dos grupos.
DROP VIEW IF EXISTS vw_compras_detalhadas;
CREATE VIEW vw_compras_detalhadas AS
SELECT
    cp.id_compra,
    cp.id_sessao,
    s.titulo,
    s.generos,
    s.classificacao_indicativa,
    s.idioma,
    s.formato,
    s.data_sessao,
    s.hora_inicio,
    s.dia_semana,
    cp.momento_leitura,
    cp.minutos_para_inicio,
    cp.quantidade_assentos,
    cp.fileira,
    cp.assentos,
    cp.evidencia
FROM tb_compras cp
INNER JOIN tb_sessoes s
    ON cp.id_sessao = s.id_sessao;
