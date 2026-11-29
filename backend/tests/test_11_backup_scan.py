"""Quét mã độc tệp tải lên (clamd giả) và sao lưu."""
import os

import pytest

from app.security import reset_fails
from helpers import A, P, _form, _login


EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.fixture()
def fake_clamd(monkeypatch):
    """clamd giả: PING -> PONG; SCAN <path> -> FOUND nếu tệp chứa chuỗi EICAR."""
    import socket
    import threading

    from app.config import settings

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    port = srv.getsockname()[1]
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            with conn:
                buf = b""
                while not buf.endswith(b"\0"):
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                cmd = buf.rstrip(b"\0").decode()
                if cmd == "zPING":
                    reply = "PONG"
                elif cmd.startswith("zSCAN "):
                    path = cmd[6:]
                    with open(path, "rb") as f:
                        reply = f"{path}: Eicar-Test-Signature FOUND" if EICAR in f.read() else f"{path}: OK"
                else:
                    reply = "UNKNOWN COMMAND"
                conn.sendall(reply.encode() + b"\0")

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    monkeypatch.setattr(settings, "clamav_host", "127.0.0.1")
    monkeypatch.setattr(settings, "clamav_port", port)
    yield port
    stop.set()
    srv.close()


def test_upload_malware_scan(client, auth, fake_clamd, monkeypatch):
    from app.config import settings

    media = os.environ["MEDIA_DIR"]
    before = set(os.listdir(media))
    ok = client.post(f"{A}/upload", headers=auth, files={"file": ("sach.pdf", b"%PDF-1.4 sach se", "application/pdf")})
    assert ok.status_code == 200
    bad = client.post(f"{A}/upload", headers=auth, files={"file": ("doc-hai.pdf", b"%PDF " + EICAR, "application/pdf")})
    assert bad.status_code == 422 and "Eicar-Test-Signature" in bad.json()["detail"]
    after = set(os.listdir(media))
    assert len(after - before) == 1  # tệp có mã độc đã bị xóa, chỉ còn tệp sạch
    log = client.get(f"{A}/audit-logs", headers=auth, params={"action": "malware"}).json()["items"][0]
    assert "doc-hai.pdf" in log["summary"] and log["action_label"] == "Chặn tệp có mã độc" and log["user_email"] == "admin@test.vn"
    # bản thảo tác giả gửi cũng được quét
    reset_fails()
    priv = os.environ["PRIVATE_DIR"]
    n = len(os.listdir(priv))
    r = client.post(f"{P}/submissions", data=_form(title="Bài có tệp độc hại"), files={"file": ("ban-thao.docx", b"PK" + EICAR, "application/octet-stream")})
    assert r.status_code == 422 and len(os.listdir(priv)) == n
    # máy quét không hoạt động: mặc định từ chối (fail-closed), có thể cấu hình vẫn nhận
    monkeypatch.setattr(settings, "clamav_port", 1)
    down = client.post(f"{A}/upload", headers=auth, files={"file": ("x.pdf", b"%PDF sach", "application/pdf")})
    assert down.status_code == 503 and set(os.listdir(media)) == after
    monkeypatch.setattr(settings, "clamav_fail_open", True)
    assert client.post(f"{A}/upload", headers=auth, files={"file": ("y.pdf", b"%PDF sach", "application/pdf")}).status_code == 200
    reset_fails()


def test_backups(client, auth, tmp_path, monkeypatch):
    import json
    import os
    import time

    from app.config import settings

    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    d = client.get(f"{A}/backups", headers=auth).json()
    assert d["enabled"] and d["files"] == [] and d["stale"] is True and d["scanner"]["enabled"] is False
    (tmp_path / "dacsan-20261120-020000.tar.gz").write_bytes(b"cu")
    (tmp_path / "dacsan-20261122-020000.tar.gz").write_bytes(b"moi nhat")
    (tmp_path / "khac.txt").write_text("bo qua")
    (tmp_path / "status.json").write_text(json.dumps({"time": "2026-11-22T02:00:05+0700", "ok": True, "file": "dacsan-20261122-020000.tar.gz", "size": 8, "message": "Sao lưu thành công"}))
    d = client.get(f"{A}/backups", headers=auth).json()
    assert [f["name"] for f in d["files"]] == ["dacsan-20261122-020000.tar.gz", "dacsan-20261120-020000.tar.gz"]
    assert d["status"]["ok"] is True and d["stale"] is False
    # sao lưu hằng tuần: 7 ngày chưa cảnh báo, quá 8 ngày thì cảnh báo
    for days, stale in ((7, False), (9, True)):
        then = time.time() - days * 86400
        for f in tmp_path.glob("dacsan-*"):
            os.utime(f, (then, then))
        assert client.get(f"{A}/backups", headers=auth).json()["stale"] is stale
    # sao lưu ngay = ghi tệp yêu cầu cho container backup
    assert client.post(f"{A}/backups/run", headers=auth).json() == {"requested": True}
    assert (tmp_path / ".request").exists() and client.get(f"{A}/backups", headers=auth).json()["requested"] is True
    # đang sao lưu = bảo trì: khóa ghi, vẫn đọc được, trang công khai biết để hiện thông báo
    state = lambda: client.get(f"{P}/maintenance").json()  # noqa: E731
    assert state() == {"active": True, "kind": "backup", "restore": None}
    assert client.post(f"{A}/backups/run", headers=auth).status_code == 503
    (tmp_path / ".running").write_text("1")
    (tmp_path / ".request").unlink()
    assert state()["kind"] == "backup"
    # tệp đánh dấu bỏ quên quá lâu (container chết) không giữ website ở trạng thái bảo trì
    for name, age in ((".running", 3 * 3600), (".request", 600)):
        (tmp_path / name).write_text("1")
        os.utime(tmp_path / name, (time.time() - age,) * 2)
    assert state()["active"] is False
    (tmp_path / ".running").unlink()
    (tmp_path / ".request").unlink()
    # tải về bằng link ký ngắn hạn
    assert client.post(f"{A}/backups/../../etc/passwd/download-link", headers=auth).status_code in (404, 405)
    assert client.post(f"{A}/backups/khac.txt/download-link", headers=auth).status_code == 404
    link = client.post(f"{A}/backups/dacsan-20261122-020000.tar.gz/download-link", headers=auth).json()
    r = client.get(link["url"])
    assert r.status_code == 200 and r.content == b"moi nhat" and "attachment" in r.headers["content-disposition"]
    assert client.get(f"{A}/backups/download", params={"token": "rac"}).status_code == 403
    # token đăng nhập không dùng làm link tải; link tải không dùng làm phiên đăng nhập
    assert client.get(f"{A}/backups/download", params={"token": auth["Authorization"][7:]}).status_code == 403
    tok = link["url"].split("token=")[1]
    assert client.get(f"{A}/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    dl = client.get(f"{A}/audit-logs", headers=auth, params={"entity": "backups", "action": "download"}).json()["items"][0]
    assert dl["summary"] == "dacsan-20261122-020000.tar.gz" and dl["user_email"] == "admin@test.vn"
    # chỉ quản trị viên
    client.post(f"{A}/users", headers=auth, json={"email": "bt9@t.vn", "password": "editor-pass-9", "role": "editor"})
    _, he = _login(client, "bt9@t.vn", "editor-pass-9")
    assert client.get(f"{A}/backups", headers=he).status_code == 403
    assert client.post(f"{A}/backups/run", headers=he).status_code == 403
    assert client.post(f"{A}/backups/dacsan-20261122-020000.tar.gz/download-link", headers=he).status_code == 403
    assert client.post(f"{A}/backups/dacsan-20261122-020000.tar.gz/restore", headers=he,
                       json={"password": "editor-pass-9", "confirm": "KHÔI PHỤC"}).status_code == 403
    uid = next(u["id"] for u in client.get(f"{A}/users", headers=auth).json() if u["email"] == "bt9@t.vn")
    client.delete(f"{A}/users/{uid}", headers=auth)


def test_restore(client, auth, tmp_path, monkeypatch):
    """Phần backend của khôi phục: xác nhận, khóa ghi, hoàn tất sau khi container đổi database, đăng xuất phiên cũ."""
    import json
    import time

    from app.config import settings
    from app.services import restore

    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    reset_fails()
    name = "dacsan-20261122-020000.tar.gz"
    (tmp_path / name).write_bytes(b"x")
    url = f"{A}/backups/{name}/restore"
    good = {"password": "secret-pass", "confirm": "khôi phục"}

    def container(rid, state, message="", safety="", epoch=None):
        """Giả lập container backup ghi trạng thái."""
        (tmp_path / "restore-status.json").write_text(json.dumps({
            "id": rid, "state": state, "file": name, "safety": safety, "message": message,
            "epoch": int(time.time()) if epoch is None else epoch}), encoding="utf-8")

    # xác nhận: đúng tệp, đúng chữ, đúng mật khẩu (sai mật khẩu KHÔNG trả 401 để không bị đăng xuất)
    assert client.post(f"{A}/backups/dacsan-20000101-000000.tar.gz/restore", headers=auth, json=good).status_code == 404
    assert client.post(url, headers=auth, json={**good, "confirm": "ok"}).status_code == 422
    assert client.post(url, headers=auth, json={**good, "password": "sai"}).status_code == 400
    assert not (tmp_path / ".restore").exists()
    assert client.post(url, json=good).status_code == 401

    assert client.post(url, headers=auth, json=good).json() == {"requested": True}
    rid, file = (tmp_path / ".restore").read_text().split()
    assert file == name
    d = client.get(f"{A}/backups", headers=auth).json()["restore"]
    assert d["state"] == "queued" and d["file"] == name
    assert client.post(url, headers=auth, json=good).status_code == 503
    assert restore.maintenance() == "restore" and restore.busy()  # vừa gửi yêu cầu là vào bảo trì

    # container đang chạy: khóa mọi thao tác ghi, vẫn đọc được
    (tmp_path / ".restore").unlink()
    for state in ("running", "swapping", "swapped"):
        container(rid, state, "đang làm", epoch=int(time.time()) - 5 if state != "swapped" else None)
        r = client.post(f"{A}/backups/run", headers=auth)
        assert r.status_code == 503 and "khôi phục" in r.json()["detail"]
        assert client.post("/api/v1/public/subscribe", json={"email": "a@b.vn"}).status_code == 503
        assert client.get("/api/health").status_code == 200
    # đã đổi database: phiên đăng nhập cũ hết hiệu lực ngay
    container(rid, "swapped", safety="dacsan-20261129-000000.tar.gz", epoch=int(time.time()) + 2)
    assert client.get(f"{A}/auth/me", headers=auth).status_code == 401

    # backend hoàn tất: chạy lại init_db, ghi nhật ký, mở khóa
    container(rid, "swapped", safety="dacsan-20261129-000000.tar.gz", epoch=int(time.time()) - 1)
    calls = []
    restore.tick(lambda: calls.append(1))
    restore.tick(lambda: calls.append(1))  # mỗi yêu cầu chỉ xử lý một lần
    assert calls == [1] and not restore.maintenance()
    assert client.get(f"{A}/auth/me", headers=auth).status_code == 401
    time.sleep(1)  # iat tính theo giây
    _, new = _login(client, "admin@test.vn", "secret-pass")
    d = client.get(f"{A}/backups", headers=new).json()["restore"]
    assert d["state"] == "done" and d["safety"] == "dacsan-20261129-000000.tar.gz"
    log = client.get(f"{A}/audit-logs", headers=new, params={"entity": "backups", "action": "restore_done"}).json()["items"][0]
    assert log["user_email"] == "admin@test.vn" and name in log["summary"]

    # lần khôi phục thất bại: không đăng xuất, mở khóa, hiện lỗi; yêu cầu mới vẫn gửi được
    assert client.post(url, headers=new, json=good).status_code == 200
    rid2 = (tmp_path / ".restore").read_text().split()[0]
    assert int(rid2) > int(rid)
    (tmp_path / ".restore").unlink()
    container(rid2, "failed", "Nạp cơ sở dữ liệu lỗi")
    d = client.get(f"{A}/backups", headers=new).json()["restore"]
    assert d["state"] == "failed" and "lỗi" in d["message"] and not restore.maintenance()
    restore.tick(lambda: calls.append(2))
    assert calls == [1] and client.get(f"{A}/auth/me", headers=new).status_code == 200

    # trạng thái kẹt quá lâu và yêu cầu quá hạn không giữ khóa mãi
    container(str(int(rid2) + 1), "running", epoch=int(time.time()) - restore.STUCK_SECONDS - 1)
    assert not restore.maintenance() and not restore.busy()
    (tmp_path / ".restore").write_text(f"{int(time.time()) - restore.QUEUE_SECONDS - 5}\n{name}\n")
    assert not restore.busy()

    # sai mật khẩu nhiều lần bị chặn
    codes = [client.post(url, headers=new, json={**good, "password": "sai"}).status_code for _ in range(6)]
    assert codes[-1] == 429
    reset_fails()
