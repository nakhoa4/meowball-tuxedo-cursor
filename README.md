# MeowBall Tuxedo Cursor Pack 🐾🧶

Bộ con trỏ chuột hoạt ảnh Windows (`.ani` / `.cur`) chủ đề **Mèo Anh Tuxedo chạy 4 chân rượt cuộn len đỏ/vàng**, độ phân giải `64×64px` sắc nét trên cả **Light Mode** và **Dark Mode**, kèm bộ cài đặt **1-Click** cực kỳ đơn giản cho người dùng cuối.

![MeowBall Tuxedo Cursor Live Preview](preview/meowball_preview.gif)

## Tải nhanh cho người dùng (End-User)
1. Tải file **`MeowBall_Tuxedo_Cursor_Pack.zip`** và giải nén.
2. Double-click **`Install_MeowBall_1Click.bat`** để cài đặt và kích hoạt ngay lập tức (tự bật kích thước `64px`, không cần quyền Admin).
3. Muốn quay về con trỏ mặc định Windows, double-click **`Uninstall_MeowBall.bat`**.

*(Ngoài ra có thể chuột phải `install.inf` → **Install** theo chuẩn Windows.)*

## 5 trạng thái con trỏ

| File | Trạng thái Windows | Frames / FPS | Hotspot |
| --- | --- | --- | --- |
| `MeowBall_Normal.ani` | Normal Select (`Arrow`) | 6 frames · 12 FPS | `(5, 5)` |
| `MeowBall_Link.ani` | Link Select (`Hand`) | 4 frames · 10 FPS | `(5, 5)` |
| `MeowBall_Working.ani` | Working & Busy (`AppStarting`, `Wait`) | 8 frames · 12 FPS | `(32, 32)` |
| `MeowBall_Help.ani` | Help Select (`Help`) | 4 frames · 10 FPS | `(5, 5)` |
| `MeowBall_Text.cur` | Text Select (`IBeam`) | Static `64×64` | `(12, 30)` |

## Tự build lại từ mã nguồn
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python.exe generate_cursors.py
```

- Xem chi tiết từng khung hình: [`preview/meowball_preview_sheet.png`](preview/meowball_preview_sheet.png)
- Mở demo tương tác trên trình duyệt: [`preview/demo.html`](preview/demo.html)
