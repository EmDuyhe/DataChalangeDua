-- =============================================================================
-- sql/warehouse.sql  --  DUA Data Challenge #01 | DuckDB | stg -> core -> mart
--
-- src/build_dwh.py đăng ký 4 DataFrame (chỉ các cột nguồn cần dùng) thành
-- src_users, src_daily_attendance, src_acquisition_daily, src_event_log,
-- rồi chạy nguyên file này. Không có bước nào ngoài file này làm thay đổi dữ liệu.
-- =============================================================================

CREATE SCHEMA stg;
CREATE SCHEMA core;
CREATE SCHEMA mart;

-- =============================================================================
-- 1. STG: bản sao đã ép kiểu của nguồn, chưa áp quy tắc nghiệp vụ
-- =============================================================================
CREATE TABLE stg.users AS
SELECT
    CAST(user_id AS VARCHAR)               AS user_id,
    CAST(registered_at AS TIMESTAMP)       AS registered_at,
    CAST(acquisition_source AS VARCHAR)    AS acquisition_source,
    CAST(registration_device AS VARCHAR)   AS registration_device,
    CAST(user_segment AS VARCHAR)          AS user_segment,
    CAST(region AS VARCHAR)                AS region,
    CAST(experience_level AS VARCHAR)      AS experience_level
FROM src_users;

CREATE TABLE stg.daily_attendance AS
SELECT
    CAST(user_id AS VARCHAR)               AS user_id,
    CAST(activity_date AS DATE)            AS activity_date,
    CAST(learning_minutes AS INTEGER)      AS learning_minutes,
    CAST(lessons_completed AS INTEGER)     AS lessons_completed,
    CAST(exercises_completed AS INTEGER)   AS exercises_completed,
    CAST(activity_device AS VARCHAR)       AS activity_device,
    CAST(main_topic AS VARCHAR)            AS main_topic
FROM src_daily_attendance;

CREATE TABLE stg.acquisition_daily AS
SELECT
    CAST("date" AS DATE)                   AS "date",
    CAST(source AS VARCHAR)                AS source,
    CAST(device AS VARCHAR)                AS device,
    CAST(visit_sessions AS INTEGER)        AS visit_sessions,
    CAST(signup_started_sessions AS INTEGER) AS signup_started_sessions
FROM src_acquisition_daily;

CREATE TABLE stg.event_log AS
SELECT
    CAST(event_date AS DATE)               AS event_date,
    CAST(event_area AS VARCHAR)            AS event_area,
    CAST(description AS VARCHAR)           AS description
FROM src_event_log;

-- =============================================================================
-- 2. CORE
-- =============================================================================

-- 2.1 Tham số: mọi mốc thời gian trong SQL đọc từ đây, không gõ cứng ở nơi khác.
CREATE TABLE core.params (
    activity_start DATE NOT NULL,   -- ngày đầu tiên có dữ liệu học
    as_of          DATE NOT NULL    -- ngày cuối cùng của dữ liệu
);
INSERT INTO core.params VALUES (DATE '2026-10-01', DATE '2026-11-30');

-- 2.2 dim_date: ngày, tháng, tuần, thứ ISO
CREATE TABLE core.dim_date AS
SELECT
    CAST(d AS DATE)                              AS date_key,
    CAST(date_trunc('month', d) AS DATE)         AS month_start,
    strftime(d, '%Y-%m')                         AS month_label,
    CAST(date_trunc('week', d) AS DATE)          AS week_start,      -- thứ Hai (ISO)
    isoyear(d)                                   AS iso_year,
    week(d)                                      AS iso_week,
    isodow(d)                                    AS iso_dow,         -- 1 = thứ Hai ... 7 = Chủ nhật
    dayname(d)                                   AS day_name
FROM generate_series(DATE '2026-09-01', DATE '2026-12-31', INTERVAL 1 DAY) AS t(d);
ALTER TABLE core.dim_date ADD PRIMARY KEY (date_key);

-- 2.3 dim_user: 1 dòng/user
CREATE TABLE core.dim_user (
    user_id             VARCHAR   PRIMARY KEY,
    registered_at       TIMESTAMP NOT NULL,
    reg_date            DATE      NOT NULL,
    reg_month           DATE      NOT NULL,      -- ngày đầu tháng đăng ký
    acquisition_source  VARCHAR   NOT NULL,
    registration_device VARCHAR   NOT NULL,
    user_segment        VARCHAR   NOT NULL,
    region              VARCHAR   NOT NULL,
    experience_level    VARCHAR   NOT NULL
);
INSERT INTO core.dim_user
SELECT
    user_id,
    registered_at,
    CAST(registered_at AS DATE),
    CAST(date_trunc('month', registered_at) AS DATE),
    acquisition_source,
    registration_device,
    COALESCE(NULLIF(trim(user_segment), ''),     '(Không khai báo)'),
    region,
    COALESCE(NULLIF(trim(experience_level), ''), '(Không khai báo)')
FROM stg.users;

-- 2.4 dim_event
CREATE TABLE core.dim_event (
    event_date  DATE    NOT NULL,
    event_area  VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    PRIMARY KEY (event_date, event_area)
);
INSERT INTO core.dim_event
SELECT event_date, event_area, description FROM stg.event_log;

-- 2.5 fact_learning_day: 1 dòng = 1 user có học trong 1 ngày
CREATE TABLE core.fact_learning_day (
    user_id             VARCHAR NOT NULL REFERENCES core.dim_user (user_id),
    activity_date       DATE    NOT NULL,
    learning_minutes    INTEGER NOT NULL CHECK (learning_minutes > 0),
    lessons_completed   INTEGER NOT NULL CHECK (lessons_completed >= 0),
    exercises_completed INTEGER NOT NULL CHECK (exercises_completed >= 0),
    activity_device     VARCHAR,
    main_topic          VARCHAR,
    PRIMARY KEY (user_id, activity_date)
);
INSERT INTO core.fact_learning_day
SELECT user_id, activity_date, learning_minutes, lessons_completed,
       exercises_completed, activity_device, main_topic
FROM stg.daily_attendance;

-- 2.6 fact_acquisition_daily: 1 dòng = 1 ngày x nguồn x thiết bị
CREATE TABLE core.fact_acquisition_daily (
    acq_date                DATE    NOT NULL,
    source                  VARCHAR NOT NULL,
    device                  VARCHAR NOT NULL,
    visit_sessions          INTEGER NOT NULL CHECK (visit_sessions >= 0),
    signup_started_sessions INTEGER NOT NULL CHECK (signup_started_sessions >= 0),
    PRIMARY KEY (acq_date, source, device),
    CHECK (signup_started_sessions <= visit_sessions)
);
INSERT INTO core.fact_acquisition_daily
SELECT "date", source, device, visit_sessions, signup_started_sessions
FROM stg.acquisition_daily;

-- 2.7 fact_user_lifecycle: 1 dòng/user.
--   first_date    : ngày học đầu tiên (NULL nếu chưa từng học)
--   days_to_first : first_date - reg_date
--   days_1_6      : số ngày có học ở các ngày +1..+6 sau first_date (NULL nếu chưa từng học;
--                   chỉ đủ cửa sổ quan sát khi first_date <= as_of - 6)
--   3 cờ          : NULL nếu chưa đủ điều kiện quan sát
CREATE TABLE core.fact_user_lifecycle AS
WITH p AS (
    SELECT activity_start, as_of FROM core.params
),
first_day AS (                       -- grain: user
    SELECT user_id, MIN(activity_date) AS first_date
    FROM core.fact_learning_day
    GROUP BY user_id
),
after_first AS (                     -- grain: user (gộp từ user x ngày về user)
    SELECT
        f.user_id,
        COUNT(*) FILTER (WHERE l.activity_date - f.first_date BETWEEN 1 AND 6)  AS days_1_6,
        COUNT(*) FILTER (WHERE l.activity_date - f.first_date BETWEEN 7 AND 13) AS days_7_13
    FROM first_day f
    JOIN core.fact_learning_day l USING (user_id)
    GROUP BY f.user_id
)
SELECT
    u.user_id,
    u.reg_date,
    u.reg_month,
    f.first_date,
    f.first_date - u.reg_date                                   AS days_to_first,
    CASE WHEN f.first_date IS NOT NULL THEN a.days_1_6 END      AS days_1_6,
    CASE WHEN u.reg_date BETWEEN p.activity_start AND p.as_of - 7
         THEN f.first_date IS NOT NULL AND f.first_date - u.reg_date <= 7
    END                                                         AS activated_d7,
    CASE WHEN f.first_date IS NOT NULL AND f.first_date <= p.as_of - 6
         THEN a.days_1_6 > 0
    END                                                         AS returned_d1_6,
    CASE WHEN f.first_date IS NOT NULL AND f.first_date <= p.as_of - 13
         THEN a.days_7_13 > 0
    END                                                         AS returned_d7_13
FROM core.dim_user u
CROSS JOIN p
LEFT JOIN first_day   f ON f.user_id = u.user_id
LEFT JOIN after_first a ON a.user_id = u.user_id;
ALTER TABLE core.fact_user_lifecycle ADD PRIMARY KEY (user_id);

-- =============================================================================
-- 3. MART
-- =============================================================================

-- 3.1 kpi_monthly: 1 dòng/tháng (từ tháng activity_start đến tháng as_of).
--   * signups, d7_*, r1_6_*, r7_13_*: gộp theo THÁNG ĐĂNG KÝ.
--   * learners (MAU), learning_days, avg_minutes: theo tháng có hoạt động học.
--   * avg_minutes = tổng phút / số ngày học (user-ngày).
--   Mỗi CTE ở grain tháng rồi mới nối.
CREATE VIEW mart.kpi_monthly AS
WITH months AS (
    SELECT DISTINCT d.month_start AS month
    FROM core.dim_date d, core.params p
    WHERE d.date_key BETWEEN CAST(date_trunc('month', p.activity_start) AS DATE) AND p.as_of
),
signups AS (
    SELECT reg_month AS month, COUNT(*) AS signups
    FROM core.dim_user
    GROUP BY reg_month
),
cohort AS (
    SELECT
        reg_month AS month,
        COUNT(activated_d7)                          AS d7_eligible,
        COUNT(*) FILTER (WHERE activated_d7)         AS d7_activated,
        COUNT(returned_d1_6)                         AS r1_6_eligible,
        COUNT(*) FILTER (WHERE returned_d1_6)        AS r1_6_returned,
        COUNT(returned_d7_13)                        AS r7_13_eligible,
        COUNT(*) FILTER (WHERE returned_d7_13)       AS r7_13_returned
    FROM core.fact_user_lifecycle
    GROUP BY reg_month
),
activity AS (
    SELECT
        CAST(date_trunc('month', activity_date) AS DATE) AS month,
        COUNT(DISTINCT user_id)                          AS learners,
        COUNT(*)                                         AS learning_days,
        SUM(learning_minutes)                            AS total_minutes
    FROM core.fact_learning_day
    GROUP BY 1
)
SELECT
    m.month,
    COALESCE(s.signups, 0)                                   AS signups,
    c.d7_activated  * 1.0 / NULLIF(c.d7_eligible, 0)         AS d7_rate,
    COALESCE(c.d7_eligible, 0)                               AS d7_eligible,
    COALESCE(c.d7_activated, 0)                              AS d7_activated,
    COALESCE(a.learners, 0)                                  AS learners,
    COALESCE(a.learning_days, 0)                             AS learning_days,
    a.total_minutes * 1.0 / NULLIF(a.learning_days, 0)       AS avg_minutes,
    c.r1_6_returned * 1.0 / NULLIF(c.r1_6_eligible, 0)       AS r1_6_rate,
    COALESCE(c.r1_6_eligible, 0)                             AS r1_6_eligible,
    COALESCE(c.r1_6_returned, 0)                             AS r1_6_returned,
    c.r7_13_returned * 1.0 / NULLIF(c.r7_13_eligible, 0)     AS r7_13_rate,
    COALESCE(c.r7_13_eligible, 0)                            AS r7_13_eligible,
    COALESCE(c.r7_13_returned, 0)                            AS r7_13_returned
FROM months m
LEFT JOIN signups  s ON s.month = m.month
LEFT JOIN cohort   c ON c.month = m.month
LEFT JOIN activity a ON a.month = m.month;

-- 3.2 daily_trend: 1 dòng/ngày từ đầu dim_date đến as_of.
--   Nhiều sự kiện cùng ngày được gộp thành 1 chuỗi để giữ grain ngày.
CREATE VIEW mart.daily_trend AS
WITH su AS (
    SELECT reg_date AS d, COUNT(*) AS signups FROM core.dim_user GROUP BY reg_date
),
act AS (
    SELECT activity_date AS d,
           COUNT(*)                                          AS dau,
           COUNT(*) FILTER (WHERE activity_device = 'Mobile') AS dau_mobile
    FROM core.fact_learning_day
    GROUP BY activity_date
),
ev AS (
    SELECT event_date AS d,
           string_agg(event_area,  ' | ' ORDER BY event_area) AS event_area,
           string_agg(description, ' | ' ORDER BY event_area) AS event_description
    FROM core.dim_event
    GROUP BY event_date
)
SELECT
    dd.date_key                       AS date,
    dd.iso_dow,
    dd.day_name,
    COALESCE(su.signups, 0)           AS signups,
    COALESCE(act.dau, 0)              AS dau,
    COALESCE(act.dau_mobile, 0)       AS dau_mobile,
    ev.event_area,
    ev.event_description
FROM core.dim_date dd
CROSS JOIN core.params p
LEFT JOIN su  ON su.d  = dd.date_key
LEFT JOIN act ON act.d = dd.date_key
LEFT JOIN ev  ON ev.d  = dd.date_key
WHERE dd.date_key <= p.as_of;

-- 3.3 quality: lưu tử và mẫu, không lưu tỷ lệ (tỷ lệ tính lại khi gộp nhóm).
CREATE VIEW mart.quality AS
SELECT
    u.reg_month,
    u.acquisition_source                          AS source,
    u.registration_device                         AS device,
    u.user_segment                                AS segment,
    u.experience_level                            AS experience,
    u.region,
    COUNT(*)                                      AS users,
    COUNT(l.activated_d7)                         AS d7_eligible,
    COUNT(*) FILTER (WHERE l.activated_d7)        AS d7_activated
FROM core.dim_user u
JOIN core.fact_user_lifecycle l USING (user_id)   -- cùng grain: 1 dòng/user
GROUP BY ALL;

-- 3.4 first_week_behaviour: nhóm theo số ngày quay lại trong +1..+6 (chặn trên 4).
--   Chỉ tính user đã đủ cửa sổ quan sát D7-13 (returned_d7_13 không NULL).
CREATE VIEW mart.first_week_behaviour AS
SELECT
    LEAST(days_1_6, 4)                            AS first_week_days,
    COUNT(*)                                      AS users,
    COUNT(*) FILTER (WHERE returned_d7_13)        AS returned,
    AVG(CAST(returned_d7_13 AS INTEGER))          AS r7_13_rate
FROM core.fact_user_lifecycle
WHERE returned_d7_13 IS NOT NULL
GROUP BY 1;

-- 3.5 learner_mix: người học mỗi tháng, chia 3 loại (loại trừ nhau, ưu tiên theo thứ tự):
--   'Đăng ký mới'            : đăng ký trong chính tháng đó
--   'Học tiếp từ tháng trước': không phải mới, và có học ở tháng liền trước
--   'Đăng ký trước, nay mới học': còn lại (với dữ liệu hiện có, tất cả đều học lần đầu trong tháng đó)
CREATE VIEW mart.learner_mix AS
WITH user_month AS (                              -- grain: user x tháng học
    SELECT DISTINCT
        user_id,
        CAST(date_trunc('month', activity_date) AS DATE) AS month
    FROM core.fact_learning_day
),
classified AS (
    SELECT
        cur.month,
        CASE
            WHEN u.reg_month = cur.month THEN 'Đăng ký mới'
            WHEN prev.user_id IS NOT NULL THEN 'Học tiếp từ tháng trước'
            ELSE 'Đăng ký trước, nay mới học'
        END AS learner_type
    FROM user_month cur
    JOIN core.dim_user u ON u.user_id = cur.user_id
    LEFT JOIN user_month prev
           ON prev.user_id = cur.user_id
          AND prev.month = CAST(cur.month - INTERVAL 1 MONTH AS DATE)
),
spine AS (                                        -- đủ 3 loại cho mỗi tháng, kể cả khi = 0
    SELECT DISTINCT month FROM user_month
),
types AS (
    SELECT * FROM (VALUES ('Đăng ký mới', 1), ('Học tiếp từ tháng trước', 2), ('Đăng ký trước, nay mới học', 3)) t(learner_type, sort_order)
)
SELECT
    s.month,
    t.learner_type,
    COUNT(c.month) AS learners
FROM spine s
CROSS JOIN types t
LEFT JOIN classified c ON c.month = s.month AND c.learner_type = t.learner_type
GROUP BY s.month, t.learner_type, t.sort_order
ORDER BY s.month, t.sort_order;

-- 3.6 signup_funnel_daily: ngày x thiết bị.
--   Phễu (visits, started) và đăng ký thật (signups) đều được gộp về date x device
--   TRƯỚC khi nối; chỉ lấy khoảng ngày mà acquisition_daily bao phủ (activity_start..as_of).
CREATE VIEW mart.signup_funnel_daily AS
WITH funnel AS (
    SELECT acq_date AS date, device,
           CAST(SUM(visit_sessions) AS BIGINT)          AS visits,   -- BIGINT: SUM mặc định là HUGEINT, Power BI không đọc tốt
           CAST(SUM(signup_started_sessions) AS BIGINT) AS started
    FROM core.fact_acquisition_daily
    GROUP BY acq_date, device
),
su AS (
    SELECT reg_date AS date, registration_device AS device, COUNT(*) AS signups
    FROM core.dim_user
    GROUP BY reg_date, registration_device
)
SELECT
    COALESCE(f.date, s.date)       AS date,
    COALESCE(f.device, s.device)   AS device,
    COALESCE(f.visits, 0)          AS visits,
    COALESCE(f.started, 0)         AS started,
    COALESCE(s.signups, 0)         AS signups
FROM funnel f
FULL JOIN su s ON s.date = f.date AND s.device = f.device
CROSS JOIN core.params p
WHERE COALESCE(f.date, s.date) BETWEEN p.activity_start AND p.as_of;

-- =============================================================================
-- 4. MART cho dashboard 5 trang (powerbi/DUA_Dashboard.pbip)
-- =============================================================================

-- 4.1 Các đợt đáng chú ý trong tháng 11. Danh sách được chọn SAU khi xem số liệu
--     (mô tả, không phải kiểm định); đổi mốc thời gian chỉ cần sửa ở đây.
CREATE TABLE core.dim_wave (
    wave_order INTEGER PRIMARY KEY,
    wave       VARCHAR NOT NULL,
    start_date DATE    NOT NULL,
    end_date   DATE    NOT NULL,
    is_peak    BOOLEAN NOT NULL      -- true = đợt đăng ký cao điểm
);
INSERT INTO core.dim_wave VALUES
    (3, '5–6/11',              DATE '2026-11-05', DATE '2026-11-06', true),
    (4, '11–12/11',            DATE '2026-11-11', DATE '2026-11-12', true),
    (5, '17–18/11 (lỗi mobile)', DATE '2026-11-17', DATE '2026-11-18', false),
    (6, '23–24/11',            DATE '2026-11-23', DATE '2026-11-24', true);

-- 4.2 dim_date kèm nhãn tháng, tuần và đợt
CREATE VIEW mart.dim_date AS
SELECT
    d.*,
    'T' || month(d.date_key)                         AS month_vn,
    strftime(d.week_start, '%d/%m')                  AS week_label,
    COALESCE(w.wave, CASE d.month_label
        WHEN '2026-10' THEN 'Tháng 10'
        WHEN '2026-11' THEN 'Ngày khác T11'
        ELSE 'Ngoài kỳ' END)                         AS wave,
    COALESCE(w.wave_order, CASE d.month_label
        WHEN '2026-10' THEN 1 WHEN '2026-11' THEN 2 ELSE 9 END) AS wave_order,
    COALESCE(w.is_peak, false)                       AS is_peak,
    CASE d.iso_dow WHEN 7 THEN 'CN' ELSE 'Thứ ' || (d.iso_dow + 1) END AS weekday_vn,
    -- cửa sổ D7 [ngày ĐK, +7] và cửa sổ quay lại [ngày học đầu +1, +6] có chạm sự cố mobile không
    d.date_key BETWEEN i.start_date - 7 AND i.end_date     AS d7_hit,
    d.date_key BETWEEN i.start_date - 6 AND i.end_date - 1 AS r16_hit
FROM core.dim_date d
CROSS JOIN (SELECT start_date, end_date FROM core.dim_wave WHERE wave_order = 5) i   -- sự cố 17–18/11
LEFT JOIN core.dim_wave w ON d.date_key BETWEEN w.start_date AND w.end_date;

-- 4.3 cohort_daily: ngày đăng ký x nguồn x thiết bị. Chỉ lưu tử và mẫu, tỷ lệ tính bằng measure.
CREATE VIEW mart.cohort_daily AS
SELECT
    u.reg_date,
    u.acquisition_source                       AS source,
    u.registration_device                      AS device,
    COUNT(*)                                   AS users,
    COUNT(l.activated_d7)                      AS d7_eligible,
    COUNT(*) FILTER (WHERE l.activated_d7)     AS d7_activated,
    COUNT(l.returned_d1_6)                     AS r1_6_eligible,
    COUNT(*) FILTER (WHERE l.returned_d1_6)    AS r1_6_returned,
    COUNT(l.returned_d7_13)                    AS r7_13_eligible,
    COUNT(*) FILTER (WHERE l.returned_d7_13)   AS r7_13_returned
FROM core.dim_user u
JOIN core.fact_user_lifecycle l USING (user_id)
GROUP BY ALL;

-- 4.4 acquisition_source_daily: phễu theo ngày x nguồn x thiết bị (gộp trước khi nối)
CREATE VIEW mart.acquisition_source_daily AS
WITH su AS (
    SELECT reg_date AS date, acquisition_source AS source, registration_device AS device,
           COUNT(*) AS signups
    FROM core.dim_user GROUP BY ALL
)
SELECT
    COALESCE(f.acq_date, s.date)               AS date,
    COALESCE(f.source, s.source)               AS source,
    COALESCE(f.device, s.device)               AS device,
    COALESCE(f.visit_sessions, 0)              AS visits,
    COALESCE(f.signup_started_sessions, 0)     AS started,
    COALESCE(s.signups, 0)                     AS signups
FROM core.fact_acquisition_daily f
FULL JOIN su s ON s.date = f.acq_date AND s.source = f.source AND s.device = f.device
CROSS JOIN core.params p
WHERE COALESCE(f.acq_date, s.date) BETWEEN p.activity_start AND p.as_of;

-- 4.5 first_learning_daily: theo NGÀY HỌC ĐẦU TIÊN (khác cohort_daily: theo ngày đăng ký).
--   Chỉ người đăng ký từ activity_start để ngày học đầu không bị cắt.
CREATE VIEW mart.first_learning_daily AS
SELECT
    l.first_date,
    l.reg_month,
    COUNT(*)                                   AS starters,
    COUNT(l.returned_d1_6)                     AS r1_6_eligible,
    COUNT(*) FILTER (WHERE l.returned_d1_6)    AS r1_6_returned
FROM core.fact_user_lifecycle l
CROSS JOIN core.params p
WHERE l.first_date IS NOT NULL AND l.reg_date >= p.activity_start
GROUP BY ALL;

-- 4.6 learning_frequency: tháng x số ngày học trong tháng của mỗi người
CREATE VIEW mart.learning_frequency AS
WITH um AS (
    SELECT user_id, CAST(date_trunc('month', activity_date) AS DATE) AS month, COUNT(*) AS n
    FROM core.fact_learning_day GROUP BY ALL
)
SELECT
    month,
    CASE WHEN n = 1 THEN '1 ngày' WHEN n = 2 THEN '2 ngày' WHEN n <= 4 THEN '3–4 ngày'
         WHEN n <= 7 THEN '5–7 ngày' ELSE '8+ ngày' END          AS bucket,
    CASE WHEN n = 1 THEN 1 WHEN n = 2 THEN 2 WHEN n <= 4 THEN 3
         WHEN n <= 7 THEN 4 ELSE 5 END                           AS bucket_order,
    COUNT(*)                                                     AS learners
FROM um GROUP BY ALL;

-- =============================================================================
-- 5. MART bổ sung: ý tưởng lấy từ các sheet phân tích trong Excel, số tính lại từ 4 sheet gốc
-- =============================================================================

-- 5.1 d7_incident: D7 của T10, T11 ngoài sự cố và nhóm ĐK có cửa sổ 7 ngày chạm sự cố (sheet overview, weekly_quality)
CREATE VIEW mart.d7_incident AS
SELECT
    CASE WHEN l.reg_month = DATE '2026-10-01' THEN 'T10'
         WHEN d.d7_hit THEN 'ĐK 10–18/11' ELSE 'T11 còn lại' END AS label,
    CASE WHEN l.reg_month = DATE '2026-10-01' THEN 1 WHEN d.d7_hit THEN 3 ELSE 2 END AS label_order,
    COUNT(l.activated_d7)                      AS d7_eligible,
    COUNT(*) FILTER (WHERE l.activated_d7)     AS d7_activated
FROM core.fact_user_lifecycle l
JOIN mart.dim_date d ON d.date_key = l.reg_date
WHERE l.activated_d7 IS NOT NULL
GROUP BY ALL;

-- 5.2 d7_spread: chênh lệch D7 giữa nhóm cao nhất và thấp nhất của từng đặc điểm.
--     Chỉ xét nhóm có khai báo và đủ 100 người (sheet region_analysis, experience_analysis, segment_growth)
CREATE VIEW mart.d7_spread AS
WITH base AS (
    SELECT u.*, l.activated_d7 FROM core.dim_user u JOIN core.fact_user_lifecycle l USING (user_id)
    WHERE l.activated_d7 IS NOT NULL
),
lv AS (
    SELECT 'Kênh' AS trait, acquisition_source AS level, COUNT(*) AS n, AVG(CAST(activated_d7 AS INTEGER)) AS d7 FROM base GROUP BY 2
    UNION ALL SELECT 'Thiết bị',   registration_device, COUNT(*), AVG(CAST(activated_d7 AS INTEGER)) FROM base GROUP BY 2
    UNION ALL SELECT 'Nhóm người dùng', user_segment,   COUNT(*), AVG(CAST(activated_d7 AS INTEGER)) FROM base GROUP BY 2
    UNION ALL SELECT 'Trình độ',   experience_level,    COUNT(*), AVG(CAST(activated_d7 AS INTEGER)) FROM base GROUP BY 2
    UNION ALL SELECT 'Khu vực',    region,              COUNT(*), AVG(CAST(activated_d7 AS INTEGER)) FROM base GROUP BY 2
)
SELECT trait, (MAX(d7) - MIN(d7)) * 100 AS spread_points,
       arg_max(level, d7) AS best_level, MAX(d7) AS best_d7, arg_min(level, d7) AS worst_level, MIN(d7) AS worst_d7
FROM lv WHERE n >= 100 AND level <> '(Không khai báo)'
GROUP BY trait;

-- 5.3 start_delay: số ngày từ đăng ký đến buổi học đầu; -1 = chưa học trong 7 ngày (sheet overview)
CREATE VIEW mart.start_delay AS
SELECT u.acquisition_source AS source, u.registration_device AS device,
       CASE WHEN l.activated_d7 THEN l.days_to_first ELSE -1 END AS delay_days,
       COUNT(*) AS users
FROM core.fact_user_lifecycle l JOIN core.dim_user u USING (user_id)
WHERE l.activated_d7 IS NOT NULL
GROUP BY ALL;

-- 5.4 first_topic: chủ đề của buổi học đầu theo trình độ tự khai (sheet experience_analysis)
CREATE VIEW mart.first_topic AS
SELECT u.experience_level AS experience,
       CASE u.experience_level WHEN 'Chưa có nền tảng' THEN 1 WHEN 'Cơ bản' THEN 2 WHEN 'Đã có kinh nghiệm' THEN 3 ELSE 4 END AS experience_order,
       f.main_topic AS topic,
       CASE f.main_topic WHEN 'Data Fundamentals' THEN 1 WHEN 'Excel' THEN 2 WHEN 'SQL' THEN 3
                         WHEN 'Power BI' THEN 4 ELSE 5 END AS topic_order,
       COUNT(*) AS learners
FROM core.fact_user_lifecycle l
JOIN core.fact_learning_day f ON f.user_id = l.user_id AND f.activity_date = l.first_date
JOIN core.dim_user u ON u.user_id = l.user_id
GROUP BY ALL;

-- 5.5 month_retention: người học tháng 10, trong đó còn học tháng 11 (sheet segment_growth)
CREATE VIEW mart.month_retention AS
WITH um AS (SELECT DISTINCT user_id, month(activity_date) AS m FROM core.fact_learning_day)
SELECT u.acquisition_source AS source, COUNT(*) AS learners_t10, COUNT(n.user_id) AS still_t11
FROM um o JOIN core.dim_user u USING (user_id)
LEFT JOIN um n ON n.user_id = o.user_id AND n.m = 11
WHERE o.m = 10
GROUP BY ALL;
