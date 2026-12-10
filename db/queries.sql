-- =====================================================================
-- АРМ «Орнитолог». Демонстрационные SQL-запросы
-- Все запросы рассчитаны на схему из schema.sql и данные seed.sql.
-- Q10–Q12 выполняются в транзакции с откатом, чтобы не менять
-- демонстрационную базу при проверке.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q1. Выборка с условиями и сортировкой: проведённые и обработанные
-- обследования за 2026 год.
-- ---------------------------------------------------------------------
SELECT s.id,
       s.survey_date,
       st.code || ' — ' || st.name AS site,
       s.status,
       s.observer,
       s.weather
  FROM survey s
  JOIN site st ON st.id = s.site_id
 WHERE s.survey_date BETWEEN '2026-01-01' AND '2026-12-31'
   AND s.status IN ('проведено', 'обработано')
 ORDER BY s.survey_date DESC, s.id DESC;

-- ---------------------------------------------------------------------
-- Q2. Выборка с условиями и сортировкой: привлекательные участки
-- в радиусе 2500 м от ВПП.
-- ---------------------------------------------------------------------
SELECT st.code,
       st.name,
       ht.name AS habitat_type,
       st.area_ha,
       st.distance_to_runway_m,
       ht.attraction_level
  FROM site st
  JOIN habitat_type ht ON ht.id = st.habitat_type_id
 WHERE st.distance_to_runway_m <= 2500
   AND ht.attraction_level >= 4
   AND st.status = 'активен'
 ORDER BY st.distance_to_runway_m, st.code;

-- ---------------------------------------------------------------------
-- Q3. Соединение четырёх таблиц: встречи особо опасных видов
-- с привязкой к обследованию, участку и виду.
-- ---------------------------------------------------------------------
SELECT s.survey_date,
       st.name AS site,
       sp.name_ru AS species,
       sg.bird_count,
       sg.activity,
       sg.distance_m,
       sg.flight_height_m
  FROM sighting sg
  JOIN survey s   ON s.id = sg.survey_id
  JOIN site st    ON st.id = s.site_id
  JOIN species sp ON sp.id = sg.species_id
 WHERE sp.hazard_class = 1
   AND s.status IN ('обработано', 'закрыто')
 ORDER BY s.survey_date DESC, sg.bird_count DESC;

-- ---------------------------------------------------------------------
-- Q4. Соединение трёх таблиц: просроченные мероприятия с участками
-- и типами работ.
-- ---------------------------------------------------------------------
SELECT m.id,
       st.code,
       st.name AS site,
       mt.name AS measure,
       m.planned_date,
       m.responsible
  FROM measure m
  JOIN site st         ON st.id = m.site_id
  JOIN measure_type mt ON mt.id = m.measure_type_id
 WHERE m.status = 'запланировано'
   AND m.planned_date < '2026-12-08'
 ORDER BY m.planned_date, m.id;

-- ---------------------------------------------------------------------
-- Q5. Соединение трёх таблиц: обследования водоёмов во втором полугодии.
-- ---------------------------------------------------------------------
SELECT s.id,
       s.survey_date,
       st.name AS site,
       ht.name AS habitat_type,
       s.observer,
       s.status
  FROM survey s
  JOIN site st         ON st.id = s.site_id
  JOIN habitat_type ht ON ht.id = st.habitat_type_id
 WHERE ht.name = 'Водоём'
   AND s.survey_date >= '2026-06-01'
 ORDER BY s.survey_date;

-- ---------------------------------------------------------------------
-- Q6. Агрегирование и группировка: итоги по типам местообитаний,
-- у которых суммарная численность птиц превышает 500 особей.
-- ---------------------------------------------------------------------
SELECT ht.name AS habitat_type,
       COUNT(*) AS surveys,
       SUM(v.total_birds) AS total_birds,
       ROUND(AVG(v.total_birds), 1) AS avg_birds,
       ROUND(AVG(v.risk_index), 1) AS avg_risk
  FROM v_survey_summary v
  JOIN habitat_type ht ON ht.id = v.habitat_type_id
 WHERE v.status IN ('обработано', 'закрыто')
 GROUP BY ht.id
HAVING SUM(v.total_birds) > 500
 ORDER BY total_birds DESC;

-- ---------------------------------------------------------------------
-- Q7. Агрегирование и группировка: месячная динамика учёта.
-- ---------------------------------------------------------------------
SELECT strftime('%m', survey_date) AS month,
       COUNT(*) AS surveys,
       SUM(total_birds) AS birds,
       MAX(risk_index) AS max_risk,
       ROUND(AVG(risk_index), 1) AS avg_risk
  FROM v_survey_summary
 WHERE status IN ('обработано', 'закрыто')
   AND survey_date BETWEEN '2026-01-01' AND '2026-12-31'
 GROUP BY month
 ORDER BY month;

-- ---------------------------------------------------------------------
-- Q8. CTE: участки с риском выше среднего по последним обследованиям.
-- ---------------------------------------------------------------------
WITH last_survey AS (
    SELECT site_id, MAX(survey_date) AS last_date
      FROM survey
     WHERE status IN ('обработано', 'закрыто')
     GROUP BY site_id
),
site_risk AS (
    SELECT v.site_id, v.survey_date, v.risk_index, v.total_birds
      FROM v_survey_summary v
      JOIN last_survey ls
        ON ls.site_id = v.site_id
       AND ls.last_date = v.survey_date
),
avg_risk AS (
    SELECT AVG(risk_index) AS value FROM site_risk
)
SELECT st.code,
       st.name,
       sr.survey_date AS last_survey,
       sr.total_birds,
       sr.risk_index,
       ROUND((SELECT value FROM avg_risk), 1) AS average_risk
  FROM site_risk sr
  JOIN site st ON st.id = sr.site_id
 WHERE sr.risk_index > (SELECT value FROM avg_risk)
 ORDER BY sr.risk_index DESC;

-- ---------------------------------------------------------------------
-- Q9. Поиск отсутствующих связей: виды, которые не встречались
-- в последние 90 дней до контрольной даты.
-- ---------------------------------------------------------------------
SELECT sp.name_ru,
       sp.hazard_class,
       sp.is_protected
  FROM species sp
 WHERE NOT EXISTS (
       SELECT 1
         FROM sighting sg
         JOIN survey s ON s.id = sg.survey_id
        WHERE sg.species_id = sp.id
          AND s.survey_date >= date('2026-12-08', '-90 day')
 )
 ORDER BY sp.hazard_class, sp.name_ru;

-- ---------------------------------------------------------------------
-- Q10. Изменение данных: INSERT новой встречи (с откатом).
-- ---------------------------------------------------------------------
BEGIN;
INSERT INTO sighting (survey_id, species_id, bird_count, activity,
                      distance_m, flight_height_m, observed_at, notes)
VALUES (53, 1, 8, 'кормление', 900, 5, '10:15', 'Демонстрационная вставка');
SELECT last_insert_rowid() AS new_sighting_id;
ROLLBACK;

-- ---------------------------------------------------------------------
-- Q11. Изменение данных: UPDATE статуса обследования (с откатом).
-- Переход «запланировано → проведено» разрешён триггером.
-- ---------------------------------------------------------------------
BEGIN;
UPDATE survey
   SET status = 'проведено',
       updated_at = datetime('now', 'localtime')
 WHERE id = 49;
SELECT id, status, updated_at FROM survey WHERE id = 49;
ROLLBACK;

-- ---------------------------------------------------------------------
-- Q12. Изменение данных: DELETE отменённого обследования (с откатом).
-- ---------------------------------------------------------------------
BEGIN;
DELETE FROM survey WHERE id = 48;
SELECT changes() AS deleted_rows;
ROLLBACK;

-- ---------------------------------------------------------------------
-- Q13. Представление: десять обследований с наибольшим риском.
-- ---------------------------------------------------------------------
SELECT survey_id,
       survey_date,
       site_name,
       total_birds,
       species_count,
       max_hazard_class,
       risk_index
  FROM v_survey_summary
 ORDER BY risk_index DESC, survey_date DESC
 LIMIT 10;

-- ---------------------------------------------------------------------
-- Q14. Оконная функция: рейтинг типов местообитаний по численности.
-- ---------------------------------------------------------------------
WITH habitat AS (
    SELECT ht.name,
           SUM(v.total_birds) AS birds
      FROM v_survey_summary v
      JOIN habitat_type ht ON ht.id = v.habitat_type_id
     WHERE v.status IN ('обработано', 'закрыто')
     GROUP BY ht.id
)
SELECT name,
       birds,
       RANK() OVER (ORDER BY birds DESC) AS place
  FROM habitat
 ORDER BY place;

-- ---------------------------------------------------------------------
-- Q15. План выполнения запроса с составным индексом.
-- ---------------------------------------------------------------------
EXPLAIN QUERY PLAN
SELECT id
  FROM survey
 WHERE survey_date BETWEEN '2026-01-01' AND '2026-12-31'
   AND status = 'проведено'
 ORDER BY survey_date;
