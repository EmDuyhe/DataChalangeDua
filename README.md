# DataChalangeDua

DUA Data Challenge #01 – User Growth Analysis. Giai đoạn hiện tại: chuyển dữ liệu Excel sang PostgreSQL.

## Cấu trúc

```
data/raw/        file Excel gốc
docs/            đề bài (Word)
sql/schema.sql   định nghĩa bảng
src/config.py    đường dẫn, mô tả bảng, cấu hình kết nối
src/extract.py   đọc và kiểm tra Excel
src/load.py      tạo database, nạp dữ liệu
main.py          điểm chạy chính
```

## Cách chạy

1. Cài thư viện: `pip install -r requirements.txt`
2. Sao chép `.env.example` thành `.env`, điền `PGPASSWORD`.
3. Bật PostgreSQL (PowerShell quyền Administrator): `Start-Service postgresql-x64-18`
4. Kiểm tra Excel, chưa cần database: `python main.py --check`
5. Nạp lần đầu: `python main.py --create-db`. Các lần sau: `python main.py`

Mỗi lần nạp sẽ thay toàn bộ dữ liệu trong 4 bảng. Nếu có lỗi, dữ liệu cũ được giữ nguyên.

## Bảng (schema `dua_growth`)

| Bảng | Một dòng là | Khóa chính |
|---|---|---|
| `users` | một tài khoản | `user_id` |
| `daily_attendance` | một người dùng có học trong một ngày | `user_id, activity_date` |
| `acquisition_daily` | một ngày × nguồn × thiết bị | `date, source, device` |
| `event_log` | một sự kiện bối cảnh | `event_date` |

- `daily_attendance.user_id` tham chiếu `users.user_id`.
- Không nối trực tiếp `daily_attendance` với `acquisition_daily`; tổng hợp trước rồi mới đối chiếu.
- `registered_at` là giờ Việt Nam, lưu không kèm múi giờ.
- `schema.sql` dùng `IF NOT EXISTS`: sửa cột của bảng đã tạo thì phải tự `ALTER` hoặc xóa bảng trước.
