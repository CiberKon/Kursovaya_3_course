-- =====================================================================
-- АРМ специалиста по анализу местообитаний птиц
-- в приаэродромной территории
-- Скрипт создания схемы базы данных (SQLite 3)
-- =====================================================================
PRAGMA foreign_keys = ON;
PRAGMA encoding = 'UTF-8';

-- ---------------------------------------------------------------------
-- Справочник типов местообитаний
-- ---------------------------------------------------------------------
CREATE TABLE habitat_type (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT    NOT NULL UNIQUE
                              CHECK (length(trim(name)) BETWEEN 3 AND 80),
    description       TEXT    NOT NULL DEFAULT '',
    attraction_level  INTEGER NOT NULL
                              CHECK (attraction_level BETWEEN 1 AND 5)
);

-- ---------------------------------------------------------------------
-- Участки приаэродромной территории (местообитания)
-- ---------------------------------------------------------------------
CREATE TABLE site (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    code                TEXT    NOT NULL UNIQUE
                                CHECK (code GLOB 'УЧ-[0-9][0-9]'),
    name                TEXT    NOT NULL
                                CHECK (length(trim(name)) BETWEEN 3 AND 120),
    habitat_type_id     INTEGER NOT NULL
                                REFERENCES habitat_type(id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    area_ha             REAL    NOT NULL CHECK (area_ha > 0),
    distance_to_runway_m INTEGER NOT NULL CHECK (distance_to_runway_m BETWEEN 0 AND 30000),
    coordinates         TEXT    NOT NULL DEFAULT '',
    status              TEXT    NOT NULL DEFAULT 'активен'
                                CHECK (status IN ('активен', 'наблюдение', 'исключён')),
    description         TEXT    NOT NULL DEFAULT ''
);

-- ---------------------------------------------------------------------
-- Справочник видов птиц
-- ---------------------------------------------------------------------
CREATE TABLE species (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name_ru        TEXT    NOT NULL UNIQUE
                           CHECK (length(trim(name_ru)) BETWEEN 3 AND 80),
    name_latin     TEXT    NOT NULL UNIQUE
                           CHECK (length(trim(name_latin)) BETWEEN 3 AND 100),
    size_category  TEXT    NOT NULL
                           CHECK (size_category IN ('малая', 'средняя', 'крупная')),
    hazard_class   INTEGER NOT NULL CHECK (hazard_class BETWEEN 1 AND 4),
    is_protected   INTEGER NOT NULL DEFAULT 0 CHECK (is_protected IN (0, 1)),
    notes          TEXT    NOT NULL DEFAULT ''
);

-- ---------------------------------------------------------------------
-- Обследования — основная операция учёта
-- ---------------------------------------------------------------------
CREATE TABLE survey (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id        INTEGER NOT NULL REFERENCES site(id)
                           ON UPDATE CASCADE ON DELETE RESTRICT,
    survey_date    TEXT    NOT NULL
                           CHECK (survey_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                                  AND survey_date = date(survey_date)),
    start_time     TEXT    NOT NULL
                           CHECK (start_time GLOB '[0-2][0-9]:[0-5][0-9]'
                                  AND time(start_time) IS NOT NULL),
    end_time       TEXT    NOT NULL
                           CHECK (end_time GLOB '[0-2][0-9]:[0-5][0-9]'
                                  AND time(end_time) IS NOT NULL),
    weather        TEXT    NOT NULL
                           CHECK (weather IN ('ясно', 'облачно', 'пасмурно', 'дождь', 'снег', 'туман', 'сильный ветер')),
    temperature_c  INTEGER NOT NULL CHECK (temperature_c BETWEEN -40 AND 45),
    wind_speed_ms  REAL    NOT NULL CHECK (wind_speed_ms BETWEEN 0 AND 40),
    observer       TEXT    NOT NULL CHECK (length(trim(observer)) BETWEEN 3 AND 120),
    status         TEXT    NOT NULL DEFAULT 'запланировано'
                           CHECK (status IN ('запланировано', 'проведено', 'обработано', 'закрыто', 'отменено')),
    notes          TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (end_time > start_time)
);

-- ---------------------------------------------------------------------
-- Встречи птиц в рамках обследования
-- ---------------------------------------------------------------------
CREATE TABLE sighting (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    survey_id        INTEGER NOT NULL REFERENCES survey(id)
                             ON UPDATE CASCADE ON DELETE CASCADE,
    species_id       INTEGER NOT NULL REFERENCES species(id)
                             ON UPDATE CASCADE ON DELETE RESTRICT,
    bird_count       INTEGER NOT NULL CHECK (bird_count > 0),
    activity         TEXT    NOT NULL
                             CHECK (activity IN ('кормление', 'отдых', 'перелёт',
                                                 'гнездование', 'взлёт', 'посадка', 'перемещение')),
    distance_m       INTEGER NOT NULL CHECK (distance_m BETWEEN 0 AND 30000),
    flight_height_m  INTEGER NOT NULL DEFAULT 0 CHECK (flight_height_m BETWEEN 0 AND 12000),
    observed_at      TEXT    NOT NULL
                             CHECK (observed_at GLOB '[0-2][0-9]:[0-5][0-9]'
                                    AND time(observed_at) IS NOT NULL),
    notes            TEXT    NOT NULL DEFAULT '',
    UNIQUE (survey_id, species_id, observed_at)
);

-- ---------------------------------------------------------------------
-- Справочник типов мероприятий
-- ---------------------------------------------------------------------
CREATE TABLE measure_type (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE
                         CHECK (length(trim(name)) BETWEEN 3 AND 120),
    description  TEXT    NOT NULL DEFAULT '',
    default_days INTEGER NOT NULL CHECK (default_days BETWEEN 1 AND 365)
);

-- ---------------------------------------------------------------------
-- Мероприятия по снижению привлекательности местообитаний
-- ---------------------------------------------------------------------
CREATE TABLE measure (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    site_id         INTEGER NOT NULL REFERENCES site(id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    measure_type_id INTEGER NOT NULL REFERENCES measure_type(id)
                            ON UPDATE CASCADE ON DELETE RESTRICT,
    survey_id       INTEGER REFERENCES survey(id)
                            ON UPDATE CASCADE ON DELETE SET NULL,
    planned_date    TEXT    NOT NULL
                            CHECK (planned_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                                   AND planned_date = date(planned_date)),
    actual_date     TEXT    CHECK (actual_date IS NULL
                                   OR (actual_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                                       AND actual_date = date(actual_date))),
    status          TEXT    NOT NULL DEFAULT 'запланировано'
                            CHECK (status IN ('запланировано', 'выполнено', 'отменено')),
    responsible     TEXT    NOT NULL CHECK (length(trim(responsible)) BETWEEN 3 AND 120),
    description     TEXT    NOT NULL DEFAULT '',
    result          TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (status <> 'выполнено' OR actual_date IS NOT NULL)
);

-- ---------------------------------------------------------------------
-- История изменения статусов обследования
-- ---------------------------------------------------------------------
CREATE TABLE survey_status_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    survey_id   INTEGER NOT NULL REFERENCES survey(id)
                        ON UPDATE CASCADE ON DELETE CASCADE,
    old_status  TEXT    NOT NULL,
    new_status  TEXT    NOT NULL,
    changed_at  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    changed_by  TEXT    NOT NULL DEFAULT 'система',
    comment     TEXT    NOT NULL DEFAULT ''
);

-- ---------------------------------------------------------------------
-- Индексы
-- ---------------------------------------------------------------------
CREATE INDEX idx_survey_date_status   ON survey (survey_date, status);
CREATE INDEX idx_survey_site_date     ON survey (site_id, survey_date);
CREATE INDEX idx_sighting_survey      ON sighting (survey_id);
CREATE INDEX idx_sighting_species     ON sighting (species_id);
CREATE INDEX idx_measure_site_status  ON measure (site_id, status);
CREATE INDEX idx_measure_status_date  ON measure (status, planned_date);
CREATE INDEX idx_history_survey       ON survey_status_history (survey_id, changed_at);

-- ---------------------------------------------------------------------
-- Триггеры: допустимые переходы статусов обследования
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_survey_status_transition
BEFORE UPDATE OF status ON survey
WHEN OLD.status <> NEW.status
     AND NOT (
         (OLD.status = 'запланировано' AND NEW.status IN ('проведено', 'отменено'))
         OR (OLD.status = 'проведено'   AND NEW.status = 'обработано')
         OR (OLD.status = 'обработано'  AND NEW.status = 'закрыто')
     )
BEGIN
    SELECT RAISE(ABORT, 'Недопустимый переход статуса обследования');
END;

-- Запрет удаления обследований, по которым уже сформирована история
CREATE TRIGGER trg_survey_delete_guard
BEFORE DELETE ON survey
WHEN OLD.status IN ('обработано', 'закрыто')
BEGIN
    SELECT RAISE(ABORT, 'Нельзя удалить обработанное или закрытое обследование');
END;

-- Автоматическая запись истории при создании обследования
CREATE TRIGGER trg_survey_history_insert
AFTER INSERT ON survey
BEGIN
    INSERT INTO survey_status_history (survey_id, old_status, new_status, changed_by, comment)
    VALUES (NEW.id, '—', NEW.status, NEW.observer, 'Создание обследования');
END;

-- Автоматическая запись истории при смене статуса
CREATE TRIGGER trg_survey_history_update
AFTER UPDATE OF status ON survey
WHEN OLD.status <> NEW.status
BEGIN
    INSERT INTO survey_status_history (survey_id, old_status, new_status, changed_by, comment)
    VALUES (NEW.id, OLD.status, NEW.status, NEW.observer, 'Изменение статуса');
END;

-- ---------------------------------------------------------------------
-- Представления
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS v_survey_summary;
CREATE VIEW v_survey_summary AS
SELECT
    s.id                                             AS survey_id,
    s.survey_date,
    s.start_time,
    s.end_time,
    s.status,
    s.site_id,
    st.code                                          AS site_code,
    st.name                                          AS site_name,
    st.area_ha,
    st.distance_to_runway_m,
    ht.id                                            AS habitat_type_id,
    ht.name                                          AS habitat_type,
    s.observer,
    s.weather,
    s.temperature_c,
    s.wind_speed_ms,
    s.notes,
    s.created_at,
    s.updated_at,
    COUNT(sg.id)                                     AS sighting_rows,
    COALESCE(SUM(sg.bird_count), 0)                  AS total_birds,
    COUNT(DISTINCT sg.species_id)                    AS species_count,
    COALESCE(MIN(sp.hazard_class), 0)                AS max_hazard_class,
    COALESCE(SUM(sg.bird_count * CASE sp.hazard_class
                                      WHEN 1 THEN 10
                                      WHEN 2 THEN 5
                                      WHEN 3 THEN 2
                                      ELSE 1
                                  END), 0)           AS risk_index,
    ROUND((strftime('%s', '1970-01-01 ' || s.end_time)
           - strftime('%s', '1970-01-01 ' || s.start_time)) / 60.0, 1) AS duration_min,
    ROUND(COALESCE(SUM(sg.bird_count), 0) / st.area_ha, 2) AS birds_per_ha
FROM survey s
JOIN site st          ON st.id = s.site_id
JOIN habitat_type ht  ON ht.id = st.habitat_type_id
LEFT JOIN sighting sg ON sg.survey_id = s.id
LEFT JOIN species sp  ON sp.id = sg.species_id
GROUP BY s.id;

DROP VIEW IF EXISTS v_site_card;
CREATE VIEW v_site_card AS
SELECT
    st.id,
    st.code,
    st.name,
    st.area_ha,
    st.distance_to_runway_m,
    st.coordinates,
    st.status,
    st.description,
    ht.id   AS habitat_type_id,
    ht.name AS habitat_type,
    ht.attraction_level,
    (SELECT COUNT(*) FROM survey s WHERE s.site_id = st.id) AS survey_count,
    (SELECT MAX(s.survey_date) FROM survey s WHERE s.site_id = st.id) AS last_survey_date,
    (SELECT COUNT(*) FROM measure m
      WHERE m.site_id = st.id
        AND m.status = 'запланировано'
        AND m.planned_date < date('now', 'localtime')) AS overdue_measures
FROM site st
JOIN habitat_type ht ON ht.id = st.habitat_type_id;

DROP VIEW IF EXISTS v_measure_card;
CREATE VIEW v_measure_card AS
SELECT
    m.id,
    m.planned_date,
    m.actual_date,
    m.status,
    m.responsible,
    m.description,
    m.result,
    st.id   AS site_id,
    st.code AS site_code,
    st.name AS site_name,
    mt.id   AS measure_type_id,
    mt.name AS measure_type,
    m.survey_id,
    CASE
        WHEN m.status = 'запланировано' AND m.planned_date < date('now', 'localtime')
        THEN 1 ELSE 0
    END AS is_overdue
FROM measure m
JOIN site st         ON st.id = m.site_id
JOIN measure_type mt ON mt.id = m.measure_type_id;
