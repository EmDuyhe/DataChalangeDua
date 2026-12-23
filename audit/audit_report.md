# Báo cáo rà soát độc lập – Data Challenge #01 User Growth

Ngày rà soát: 23/12/2026. Reviewer chỉ đọc; không sửa file gốc. Mã kiểm tra và log nằm trong `audit/` (cách chạy lại ở Phụ lục E).

**Đầu vào đã đọc:** đề bài (.docx), workbook (.xlsx, bản sửa 23/12 02:27), `sql/warehouse.sql`, `src/build_dwh.py`, `powerbi/Dashboard.pbix`, 7 file Parquet trong `powerbi/data/`.
**Đầu vào không có:** báo cáo Notion hoặc bất kỳ file `.md` phân tích nào (chỉ có README kỹ thuật). Phần "luận điểm chính" và H1–H9 lấy từ nội dung bạn giao, tôi coi mỗi ý là giả thuyết cần kiểm.
**Giới hạn:** (1) `DataModel` của file .pbix là nhị phân nén, tôi không đọc được quan hệ và measure bên trong; (2) dữ liệu là mô phỏng; (3) các phép loại trừ tôi chạy ở Mục 3 là **thăm dò**, không phải kiểm định đã đăng ký trước.

---

## 1. Kết luận tổng

**Chưa nộp được.** Có hai lý do độc lập, mỗi lý do đủ để chưa nộp.

1. **Chưa có sản phẩm nộp.** Dashboard là một trang trống (0 visual), và không có báo cáo Notion. Đề bài chấm 15 điểm cho trực quan hóa và 15 điểm cho giải pháp khả thi, và cả hai đều chưa có chỗ để chấm.
2. **Luận điểm chính "T11 tăng mạnh về số lượng nhưng tỷ lệ bắt đầu học và quay lại đều giảm" đúng về số học nhưng sai về bản chất.** Số liệu tính lại khớp 100% với workbook và warehouse. Nhưng mức giảm không phải xu hướng cả tháng. Nó dồn vào nhóm đăng ký 10–18/11, tức nhóm đợt tăng đột biến 11–12/11 cộng sự cố 17–18/11. Khi loại các user có cửa sổ quan sát chạm sự cố, D7 T11 là 56,4% so với 56,9% của T10 (p = 0,81), và quay lại D1-6 là 72,6% so với 73,2% (p = 0,80). Mục tiêu T12 "D7 57%, D1-6 73%" là đúng mức T10, nên nếu mức giảm chỉ là cục bộ thì mục tiêu này không đòi cải thiện gì, còn nếu là cấu trúc thì chưa có cơ chế nào để đạt.

**Điểm mạnh cần giữ:** toàn bộ số liệu lõi tái lập được từ 4 sheet gốc; cửa sổ quan sát D7/D1-6/D7-13 đặt cố định và NULL đúng chỗ chưa đủ điều kiện; nhóm theo tháng đăng ký; không nối trực tiếp bảng khác grain; workbook tự cảnh báo bias cắt dữ liệu và dùng hiệu chỉnh Holm ở `interaction_check`.

**Hướng đi mạnh hơn mà dữ liệu cho phép** (chi tiết ở Phụ lục D): bài toán không phải "chất lượng giảm" mà là **chất lượng khác nhau rất xa giữa các kênh và các đợt chiến dịch**. Đợt 23/11 (Community) mang 174 đăng ký với D7 64,4%. Đợt 11–12/11 (do Facebook dẫn) mang 338 đăng ký với D7 33,4%. TikTok luôn thấp (D7 khoảng 34%). Đó là phát hiện hành động được, và không phụ thuộc vào việc T11 "giảm" hay không.

---

## 2. Bảng lỗi

### Nghiêm trọng

| # | Vị trí | Bằng chứng | Ảnh hưởng | Cách sửa |
|---|---|---|---|---|
| N1 | `powerbi/Dashboard.pbix` | Cấu trúc file: `Report/definition/pages/` chỉ có 1 trang "Page 1", không có thư mục `visuals`. Mô hình nạp 7 bảng, chưa có trang nào. | 5 nhóm dashboard theo đề đều **Chưa**; mất toàn bộ điểm trực quan hóa. | Dựng 5 nhóm (Phụ lục A) trên các bảng mart có sẵn. |
| N2 | Không có file báo cáo | Không tìm thấy `.md`, `.docx`, `.pdf` phân tích; đề bài yêu cầu 1 link Notion. | 5 mục báo cáo (kết luận, phát hiện, vấn đề, giải pháp, mục tiêu T12) đều **Chưa**; Q3 gần như không có. | Viết báo cáo; dùng nhận định đã có trong các sheet làm nguyên liệu nhưng sửa theo mục này. |
| N3 | Luận điểm chính và H2/H9 | D7 theo tuần đăng ký: 57,1 / 62,6 / 55,9 / 52,5 / 55,1 / 52,3 / **44,1** / 57,9 / 64,4%. Chỉ tuần 9–15/11 thấp bất thường, tuần 23–29/11 cao hơn T10. Loại user có cửa sổ [reg, reg+7] chạm 17–18/11 (ĐK 10–18/11, 630 user): D7 T11 = 56,4% (n = 997) vs T10 56,9%, p = 0,81. Loại user có cửa sổ D1-6 chạm sự cố (258 user): R1-6 = 72,6% (n = 572) vs 73,2%, p = 0,80. Ngoài ra R1-6 của user bắt đầu học ≤ 10/11 là 72,9% (n = 284) và ≥ 19/11 là 72,4% (n = 272). Nhật ký sự cố: DAU mobile 17/11 = 22 và 18/11 = 25, so với 150 ngày 16/11 và 136 ngày 19/11, tức điểm danh mobile hỏng. | Kết luận "chất lượng giảm toàn tháng" và baseline của mục tiêu T12 đều không vững. Một phần mức giảm có thể là **lỗi đo** (học nhưng không được ghi), không phải hành vi. | Báo cáo song song số gốc và số đã tách sự cố; nói rõ giới hạn. Không dùng T11 thô làm baseline mục tiêu. |

### Vừa

| # | Vị trí | Bằng chứng | Ảnh hưởng | Cách sửa |
|---|---|---|---|---|
| V1 | H1 "người học 1029 → 1923" | `learner_mix`: T11 = 1069 mới + 776 "học tiếp từ tháng trước" + 78 khác; T10 = 777 + 0 + 252. 776 trong 894 mức tăng đến từ nhóm không thể tồn tại ở T10 vì dữ liệu học bắt đầu 01/10. Người học mới: 777 → 1069 (**+37,6%**, thấp hơn đăng ký +44,1%). | Tăng người học +87% bị thổi phồng khi dùng làm bằng chứng tăng trưởng. | Báo cả hai, ghi rõ "T10 không có nền tháng trước". Dùng người học mới làm so sánh chính. |
| V2 | `warehouse.sql` → `mart.learner_mix`, nhãn "Người cũ khác" | Cả 252 (T10) và 78 (T11) user trong nhóm này đều **học lần đầu trong chính tháng đó** (đăng ký T9/T10, bắt đầu muộn). Không ai là "người cũ quay lại". | Nhãn gây hiểu sai; Q2 hỏi về "người dùng quay trở lại" nhưng nhóm này thực chất là "đăng ký trước, bắt đầu muộn". Dữ liệu 2 tháng không phân biệt được "quay lại sau nghỉ dài". | Đổi nhãn thành "Đăng ký trước, bắt đầu học muộn". Với "quay lại", dùng ngưỡng nghỉ ≥ 7 ngày trong cùng dữ liệu (1650 lần, 1072 user). |
| V3 | H5 (Facebook 11–12/11) | 63/174 = 36,2% (CI 29,4–43,6%) đúng, nhưng **mọi nguồn** ngày 11–12/11 đều thấp: Community 41%, Direct 41%, Facebook 36%, Organic 36%, Referral 56%, TikTok 20%; so với ngày khác của cùng nguồn lần lượt 75 / 60 / 54 / 59 / 78 / 36%. Tất cả nguồn: 33,4% (n = 338). Facebook chỉ nổi vì chiếm 51% đợt này (lượt truy cập 11/11 gấp 6,7 lần nền). | Gán nguyên nhân cho "Facebook" là sai trọng tâm; đây là hiệu ứng theo ngày/đợt, và Facebook được chọn sau khi đã thấy số. | Mô tả là "đợt 11–12/11, do Facebook dẫn, mọi kênh đều thấp". Không kết luận Facebook kém. |
| V4 | `overview!A45`, `overview!F13:G14` | "Kích hoạt" T11 53,6% vs T10 60,3% và "% quay lại ≥2 ngày" 75,8% vs 91,6%. Thời gian quan sát TB: T10 45,2 ngày, T11 15,3 ngày. Với cửa sổ cố định, chênh lệch kích hoạt chỉ còn 5,2 điểm (D7). | Mức giảm quay lại 91,6% → 75,8% chủ yếu do cắt dữ liệu. Workbook có ghi chú, nhưng câu tiêu đề vẫn dùng số này. | Chỉ dùng D7/D1-6/D7-13 ở tiêu đề; bỏ hoặc gắn nhãn "chưa hiệu chỉnh" cho các số kia. |
| V5 | Nhiều sheet và warehouse | Cùng khái niệm "quay lại" có ≥ 3 định nghĩa: D1-6 theo user và tháng đăng ký (73,2 → 67,6%), theo user-ngày và tháng học (72,2 → 67,4%, `segment_growth` G), `weekly_quality` (69,5% TB). "Kích hoạt" có 2 định nghĩa (60,3% không cửa sổ; 56,9% D7). | Người đọc dashboard thấy các con số khác nhau cho cùng tên. | Chốt 1 bộ định nghĩa; đặt tên khác cho phần còn lại. |
| V6 | `segment_growth!A54,A56,A85`; H5 | Nhóm "Chuyển ngành" D7 giảm 11,5 điểm (p = 0,002) khi giữ nguyên T11; nhưng bỏ nhóm ĐK 9–18/11 chỉ còn −5,6 điểm (p = 0,19). Hiệu ứng chính của segment trong mô hình logistic: p = 0,134; experience: p = 0,575. Câu "vấn đề nằm ở thông điệp/nội dung chiến dịch" không có trường campaign để kiểm (sheet tự thừa nhận). | Chọn nhóm nổi bật sau khi thấy số; kết luận nhân quả không có cơ sở. | Hạ xuống "quan sát, chưa kết luận". Nêu số kiểm soát. |
| V7 | `weekly_quality!A73` | "Chất lượng/buổi giữ ổn định → tăng trưởng không làm loãng chất lượng", trong khi luận điểm chính nói chất lượng giảm. | Hai thông điệp trái nhau trong cùng bộ tài liệu; chỉ số theo buổi không phải chất lượng theo cohort. | Bỏ câu này hoặc nói rõ nó đo gì. |
| V8 | H6 | Số đúng (mobile 17–18/11: hoàn tất/bắt đầu 4,0% vs 20,4%), nhưng diễn giải thổi phồng. Số phiên bắt đầu gấp ~2,3 lần nền yên (326 vs 139/ngày); nếu phần gấp đôi là do thử lại thì mẫu số thật ~140 và tỷ lệ ~9%, không phải 4%. Số đăng ký tuyệt đối vẫn giảm ~54% (13 vs ~28/ngày). Tổn thất ước tính ~50 đăng ký, khoảng 2,5% T11. | Đưa "4%" lên đầu sẽ đánh giá quá mức tác động; tuy vậy sự cố là có thật. | Báo cả số tuyệt đối và tỷ lệ, kèm giả định thử lại. Không kiểm được vì thiếu id phiên. |
| V9 | Q3 và H9 | Mục tiêu 57% và 73% chính là mức T10 (56,9% và 73,2%), làm tròn. D7 theo tuần đăng ký dao động 44–64% (độ lệch chuẩn 6,0 điểm), nên 57% đạt được ngẫu nhiên ở 4/9 tuần. Cần +5,3 điểm tương đương khoảng 106 user thêm/tháng ở quy mô T11. Chưa có đòn bẩy, mức tác động hay cách đo. D7 của cohort ĐK 1–24/12 chỉ đo được sau 31/12. | Mục tiêu không đi từ phát hiện; thiếu mốc đo. | Gắn mỗi mục tiêu với một đòn bẩy và ước lượng tác động; nêu cohort và ngày đo. |

### Nhỏ

| # | Vị trí | Bằng chứng | Cách sửa |
|---|---|---|---|
| M1 | `source_analysis!A35` vs `segment_growth` | Mức tăng đăng ký: +44% (cả tháng: 1384 → 1995) và +48% (cùng kỳ ngày 1–30: 1352 → 1995). Trên ngày: +49% (44,6 → 66,5/ngày). | Chọn một cách và nêu rõ; kỳ T10 có 31 ngày, T11 có 30. |
| M2 | `warehouse.sql` D7 | Điều kiện `first_date − reg_date ≤ 7` là cửa sổ 8 ngày lịch. Độ nhạy: nếu dùng `< 7`, D7 = 55,6% → 50,3%; cùng ngày: 19,6% → 18,4%. Hướng giảm không đổi. | Ghi định nghĩa ngay trên dashboard. |
| M3 | `mart.first_week_behaviour` | Nhóm 4 gộp ngày 4–6 (74 + 24 + 5 = 103 user; tỷ lệ 81,1% / 87,5% / 100%). Nhóm 5–6 chỉ 29 user. | Hiển thị `users` cạnh tỷ lệ và CI. |
| M4 | `kpi_monthly` | Tỷ lệ theo tháng đăng ký, còn `learners`/`learning_days`/`avg_minutes` theo tháng học, trong cùng một dòng. Đúng theo đặc tả nhưng dễ đọc nhầm. | Chia hai khối hoặc ghi chú cột. |
| M5 | `build_dwh.py` kiểm tra | Số kỳ vọng lấy từ đặc tả do bạn đưa, nên kiểm tra là hồi quy, không độc lập. Đã bù bằng tính lại độc lập ở đây (khớp). | Giữ; nêu rõ trong tài liệu. |
| M6 | `dim_event` | Khóa chính `(event_date, event_area)` khác README (`event_date`); dữ liệu hiện không có ngày trùng. | Ghi chú. |
| M7 | Dashboard | Quan hệ và measure trong mô hình .pbix chưa kiểm tra được. | Xem lại sau khi dựng trang. |

**Không tìm thấy:** lỗi công thức (`#REF!`, `#DIV/0!` = 0 ô), lệch số học trong workbook, trùng khóa, dòng học trước ngày đăng ký, bản ghi mồ côi, `started > visit`.

---

## 3. Bảng H1–H9

| H | Kết luận | Phép thử đã làm | Giải thích thay thế |
|---|---|---|---|
| **H1** Đăng ký 1384→1995; người học 1029→1923 | **Một phần.** Số đúng. Đăng ký +44,1% (+49,0% trên ngày). Nhưng người học +86,9% bị thổi phồng. | Tự phân loại người học theo tháng: mới 777→1069 (+37,6%); "học tiếp" 0→776; khác 252→78. | T10 không có nền tháng trước nên nhóm "học tiếp" bằng 0 theo cấu trúc. So sánh sạch là người học mới (+37,6%, thấp hơn đăng ký). |
| **H2** D7 56,9→51,7; D1-6 73,2→67,6 | **Một phần.** Số đúng và khác biệt có ý nghĩa thống kê ở mức gộp (D7: −5,17 điểm, CI [−8,74; −1,61], p = 0,0045; D1-6: −5,58, CI [−9,96; −1,20], p = 0,013). Nhưng mức giảm **không rải đều**. | Độ nhạy định nghĩa (`<7`, cùng ngày); D7 theo tuần ĐK; loại theo quy tắc cửa sổ chạm sự cố (D7 56,4% vs 56,9%, p = 0,81; D1-6 72,6% vs 73,2%, p = 0,80); D1-6 theo ngày học đầu. D7-13 không đổi có ý nghĩa (p = 0,22; mẫu T11 chỉ 542). | (a) Lỗi đo do sự cố điểm danh mobile 17–18/11 (DAU mobile 22 và 25). (b) Đợt đăng ký 11–12/11 chất lượng thấp ở mọi kênh. Không tách hẳn được (a) và (b); hai yếu tố trùng về thời gian. |
| **H3** Ngày 5-6, 11-12, 23-24/11 tạo ~87% mức tăng | **Được ủng hộ, phụ thuộc định nghĩa.** 6 ngày = 837/1995 = 42,0% đăng ký T11 (top-6 ngày T10 chỉ 25,9%). Phần vượt nền / mức tăng: 83,0% (nền = trung vị), 89,6% (nền = TB ngày thường T11), 93,1% (nền = TB T10). 87% nằm giữa các cách tính. | Ba định nghĩa nền; quy tắc MAD (> median + 3 MAD) chỉ gắn cờ 5/11, 11/11, 12/11, 23/11; ngày 6 và 24/11 (84, 87 vs trung vị 55) không vượt ngưỡng. | Nếu chỉ có ngày thường, T11 = 1448 (+4,6% so với T10; +8,1% trên ngày). Danh sách 6 ngày được chọn sau khi xem số; nên công bố quy tắc chọn. Các đợt khác nhau về chất lượng (D7: 5–6/11 = 45,8%; 11–12/11 = 33,4%; 23/11 = 64,4%). |
| **H4** Phần lớn mức giảm D7 nằm trong từng kênh | **Một phần.** Về số học: trong kênh 79% (mix −1,10; trong kênh −4,08 trên −5,17); trong thiết bị 93%; segment 102%; experience 100%; kênh × thiết bị 77%. Nhưng "trong từng kênh" gây hiểu nhầm. | Phân rã shift-share theo từng chiều; D7 từng kênh T10 → T11: Community +0,7, Direct −0,4, Facebook −6,3 (p = 0,07), Organic **−11,5** (p = 0,009), Referral +6,7, TikTok −4,7 (p = 0,19). | Chỉ 4/6 kênh giảm và chỉ Organic có ý nghĩa. Yếu tố thật là **thời điểm** (tuần 9–15/11), không phải kênh. Cơ cấu kênh vẫn giải thích ~21% mức giảm, không phải 0. |
| **H5** Facebook ĐK 11–12/11 có D7 ~36% | **Một phần.** 36,2% (63/174, CI 29,4–43,6%) và thấp hơn Facebook ngày khác của T11 (53,7%, p = 0,0003). Không riêng Facebook. | So với nguồn khác cùng 2 ngày (30,5%, n = 164), tất cả nguồn (33,4%); từng nguồn trong/ngoài đợt; quét 31 cửa sổ nguồn × 1–2 ngày: 19 cửa sổ có p < 0,05 (kỳ vọng ngẫu nhiên ~2), nhưng các cửa sổ chồng lấn nhau. | Hiệu ứng theo ngày/đợt chung cho mọi kênh. Đợt lượt truy cập Facebook 11/11 gấp 6,7 lần nền, nên Facebook chiếm tỷ trọng lớn. Cụm ngày chọn sau khi thấy số. |
| **H6** Hoàn tất đăng ký mobile 17–18/11 ~4% (lân cận ~20%) | **Một phần.** Số khớp: 26/653 = 4,0% vs 20,4% (10–25/11 trừ 17–18). Tỷ lệ bắt đầu/phiên không đổi (31,6% vs 30,4%). Lượt truy cập mobile gấp ~2,1 lần ngày yên (1034 vs 488). | Tỷ lệ theo ngày, theo nguồn, so desktop/tablet, DAU mobile/desktop. | Mẫu số phồng do **thử lại** là giả thuyết hợp lý, **không kiểm được** (không có id phiên). Mức phồng không đều: lượt truy cập Organic ×3,0, Community ×2,5, Referral ×1,5, TikTok ×1,3, Direct ×1,3, **Facebook ×0,54**; desktop giảm (36 vs 67). Số đăng ký thật giảm ~54%, tổn thất ~50 đăng ký (≈2,5% T11); nếu mẫu số thật ~140 thì tỷ lệ ~9%, không phải 4%. |
| **H7** Số ngày học tuần đầu gắn với còn học ngày 7–13 (38%→83%) | **Được ủng hộ như một mối liên hệ; không như một nguyên nhân.** 38,0% (n = 539) → 83,5% (n = 103) tái lập đúng. Gradient đơn điệu 0–6 ngày: 38,0 / 57,3 / 68,5 / 74,7 / 81,1 / 87,5 / 100%. | Hồi quy logistic có điều chỉnh (kênh, thiết bị, segment, experience, vùng, tháng ĐK): OR = 1,69/ngày (CI 1,54–1,86). Phân tầng theo thiết bị, tháng, kênh: giữ nguyên xu hướng. Loại cửa sổ chạm sự cố: 36,0% → 81,7%. Kiểm tra giả (placebo): "còn học ngày 14–20" cũng gradient (32% → 76%). | Khuynh hướng học sẵn có của người dùng (ai chăm thì học đều ở mọi tuần); đảo chiều nhân quả; nhóm 4 chỉ 103 user. Khoảng 38% → 66% đến từ bước "có ≥ 1 ngày quay lại" so với "không". Không nên suy ra "nhắc học tuần đầu sẽ tăng giữ chân" nếu chưa thử nghiệm. |
| **H8** Chưa đủ bằng chứng về tương tác | **Được ủng hộ, kèm cảnh báo về power.** | Kiểm định tỷ số hợp lý (LR) cho 6 cặp × 2 chỉ số, hiệu chỉnh Holm: D7 p_Holm ≥ 0,63; D1-6 ≥ 0,43 (p thô nhỏ nhất 0,071 và 0,105). Hiệu ứng chính: nguồn LR = 181,7 (p ≈ 0), thiết bị p = 0,0013, tháng ĐK p = 0,014, segment p = 0,134, experience p = 0,575. | Power thấp: n = 2522, ô nhỏ nhất 226; tương phản 2×2 có SE ~4 điểm, chỉ phát hiện tương tác ≳ 11 điểm. "Không có bằng chứng" khác "không có tương tác". Kết luận mạnh hơn: **kênh** phân hóa chất lượng, segment/experience thì không rõ. |
| **H9** Mục tiêu T12: D7 57%, D1-6 73% | **Một phần.** Số khớp mức T10 (56,9%, 73,2%) nhưng không có cơ sở khác. | Tuần ĐK có D7 ≥ 57%: 4/9; dao động tuần SD 6,0 điểm; cần +5,3 điểm ≈ 106 user/tháng ở quy mô T11. | Nếu giảm chỉ là cục bộ (D7 cơ bản T11 = 56,4%), mục tiêu 57% ≈ không cải thiện. Nếu là cấu trúc, thiếu đòn bẩy. Mốc đo T12 chưa xác định (đo được sau 31/12 và 7/1). |

---

## 4. Chấm thử theo rubric (giả định nộp đúng như hiện trạng)

| Tiêu chí | Tối đa | Điểm thử | Lý do trừ điểm |
|---|---|---|---|
| Tư duy phân tích và tiếp cận vấn đề | 25 | **16** | Khung tốt: cohort theo tháng đăng ký, cửa sổ cố định, Holm, event chỉ là bối cảnh. Trừ vì luận điểm chính chưa tách sự cố/đợt tăng đột biến (N3), có nhiều định nghĩa lẫn lộn (V5), và chưa có khung trả lời câu hỏi kinh doanh (thu hút vs kích hoạt vs giữ chân). |
| Tính chính xác của dữ liệu và chỉ số | 20 | **16** | Mọi số tái lập (không lỗi số học, warehouse khớp). Trừ vì số tiêu đề dùng cắt dữ liệu (V4), so sánh người học không cùng cơ sở (V1), định nghĩa không nhất quán (V5, M1), nhãn "Người cũ khác" sai (V2). |
| Chất lượng phát hiện từ dữ liệu | 25 | **15** | Có phát hiện giá trị (đợt tăng đột biến 42%, gradient tuần đầu, sự cố mobile, kênh). Trừ vì phát hiện cốt lõi hiện bị diễn giải lệch (H2, H4, H5), có nhận định chọn sau khi xem số (V3, V6) và chưa nêu rõ mức liên hệ/nhân quả (H7). |
| Trực quan hóa và kể chuyện bằng dữ liệu | 15 | **2** | Dashboard trống, không có báo cáo Notion. Điểm còn lại cho việc mô hình dữ liệu đã chuẩn bị. |
| Tính khả thi của giải pháp đề xuất | 15 | **6** | Có ý tưởng rải rác trong sheet (onboarding, nhắc học, mở rộng referral/community) nhưng chưa có kế hoạch gom, chưa có chỉ số, mục tiêu có cơ sở, hay thiết kế thử nghiệm. |
| **Tổng** | **100** | **≈ 55** | |

Đây là ước tính thô của một người ngoài cuộc; không phải điểm của ban giám khảo. Nếu hoàn thiện đủ 5 việc ở Mục 5, mức hợp lý khoảng 75–80 (phụ thuộc chất lượng trình bày).

---

## 5. Năm việc cần làm tiếp (theo thứ tự ưu tiên)

1. **Viết lại luận điểm chính** theo hướng: *tăng trưởng T11 tập trung vào 6 ngày chiến dịch (42% đăng ký) và chất lượng phụ thuộc vào kênh/đợt chứ không giảm đều*; trình bày song song số thô và số đã tách sự cố, kèm CI và cỡ mẫu. Kèm theo sửa V1, V4, V5 để mọi số tiêu đề cùng một định nghĩa.
2. **Dựng dashboard 5 nhóm** trên 7 bảng đã có (Phụ lục A): tổng quan (`kpi_monthly`), xu hướng (`daily_trend`, đánh dấu sự kiện), chất lượng (`quality`, `learner_mix`), duy trì (`first_week_behaviour`, D1-6, D7-13), biến động (đợt 11–12/11, sự cố 17–18/11). Mỗi tỷ lệ phải có nhãn định nghĩa và cỡ mẫu.
3. **Viết báo cáo Notion** theo 5 mục của đề bài; mỗi nhận định ghi rõ "liên hệ" hay "nhân quả", và bỏ các câu nhân quả không kiểm được (V6, H5, H7).
4. **Làm lại mục tiêu T12** từ phát hiện: gắn mỗi mục tiêu với một đòn bẩy và ước lượng tác động. Ví dụ: tỷ lệ D7 theo kênh (Community/Referral ~72–73% vs TikTok ~34%), đợt chiến dịch có kiểm soát chất lượng, độ bền khi có sự cố. Nêu cohort và ngày đo (D7 của ĐK 1–24/12 đo được sau 31/12).
5. **Thiết kế thử nghiệm A/B có tính cỡ mẫu**: nâng D7 từ 52% lên 57% cần ~1555 user/nhánh; lên 55% cần ~4334; lên 54% cần ~9764. Với 1000 user/nhánh chỉ phát hiện được chênh ~6,3 điểm. Chọn một thử nghiệm đủ lớn (ví dụ onboarding 3 ngày đầu cho kênh TikTok/Facebook) thay vì nhiều thử nghiệm nhỏ.

---

## Phụ lục A. Đối chiếu đề bài (Bước 1)

| Yêu cầu | Trạng thái | Bằng chứng / vị trí |
|---|---|---|
| Q1a: đăng ký mới và người học T11 | **Đạt** | `workbook!overview` (B12:D15), `mart.kpi_monthly`; tính lại khớp (1995; 1923). |
| Q1b: tăng/giảm so với T10 và các tháng trước | **Một phần** | Có T10; "tháng trước" chỉ có T9 (508 đăng ký, 272 người học đến 30/11) vì học bắt đầu 01/10 (`sep_cohort`). Dữ liệu chỉ cho 2 tháng. |
| Q1c: ổn định hay tập trung vào một số ngày/tuần | **Một phần** | `daily_trend`, `weekly_quality`, `mart.daily_trend` có dữ liệu; chưa có tổng hợp "42% đăng ký dồn vào 6 ngày". |
| Q1d: bất thường cần chú ý | **Một phần** | Sự cố 17–18/11, đỉnh 23–24/11 được nêu trong `daily_trend`/`weekly_quality`; chưa tách tác động lên tỷ lệ cohort (N3). |
| Q2a: bao nhiêu người ĐK T11 thật sự học | **Đạt** (có định nghĩa kép) | D7 51,7% (`kpi_monthly`); kích hoạt không cửa sổ 53,6% (`overview`). Cần chốt 1 định nghĩa (V5). |
| Q2b: có quay lại thường xuyên không | **Đạt** | D1-6, D7-13, `first_week_behaviour`, `weekly_quality`. |
| Q2c: người học đến từ mới / hiện tại / quay lại | **Một phần** | `mart.learner_mix` có 3 nhóm nhưng nhãn sai (V2) và "quay lại" không quan sát được trên 2 tháng. |
| Q2d: vấn đề chuyển đổi và duy trì | **Một phần** | Nhiều ý trong `source_analysis`, `segment_growth`; luận điểm chính cần sửa (N3, V3, V6). |
| Q3a: vấn đề ưu tiên | **Một phần** | Rải rác trong các sheet; chưa có danh sách xếp hạng. |
| Q3b: hoạt động cụ thể | **Một phần** | Ý tưởng ở `source_analysis!A36`, `segment_growth!A87`, `sep_cohort!A55`, `weekly_quality!A76`. |
| Q3c: chỉ số và mục tiêu T12 | **Một phần** | Chỉ có ở nội dung giao (57%, 73%); chưa có trong file nào; thiếu cơ sở (V9). |
| Q3d: giải thích cơ sở và lý do chọn mục tiêu | **Chưa** | Không có tài liệu. |
| Dashboard: tổng quan | **Chưa** | `Dashboard.pbix`: trang trống. Dữ liệu sẵn: `kpi_monthly`. |
| Dashboard: xu hướng thời gian | **Chưa** | Dữ liệu sẵn: `daily_trend`, `dim_date`. |
| Dashboard: chất lượng tăng trưởng | **Chưa** | Dữ liệu sẵn: `quality`, `learner_mix`, `signup_funnel_daily`. |
| Dashboard: duy trì học tập | **Chưa** | Dữ liệu sẵn: `kpi_monthly` (r1_6, r7_13), `first_week_behaviour`. |
| Dashboard: biến động đáng chú ý | **Chưa** | Dữ liệu sẵn: `daily_trend` (cột sự kiện). |
| Báo cáo Notion: kết luận tình hình T11 | **Chưa** | Không có file. |
| Báo cáo Notion: phát hiện quan trọng | **Chưa** | Không có file (nguyên liệu nằm trong workbook). |
| Báo cáo Notion: vấn đề và cơ hội | **Chưa** | Không có file. |
| Báo cáo Notion: giải pháp đề xuất | **Chưa** | Không có file. |
| Báo cáo Notion: mục tiêu T12 | **Chưa** | Không có file. |

## Phụ lục B. Tính lại độc lập (Bước 2)

Mã: `audit/01_recompute.py`, chỉ đọc 4 sheet gốc (không dùng `warehouse.sql` hay công thức workbook). Log: `audit/logs/recompute.txt`.

| Nhóm | Kết quả |
|---|---|
| Chất lượng dữ liệu | 3887 / 10938 / 1098 / 14 dòng; không trùng khóa; không học trước ngày đăng ký; không `minutes ≤ 0`; không `started > visit`; mọi ô (ngày, nguồn, thiết bị) có `signups ≤ started` (0/1098 vi phạm). Giá trị trống: segment 143, experience 184. |
| Chỉ số lõi | Đăng ký T9/T10/T11 = 508/1384/1995. D7 T10 56,86% (787/1384), T11 51,69% (841/1627). D1-6: 73,17% (611/835), 67,59% (561/830). D7-13: 59,64% (498/835), 56,27% (305/542). MAU 1029, 1923. Nhóm tuần đầu 0 = 38,03%, nhóm 4 = 83,50%. |
| So với warehouse | **Không lệch**: `kpi_monthly`, `first_week_behaviour` khớp đến 4 chữ số thập phân. |
| So với workbook | **Không lệch** ở 25 phép đối chiếu: `overview` (đăng ký, user có học, kích hoạt, % ≥ 2 ngày, 3 tháng); `source_analysis` (lượt truy cập, đăng ký 6 nguồn); `daily_trend` (DAU và đăng ký cả 61 ngày). Không có ô lỗi công thức. |
| Chênh lệch định nghĩa (không phải lỗi số) | Kích hoạt không cửa sổ 60,3% / 53,6% so với D7 56,9% / 51,7%; D1-6 theo user (73,2 / 67,6) so với theo user-ngày (72,2 / 67,4); phút TB: 35,7 / 38,2 trên ngày học (`kpi_monthly`) so với 136 / 139 trên người học. |

## Phụ lục C. Kiểm tra phương pháp (Bước 3)

| Hạng mục | Nhận xét |
|---|---|
| Cửa sổ quan sát cố định | **Đạt**: D7, D1-6, D7-13 có điều kiện đủ quan sát và NULL đúng chỗ. Nhưng mẫu D1-6/D7-13 chỉ gồm người đã học, và mẫu T11 chỉ gồm người bắt đầu trước 24/11 (17/11 cho D7-13). Kiểm tra: T10 giới hạn `first_date ≤ 24/10` cho 72,1% so với 67,6% T11, nên chênh lệch không do chọn mẫu này. |
| Cohort theo tháng ĐK hay tháng học đầu | **Đạt** cho warehouse. `segment_growth` G dùng "theo tháng hoạt động" cho một số chỉ số (khác cách cohort); cần nhãn rõ. |
| Kỳ so sánh | **Một phần**: +44% (cả tháng) và +48% (ngày 1–30) cùng tồn tại (M1). |
| Nối bảng khác grain | **Đạt**: `signup_funnel_daily` gộp visits/started và signups về (ngày × thiết bị) trước khi nối; tổng khớp (visits, started, signups = 3379). |
| So sánh nhiều lần | **Một phần**: chỉ `interaction_check` dùng Holm. 6 nguồn × 2 tháng, 3 segment, 4 vùng, v.v. không hiệu chỉnh. |
| Cỡ mẫu nhỏ | **Một phần**: workbook tự nêu ở "Khác" (65) nhưng nhóm tuần đầu 4–6 (103 user) và T11 D7-13 (542) chưa gắn CI trong tài liệu. |
| Chọn đợt/phân khúc sau khi xem số | **Có rủi ro**: 6 ngày spike (H3), Facebook 11–12/11 (H5), Chuyển ngành (V6). Phép loại trừ của chính tôi (Mục 3) cũng là thăm dò; tôi đã dùng quy tắc cửa sổ chạm sự cố, không chọn theo kết quả. |
| Câu chữ nhân quả | **Có rủi ro**: "vấn đề nằm ở thông điệp/nội dung chiến dịch" (`segment_growth!A54`), "sự cố làm giảm" (H2), "đợt X mang user kém". `START_HERE` đã cảnh báo event_log không chứng minh nhân quả. |

## Phụ lục D. Đánh giá phương hướng (Bước 5)

- **Có trả lời đúng câu hỏi kinh doanh không?** Một phần. Câu hỏi: nên tập trung thu hút, thúc đẩy tham gia hay giữ chân. Luận điểm hiện tại ("số lượng tăng, tỷ lệ giảm") gợi ý "chất lượng giảm" nhưng không chỉ ra đòn bẩy. Luận điểm mạnh hơn dữ liệu cho phép: **(1)** tăng trưởng T11 dồn vào 6 ngày chiến dịch (42%) và chất lượng các đợt khác nhau rất xa (D7 từ 33% đến 64%); **(2)** kênh là yếu tố phân hóa mạnh nhất (LR = 181,7) nên đầu tư theo hiệu quả kênh, mà không có số liệu chi phí thì chỉ so được hiệu suất: lượt truy cập → đăng ký → D7 của Community ≈ 6,9%, Referral 6,5%, Direct 4,6%, Organic 3,9%, Facebook 2,4%, TikTok 1,1%; **(3)** khoảng một nửa số đăng ký không bắt đầu học trong 7 ngày, và ai quay lại trong tuần đầu thì còn học nhiều gấp đôi (liên hệ, cần A/B).
- **Góc bị bỏ sót:** hiệu suất kênh theo cả phễu (như trên); chất lượng theo đợt chiến dịch (23/11 là đợt tốt nhất); độ bền khi có sự cố (điểm danh mobile hỏng làm hỏng số đo); khả năng đo "quay lại" khi chỉ có 2 tháng dữ liệu.
- **Góc đào quá mức so với giá trị:** vùng (`region_analysis` tự kết luận "không phân hóa"), experience và segment (p = 0,575 và 0,134), `interaction_check` (3891 dòng, kết quả rỗng), mẫu theo thứ trong tuần. Nên giữ trong phụ lục.
- **Đề xuất có đi từ phát hiện không?** Chưa đủ: ý tưởng (onboarding, nhắc học, referral/community) có cơ sở nhưng chưa nối với con số, chưa có chỉ số đo, mục tiêu, hay thiết kế thử nghiệm (Mục 5, việc 5).
- **Kết luận nói quá do dữ liệu mô phỏng:** mọi nhận định nhân quả về sự kiện (video TikTok, lớp học Facebook, chương trình bạn bè) và về "thông điệp/nội dung" chiến dịch; "người dùng Chuyển ngành kém phù hợp"; ý nghĩa thực tế của chênh lệch theo ngày lẻ. Dữ liệu mô phỏng nên cấu trúc sinh dữ liệu (ví dụ cơ chế sự cố, đợt) có thể được đặt sẵn: nói "dữ liệu cho thấy" thay vì "sự cố gây ra".

## Phụ lục E. Chạy lại

```
.venv\Scripts\python audit/01_recompute.py     # dữ liệu, chỉ số lõi, đối chiếu workbook và warehouse
.venv\Scripts\python audit/02_hypotheses.py    # H1-H9 (≈ 45 giây)
.venv\Scripts\python audit/03_followup.py      # tách sự cố và đợt tăng đột biến
.venv\Scripts\python audit/04_claims.py        # nhận định của workbook, bối cảnh 11/11
.venv\Scripts\python audit/05_final_checks.py  # quy tắc loại trừ, A/B, hiệu suất kênh
```
Các script sao workbook vào `audit/_tmp/` rồi mới đọc (file gốc có thể đang mở trong Excel). Log lần chạy này: `audit/logs/`.
