"""Migration Alembic trên DB kiểu cũ."""
import os

from app.models import Base


def test_alembic_migrations_on_existing_db(tmp_path):
    """DB cũ (chỉ có các bảng tạo bằng create_all) nâng cấp lên head được, chạy lại không lỗi, dữ liệu cũ giữ nguyên."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text

    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    old_shape = ("submissions", "users", "roles")  # users chưa có role_id, bảng roles chưa tồn tại
    legacy = [t for t in Base.metadata.sorted_tables if not t.info.get("alembic") and t.name not in old_shape]
    Base.metadata.create_all(eng, tables=legacy)
    with eng.begin() as c:
        c.execute(text(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(255) UNIQUE, password_hash VARCHAR(255), "
            "role VARCHAR(20), full_name VARCHAR(200) NOT NULL DEFAULT '', is_active BOOLEAN NOT NULL DEFAULT 1, "
            "created_at DATETIME DEFAULT CURRENT_TIMESTAMP)"))
        c.execute(text(
            "INSERT INTO users (id, email, password_hash, role, full_name) VALUES (1, 'qt@x.vn', 'h1', 'admin', 'QT'), "
            "(2, 'bt@x.vn', 'h2', 'editor', 'BT'), (3, 'ctv@x.vn', 'h3', 'contributor', ''), (4, 'la@x.vn', 'h4', 'root', '')"))
        # bảng submissions đúng hình dạng trước Alembic (chưa có toc_entry_id)
        c.execute(text(
            "CREATE TABLE submissions (id INTEGER PRIMARY KEY, code VARCHAR(16) UNIQUE, name VARCHAR(200), email VARCHAR(255), "
            "organization VARCHAR(300), phone VARCHAR(40), field_name VARCHAR(200), title VARCHAR(600), abstract TEXT, "
            "file_path VARCHAR(100), file_name VARCHAR(300), status VARCHAR(20), note_public TEXT, note_internal TEXT, "
            "created_at DATETIME, updated_at DATETIME)"))
        c.execute(text(
            "INSERT INTO submissions (code, name, email, organization, phone, field_name, title, abstract, file_path, "
            "file_name, status, created_at, updated_at) "
            "VALUES ('OLD1', 'A', 'a@x.vn', '', '', '', 'Bài cũ', 'tt', 'f', 'f', 'accepted', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        # banner đơn kiểu cũ trong cấu hình: phải được chuyển sang bảng banners
        # số đã công bố từ trước: phải được đánh dấu "đã báo" để không bị gửi thư "số mới" khi sửa
        c.execute(text("INSERT INTO issues (slug, number, label, year, theme, published, featured, created_at, updated_at) "
                       "VALUES ('so-cu', 1, 'Số 01', 2024, 'Cũ', 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP), "
                       "('so-nhap', 2, 'Số 02', 2024, 'Nháp', 0, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO settings (key, value) VALUES ('banner_url', '/media/banner/cu.jpg'), "
                       "('banner_link', '/issues'), ('banner_alt', 'Banner cũ'), ('issn', '2734-9098')"))
    cfg = Config()
    cfg.set_main_option("script_location", os.path.join(os.path.dirname(__file__), "..", "app", "migrations"))
    for _ in range(2):
        with eng.begin() as c:
            cfg.attributes["connection"] = c
            command.upgrade(cfg, "head")
    tables = set(inspect(eng).get_table_names())
    assert {"reviews", "submission_history", "user_sessions", "content_versions", "submission_files", "alembic_version"} <= tables
    insp = inspect(eng)
    assert "toc_entry_id" in {col["name"] for col in insp.get_columns("submissions")}
    assert all("publish_at" in {col["name"] for col in insp.get_columns(t)} for t in ("issues", "posts"))
    assert any(fk["referred_table"] == "toc_entries" for fk in insp.get_foreign_keys("submissions"))
    with eng.connect() as c:
        assert c.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0019_publishing_workflow"
        # 3 trang khung (0004) và trang "Thể lệ gửi bài" mà form gửi bài liên kết tới (0018)
        assert c.execute(text("SELECT count(*) FROM pages")).scalar() == 4
        assert tuple(c.execute(text("SELECT title, published, attachment_url FROM pages WHERE slug='the-le-gui-bai'")).one()) == (
            "Thể lệ gửi bài", 1, None)
        assert [tuple(r) for r in c.execute(text("SELECT image_url, link, alt, position FROM banners"))] == [
            ("/media/banner/cu.jpg", "/issues", "Banner cũ", "top")]
        assert {r[0] for r in c.execute(text("SELECT key FROM settings"))} == {"issn"}  # khóa banner cũ đã gỡ
        notified = dict(c.execute(text("SELECT slug, notified_at IS NOT NULL FROM issues")).all())
        assert notified == {"so-cu": 1, "so-nhap": 0}
        row = c.execute(text("SELECT status, toc_entry_id FROM submissions WHERE code='OLD1'")).one()
        assert tuple(row) == ("accepted", None)
        # vai trò dạng chuỗi chuyển thành khóa ngoại; giá trị lạ về cộng tác viên; dữ liệu người dùng giữ nguyên
        users = c.execute(text("SELECT u.email, u.password_hash, r.code FROM users u JOIN roles r ON r.id = u.role_id "
                               "ORDER BY u.id")).all()
        assert [tuple(u) for u in users] == [("qt@x.vn", "h1", "admin"), ("bt@x.vn", "h2", "editor"),
                                             ("ctv@x.vn", "h3", "contributor"), ("la@x.vn", "h4", "contributor")]
        assert c.execute(text("SELECT count(*) FROM roles")).scalar() == 3
    insp = inspect(eng)
    assert "role" not in {col["name"] for col in insp.get_columns("users")}
    assert any(fk["referred_table"] == "roles" for fk in insp.get_foreign_keys("users"))
    eng.dispose()
