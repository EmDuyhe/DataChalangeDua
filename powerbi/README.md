# Kết nối Power BI với data warehouse

Power BI Desktop không có connector DuckDB gốc. Cách dùng ở đây: `src/build_dwh.py` xuất các bảng mart ra
**Parquet** trong `powerbi/data/` (chỉ khi mọi kiểm tra đạt); Power BI đọc thư mục này. Không cần cài driver.

## Dashboard 5 trang
Mở `DUA_Dashboard.pbip` (dạng project; cần giữ cùng hai thư mục `DUA_Dashboard.Report` và
`DUA_Dashboard.SemanticModel`). Nếu số liệu trống, bấm **Refresh**. Trang: Tổng quan, Xu hướng, Chất lượng,
Duy trì học tập, Biến động & T12. Đổi máy hoặc thư mục thì sửa tham số `DataFolder`.
Danh sách đợt nằm ở `core.dim_wave` trong `sql/warehouse.sql`; các đợt được chọn sau khi xem số liệu.
Tháng báo cáo nằm ở measure `Tháng BC`; vài tiêu đề và mục tiêu là chữ cố định cho kỳ 11/2026.

## Cập nhật dữ liệu
```
.venv\Scripts\python src/build_dwh.py DUA_Data_Challenge_01_User_Growth.xlsx
```
Rồi trong Power BI bấm **Refresh**. Nên đóng Power BI hoặc chờ refresh xong trước khi build lại, vì file đang
mở có thể bị khóa.

## Nối lần đầu
Xem hướng dẫn đầu file [queries.m](queries.m): tạo tham số `DataFolder`, rồi nạp 7 bảng.

| File | Grain | Dùng cho |
|---|---|---|
| kpi_monthly | tháng | thẻ KPI tháng 10 / 11 |
| daily_trend | ngày | xu hướng đăng ký, DAU, sự kiện |
| quality | tháng ĐK x nguồn x thiết bị x segment x experience x region | chất lượng tăng trưởng |
| first_week_behaviour | số ngày quay lại +1..+6 (0..4) | hành vi tuần đầu |
| learner_mix | tháng x loại người học | cơ cấu người học |
| signup_funnel_daily | ngày x thiết bị | phễu truy cập → bắt đầu → đăng ký |
| dim_date | ngày | trục thời gian dùng chung, kèm nhãn tháng, tuần, đợt (`wave`) |
| cohort_daily | ngày đăng ký x nguồn x thiết bị | D7, quay lại ngày 1–6 và 7–13 theo ngày/đợt/kênh |
| acquisition_source_daily | ngày x nguồn x thiết bị | phễu theo kênh |
| first_learning_daily | ngày học đầu x tháng đăng ký | quay lại theo ngày bắt đầu học |
| learning_frequency | tháng x nhóm số ngày học | tần suất học |
| d7_incident | nhóm đăng ký | D7 của T10, T11 còn lại và nhóm ĐK 10–18/11 (7 ngày đầu chạm sự cố mobile) |
| d7_spread | đặc điểm | chênh lệch D7 giữa nhóm cao nhất và thấp nhất (nhóm từ 100 người) |
| start_delay | nguồn x thiết bị x số ngày | số ngày từ đăng ký đến buổi học đầu (-1: chưa học trong 7 ngày) |
| first_topic | trình độ x chủ đề | chủ đề buổi học đầu |
| month_retention | nguồn | người học T10 còn học T11 |

## Mô hình
- `dim_date[date_key]` 1 → nhiều `daily_trend[date]` và `signup_funnel_daily[date]` (một chiều).
- Các bảng theo tháng (`kpi_monthly`, `learner_mix`, `quality`) để độc lập, hoặc nối qua một bảng tháng riêng.
  Đừng nối thẳng với `dim_date`, vì khi đó quan hệ là nhiều-nhiều.
- Các bảng mart không nối trực tiếp với nhau ở cấp dòng, vì grain khác nhau.

## Measure DAX
`quality` chỉ lưu tử và mẫu, nên tỷ lệ phải là measure, không cộng/trung bình cột:
```
D7 rate = DIVIDE(SUM(quality[d7_activated]), SUM(quality[d7_eligible]))
Funnel: started rate = DIVIDE(SUM(signup_funnel_daily[started]), SUM(signup_funnel_daily[visits]))
Funnel: signup rate  = DIVIDE(SUM(signup_funnel_daily[signups]), SUM(signup_funnel_daily[started]))
```
Hãy hiển thị kèm cỡ mẫu (`d7_eligible`) khi so sánh nhóm nhỏ.

## Muốn kết nối trực tiếp tới file .duckdb?
Cần cài **DuckDB ODBC driver** (cần quyền admin), tạo DSN trỏ tới `dua_edu.duckdb` ở chế độ read-only,
rồi dùng Get Data > ODBC. Bất tiện hơn: build lại sẽ xóa file `.duckdb`, nên Power BI giữ kết nối sẽ làm build lỗi.
