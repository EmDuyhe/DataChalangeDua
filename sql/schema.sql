-- Cấu trúc theo sheet data_dictionary. Tên bảng và cột giữ nguyên như file Excel.
CREATE SCHEMA IF NOT EXISTS dua_growth;

CREATE TABLE IF NOT EXISTS dua_growth.users (
    user_id             text PRIMARY KEY,
    registered_at       timestamp NOT NULL,          -- giờ Việt Nam (UTC+7)
    acquisition_source  text NOT NULL,
    registration_device text NOT NULL,
    user_segment        text,                        -- tự khai, có thể trống
    region              text,                        -- tự khai
    experience_level    text                         -- tự khai, có thể trống
);

-- Một dòng = một người dùng có hoạt động học trong một ngày.
CREATE TABLE IF NOT EXISTS dua_growth.daily_attendance (
    user_id             text NOT NULL REFERENCES dua_growth.users (user_id),
    activity_date       date NOT NULL,
    learning_minutes    integer NOT NULL CHECK (learning_minutes > 0),
    lessons_completed   integer NOT NULL CHECK (lessons_completed >= 0),
    exercises_completed integer NOT NULL CHECK (exercises_completed >= 0),
    activity_device     text NOT NULL,
    main_topic          text NOT NULL,
    PRIMARY KEY (user_id, activity_date)
);
CREATE INDEX IF NOT EXISTS ix_daily_attendance_date
    ON dua_growth.daily_attendance (activity_date);

-- Một dòng = một ngày x nguồn x thiết bị. Không nối trực tiếp với daily_attendance.
CREATE TABLE IF NOT EXISTS dua_growth.acquisition_daily (
    date                    date NOT NULL,
    source                  text NOT NULL,
    device                  text NOT NULL,
    visit_sessions          integer NOT NULL CHECK (visit_sessions >= 0),
    signup_started_sessions integer NOT NULL CHECK (signup_started_sessions >= 0),
    PRIMARY KEY (date, source, device),
    CHECK (signup_started_sessions <= visit_sessions)
);

CREATE TABLE IF NOT EXISTS dua_growth.event_log (
    event_date  date PRIMARY KEY,
    event_area  text NOT NULL,
    description text NOT NULL
);
