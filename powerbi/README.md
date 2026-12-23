# Kết nối Power BI với data warehouse

Power BI Desktop không có connector DuckDB gốc. Cách dùng ở đây: `src/build_dwh.py` xuất các bảng mart ra
**Parquet** trong `powerbi/data/` (chỉ khi mọi kiểm tra đạt); Power BI đọc thư mục này. Không cần cài driver.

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
| dim_date | ngày | trục thời gian dùng chung |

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
