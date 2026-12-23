// Power Query (M) cho Power BI Desktop -- đọc các file Parquet do src/build_dwh.py xuất ra.
//
// CÁCH DÙNG
//  1. Power BI Desktop: Home > Transform data > Home > Manage Parameters > New Parameter
//       Name = DataFolder, Type = Text, Current Value = đường dẫn thư mục powerbi\data (có dấu \ cuối), ví dụ:
//       C:\Users\Admin\OneDrive\Máy tính\Intern Project\DataChalangeDua\powerbi\data\
//  2. Home > New Source > Blank Query > Advanced Editor. Dán MỘT khối bên dưới cho mỗi bảng, đặt tên query
//     trùng tên bảng (kpi_monthly, daily_trend, ...). Rồi Close & Apply.
//  3. Về sau chỉ cần chạy lại build_dwh.py, rồi bấm Refresh trong Power BI.
//
// Khối chung cho mọi bảng (đổi "kpi_monthly" thành tên bảng tương ứng):
//
//   let
//       Source = Parquet.Document(File.Contents(DataFolder & "kpi_monthly.parquet"))
//   in
//       Source
//
// Các tên bảng: kpi_monthly, daily_trend, quality, first_week_behaviour, learner_mix,
//               signup_funnel_daily, dim_date
// Bảng thêm cho DUA_Dashboard.pbip: cohort_daily, acquisition_source_daily, first_learning_daily, learning_frequency,
//   d7_incident, d7_spread, start_delay, first_topic, month_retention
//
// --- Hoặc nạp cả 7 bảng bằng MỘT query trả về bảng gồm Name + Data (rồi tách thành query riêng) ---
let
    Tables = {"kpi_monthly", "daily_trend", "quality", "first_week_behaviour",
              "learner_mix", "signup_funnel_daily", "dim_date"},
    Loaded = List.Transform(Tables, (n) => [Name = n, Data = Parquet.Document(File.Contents(DataFolder & n & ".parquet"))]),
    Result = Table.FromRecords(Loaded)
in
    Result
