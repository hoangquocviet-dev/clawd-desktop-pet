# Clawd Desktop Pet

Thú cưng pixel tương tác chạy ở 60 FPS trên Windows, viết bằng Python, PySide6, Win32 APIs và Windows UI Automation. Clawd chạy mượt phía trên các cửa sổ ứng dụng, popup và icon Desktop với lớp phủ trong suốt xuyên click (không cướp focus `Alt+Tab`).

## Tính năng chính

- **Lớp phủ 60 FPS trong suốt, xuyên click**: Hỗ trợ DPI scaling (100% / 125% / 150%) và không cản thao tác làm việc.
- **Nhận diện không gian toàn Desktop**: Tự động đi bộ, ngồi, trèo lên mép cửa sổ đang mở, popup và các icon ngoài Desktop; tự bám theo khi bạn kéo di chuyển cửa sổ.
- **Ẩn nấp và ló đầu theo chuột**: Biết nấp sau viền cửa sổ, thanh Taskbar hoặc cạnh màn hình rồi ló ra nhìn theo con trỏ.
- **Nhiều hoạt ảnh và tiện ích nhỏ**: Bắn tên lửa, chạy nhảy, nhảy dù, đồng bộ tốc độ gõ phím (chỉ đếm nhịp, không bao giờ lưu nội dung phím), nhảy theo nhạc hệ thống, hiệu ứng thời tiết, ghi chú dán (sticky notes), hẹn giờ nhắc nhở bằng tiếng Việt và nhắc nghỉ Pomodoro.
- **AI Director (tùy chọn)**: Hỗ trợ Google Gemini (`GEMINI_API_KEY`), endpoint tương thích OpenAI (kể cả Ollama chạy local), hoặc chạy hoàn toàn offline ở chế độ **Local Smart Mode** khi không có API key.

## Cách tải và cài đặt (cho người mới)

![Hướng dẫn tải, cài đặt và sử dụng Clawd Desktop Pet](assets/guide-setup.png)

### 1. Tải mã nguồn và giải nén
1. Bấm nút màu xanh lá **`<> Code`** ở đầu trang GitHub rồi chọn **`Download ZIP`**.
2. Vào thư mục `Downloads`, chuột phải file `clawd-desktop-pet-main.zip` chọn **`Extract All...` (Giải nén tất cả)** -> `Extract`.
3. Đảm bảo máy đã cài Python 3.10+ (tải tại `python.org`, nhớ tích chọn *Add Python to PATH*).

### 2. Cài đặt thư viện
Mở Terminal / PowerShell trong thư mục vừa giải nén và chạy:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Cấu hình AI (không bắt buộc)
Sao chép `.env.example` thành `.env` và điền API key (hoặc nhập trực tiếp trong cửa sổ **Settings** của app):

```powershell
copy .env.example .env
```

Nếu không điền key, Clawd tự động chạy offline ở **Local Smart Mode**.

### 4. Chạy ứng dụng
```powershell
python main.py
```
Từ các lần sau bạn chỉ cần bấm đúp `run.bat`. Để tùy chỉnh, chuột phải trực tiếp lên Clawd hoặc bấm mũi tên `^` ở góc dưới bên phải thanh Taskbar -> chuột phải icon Clawd để mở **Settings**, bật tự khởi động cùng Windows hoặc thoát.

## Cấu trúc dự án

- `main.py` — Điểm khởi chạy (`clawd/app.py`).
- `clawd/brain/` — Máy trạng thái, vòng lặp tự chủ, chỉ số, nhắc nhở (`reminder_parser.py`), ghi chú và mini-game (`ball.py`, `bone.py`, `kite.py`, `puppy.py`).
- `clawd/render/` — Bộ vẽ pixel-art, bảng màu, đồ nội thất, đồ chơi, HUD và hiệu ứng.
- `clawd/ui/` — Lớp phủ trong suốt, xử lý chuột, quick chat, cửa sổ Settings và menu khay hệ thống.
- `clawd/system/` — Win32 API, UI Automation scanner, đọc hình học cửa sổ/icon, đo âm thanh, đo nhịp gõ, thời tiết và khởi động cùng Windows.
- `clawd/ai/` — AI Director (Gemini, OpenAI-compatible và chế độ offline fallback).
- `clawd/config.py`, `clawd/paths.py`, `clawd/storage.py` — Cấu hình có tự động khôi phục backup (`config.backup.json`).

## Đóng gói file `.exe` độc lập

```powershell
.venv\Scripts\python.exe -m PyInstaller --noconfirm ClawdPet.spec
```

## Đóng góp (Pull Request)

Đây là dự án mã nguồn mở chung cho cộng đồng theo giấy phép MIT. Nếu bạn có ý tưởng thêm hoạt ảnh, đồ chơi, skin pixel mới, sửa lỗi hoặc cải thiện hiệu năng, cứ thoải mái mở **Issue** hoặc gửi **Pull Request** — mình sẽ review và merge vào để mọi người cùng dùng.

### Chạy kiểm thử trước khi gửi PR

Mọi Pull Request sẽ tự động chạy CI (Ubuntu + Windows). Bạn có thể tự chạy bộ test trên máy trước khi gửi PR:

```powershell
python -W error -m compileall -q main.py clawd
python -m unittest discover -s tests -v
```

## Giấy phép

Phát hành theo giấy phép [MIT License](LICENSE).
