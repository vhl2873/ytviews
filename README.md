# ytviews

MVP wrapper tool for 1DG panel API to support easier channel operations.

## Phase 1
- FastAPI backend wrapper for 1DG
- Service catalog fetch
- Create social order
- Check order status
- Batch order status
- Balance
- Refill
- Product catalog fetch
- Create product order
- Product order status
- Batch product order status
- Product result fetch

## Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8015 --reload
```

## Login
Tool không có đăng ký local.

Bản hiện tại dùng **API key 1DG** để đăng nhập vào dashboard. Khi người dùng dán API key, backend sẽ thử gọi action `balance` để kiểm tra key thật. Nếu hợp lệ thì tạo session cookie nội bộ.

```env
SESSION_SECRET=change-me-ytviews-session-secret
```

Mặc định, nếu chưa đăng nhập thì `/` sẽ hiện trang nhập API key.

## Crawl info from 1DG after login (for building new features)
Khi đã login 1DG trong browser, dùng các script trong `tools/`:

- `tools/sniff_1dg_network.js`: hook fetch/XHR để capture request thật
- `tools/export_1dg_network.js`: xuất log request đã capture
- `tools/scrape_1dg_logged_in.js`: trích menu/form/table/cards/links từ DOM
- `tools/auto_collect_1dg_full.js`: gom gần như toàn bộ cấu trúc + link nội bộ + network thành file JSON tải xuống

### Cách dùng nhanh
1. Vào `https://1dg.me` và đăng nhập xong.
2. Mở DevTools Console.
3. Paste chạy `sniff_1dg_network.js` trước.
4. Thao tác vài chức năng muốn clone (tạo order, xem status, refill...).
5. Paste chạy `export_1dg_network.js` để lấy JSON network.
6. Paste chạy `scrape_1dg_logged_in.js` để lấy JSON cấu trúc trang.
7. Gửi lại JSON đó để map thành endpoint/chức năng trong ytviews.

### Cách nhanh hơn: auto collect
Nếu muốn “học cả web” nhanh hơn, sau khi login 1DG hãy paste chạy `tools/auto_collect_1dg_full.js` trong Console.
Script này sẽ:
- hook network nếu chưa hook
- scrape trang hiện tại
- fetch các link nội bộ cùng origin để lấy title/counts/sample
- xuất ra 2 file JSON tải xuống: `1dg-auto-collect.json` và `1dg-network-log.json`

Lưu ý bảo mật: không chia sẻ full API key/cookie/token công khai. Trước khi gửi log nên che token nếu có.

## API docs
After start:
- http://127.0.0.1:8015/docs
- http://127.0.0.1:8015/redoc
