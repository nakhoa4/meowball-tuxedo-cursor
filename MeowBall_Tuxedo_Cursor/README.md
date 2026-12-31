# MeowBall Tuxedo Cursor Pack 🐾🧶

Bộ con trỏ chuột hoạt ảnh Windows (`.ani` / `.cur`) chủ đề **Mèo Anh Tuxedo béo tròn rượt cuộn len đỏ/vàng**, độ phân giải cao `64×64px` (tự động đặt kích thước hiển thị `64px` trên Windows), nền trong suốt, kèm viền sáng mảnh giúp hiển thị sắc nét trên cả **Light Mode** lẫn **Dark Mode**.

## 1. Danh sách 5 file con trỏ

| File | Trạng thái Windows | Định dạng | Frames / FPS | Hotspot `(X, Y)` | Mô tả |
| --- | --- | --- | --- | --- | --- |
| `MeowBall_Normal.ani` | Normal Select (`Arrow`) | `.ani` (32-bit BGRA, 64×64) | 6 frames / 12 FPS | `(5, 5)` | Mèo Anh Tuxedo chạy 4 chân rượt cuộn len góc trên-trái, đuôi vẫy |
| `MeowBall_Link.ani` | Link Select (`Hand`) | `.ani` (32-bit BGRA, 64×64) | 4 frames / 10 FPS | `(5, 5)` | Mèo giơ chân vớ trắng vỗ/vờn cuộn len |
| `MeowBall_Working.ani` | Working & Busy (`AppStarting`, `Wait`) | `.ani` (32-bit BGRA, 64×64) | 8 frames / 12 FPS | `(32, 32)` | Mèo chạy vòng tròn quanh cuộn len đang xoay |
| `MeowBall_Help.ani` | Help Select (`Help`) | `.ani` (32-bit BGRA, 64×64) | 4 frames / 10 FPS | `(5, 5)` | Mèo ngước nhìn cuộn len kèm dấu `?` vàng nhấp nháy |
| `MeowBall_Text.cur` | Text Select (`IBeam`) | `.cur` (32-bit BGRA, 64×64) | Static | `(12, 30)` | Thanh I-beam mảnh kèm mèo cuộn tròn ngủ cạnh cuộn len nhỏ |

---

## 2. Cách cài đặt siêu dễ

### Cách 1 (Khuyên dùng — 1-Click, không cần quyền Admin)
1. Double-click vào **`Install_MeowBall_1Click.bat`**.
2. Script sẽ tự động sao chép 5 file vào `%LOCALAPPDATA%\MeowBall_Tuxedo_Cursor`, đăng ký Scheme **`MeowBall Tuxedo`** trong Registry và gọi Win32 `SystemParametersInfo(SPI_SETCURSORS)` để **áp dụng ngay lập tức**.

### Cách 2 (Chuột phải `install.inf` chuẩn Windows)
1. Chuột phải vào **`install.inf`** → chọn **Install** (trên Windows 11 bấm **Show more options** → **Install**).
2. Vào **Control Panel → Mouse → Pointers** (hoặc chạy `main.cpl`) → chọn Scheme **`MeowBall Tuxedo`** → **OK**.

---

## 3. Gỡ cài đặt (về mặc định Windows)
Double-click vào **`Uninstall_MeowBall.bat`** để xóa Scheme, dọn thư mục `%LOCALAPPDATA%\MeowBall_Tuxedo_Cursor` và khôi phục bộ con trỏ Windows Aero mặc định ngay lập tức.

---

## 4. Tự chỉnh sửa / xuất lại sprite
Quay lại thư mục gốc dự án và chạy:

```powershell
.\.venv\Scripts\python.exe generate_cursors.py
```

- Điều chỉnh tốc độ khung hình bằng giá trị `jif_rate` trong hàm `main()` của `generate_cursors.py` (`1 jiffy = 1/60s`, ví dụ `5` = 12 FPS, `6` = 10 FPS).
- Ảnh xem trước được xuất tự động ra:
  - `preview/meowball_preview_sheet.png` (bảng từng frame + nền tối + tâm hotspot)
  - `preview/meowball_preview.gif` (ảnh động so sánh nền sáng/tối)
