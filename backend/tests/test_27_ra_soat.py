"""Rà soát tên bài/tác giả (T4a) và cách đếm bài công khai (T4c)."""
import json

from app.db import SessionLocal
from app.models import Issue, TocEntry
from app.services import ra_soat
from app.services.toc import split_author

from helpers import P

# Các ví dụ trong đặc tả: (dòng mục lục in trong PDF, tên bài đang lưu sai, tác giả đang lưu sai)
SPLIT_EXAMPLES = [
    ("Đưa khoa học - kỹ thuật vào đời sống", "kỹ thuật vào đời sống", "Đưa khoa học"),
    ("Vũ Ngọc Hoàng - người nghĩ trước", "người nghĩ trước", "Vũ Ngọc Hoàng"),
    ('Tư tưởng "Chi bằng học" - Từ khát vọng khai dân trí đến động lực vươn mình trong kỷ nguyên số',
     "Từ khát vọng khai dân trí đến động lực vươn mình trong kỷ nguyên số", 'Tư tưởng "Chi bằng học"'),
    ("Cẩm Thanh - khúc hát xanh giữa sông nước miền quê Xứ Quảng",
     "khúc hát xanh giữa sông nước miền quê Xứ Quảng", "Cẩm Thanh"),
    ("Danh y - danh nhân văn hóa Hải Thượng Lãn Ông Lê Hữu Trác",
     "danh nhân văn hóa Hải Thượng Lãn Ông Lê Hữu Trác", "Danh y"),
    ("Trần Quý Cáp - một đại sĩ phu xứ Quảng", "một đại sĩ phu xứ Quảng", "Trần Quý Cáp"),
    ("Bảo tồn không gian kiến trúc văn hóa - lịch sử thành phố", "lịch sử thành phố", "Bảo tồn không gian kiến trúc văn hóa"),
]


def test_toc_import_keeps_dash_titles_whole():
    """Bộ đọc mục lục chỉ tách tác giả khi vế trái viết IN HOA."""
    for line, _, _ in SPLIT_EXAMPLES:
        assert split_author(line) == ("", line)
        assert split_author(f"NGUYỄN VĂN A - {line}") == ("Nguyễn Văn A", line)


def test_suggestions_from_pdf_toc():
    for line, bad_title, bad_author in SPLIT_EXAMPLES:
        s = ra_soat.suggest(bad_title, bad_author, [{"title": line, "author": "Ngô Văn Minh"}])
        assert (s["title"], s["author"]) == (line, "Ngô Văn Minh")
        assert ra_soat.flags(bad_title, bad_author, False), bad_title
    # tên bài đúng, chỉ thiếu tác giả
    assert ra_soat.suggest("Chuyển đổi số", "", [{"title": "Chuyển đổi số", "author": "Lê A"}])["author"] == "Lê A"
    # mục lục không tách tác giả: tách đang lưu đúng thì giữ, tách sai thì ghép lại
    assert ra_soat.suggest("Về chuyện chống tham nhũng", "Vũ Ngọc Hoàng", [{"title": "Vũ Ngọc Hoàng - Về chuyện chống tham nhũng", "author": ""}]) == {}
    s = ra_soat.suggest("người nghĩ trước", "Vũ Ngọc Hoàng", [{"title": "Vũ Ngọc Hoàng - người nghĩ trước", "author": ""}])
    assert (s["title"], s["author"]) == ("Vũ Ngọc Hoàng - người nghĩ trước", "")
    # không chắc thì để trống: không có trong mục lục, hoặc chỉ gần giống
    assert ra_soat.suggest("người nghĩ trước", "Vũ Ngọc Hoàng", []) == {}
    near = ra_soat.suggest("Ngôn ngữ diễn đạt của văn học dân gian", "", [{"title": "Ngôn ngữ diễn đạt của văn học dân gian xứ", "author": "A"}])
    assert "title" not in near and "gần giống" in near["note"]


def test_flags():
    assert "tên người ở đầu tên bài" in ra_soat.flags("TÔ THÚY NGA - Tác động của đô thị hóa", "Lê Hùng", False)
    assert "tên người ở đầu tên bài" in ra_soat.flags("Lê Đức Viên- Nghị quyết số 57-NQ/TW", "", False)
    assert "tác giả giống cụm từ" in ra_soat.flags("được trao giải", "12 công trình khoa học", False)
    assert ra_soat.flags("Một bài bình thường", "Nguyễn Thị Hoài Nam", False) == []
    assert ra_soat.flags("Một bài bình thường", "Lê Hùng và Trần An", True) == ["tên bài trùng"]


def _setup() -> list[int]:
    with SessionLocal() as db:
        issue = Issue(slug="so-thu-ra-soat", number=901, label="Số 901", year=2030, theme="Thử", published=False)
        db.add(issue)
        db.flush()
        rows = [TocEntry(slug=f"ra-soat-{i}", issue_id=issue.id, title=t, author=a, sort_order=i)
                for i, (_, t, a) in enumerate(SPLIT_EXAMPLES[:4])]
        db.add_all(rows)
        db.commit()
        return [r.id for r in rows]


def _state(ids):
    with SessionLocal() as db:
        return [(db.get(TocEntry, i).title, db.get(TocEntry, i).author, db.get(TocEntry, i).slug) for i in ids]


def test_apply_dry_run_undo(client, tmp_path, capsys):
    ids = _setup()
    before = _state(ids)
    toc = [{"title": line, "author": "Ngô Văn Minh"} for line, _, _ in SPLIT_EXAMPLES]
    with SessionLocal() as db:
        articles = [{"id": i, "title": db.get(TocEntry, i).title, "author": db.get(TocEntry, i).author, "page_label": "tr. 1"} for i in ids]
    rows = ra_soat.build_rows([{"number": 901, "articles": articles, "toc": toc}])
    rows[0][ra_soat.C_OK] = "có"
    rows[1][ra_soat.C_OK] = "Có"
    rows[2][ra_soat.C_OK] = "không"
    csv_path, log = str(tmp_path / "rs.csv"), tmp_path / "nhat-ky.json"
    ra_soat.write_csv(csv_path, rows)

    ra_soat.main(["ap-dung", csv_path])  # chạy thử
    assert "sẽ sửa 2 bài" in capsys.readouterr().out and _state(ids) == before and not log.exists()

    ra_soat.main(["ap-dung", csv_path, "--ghi", "--nhat-ky", str(log)])
    after = _state(ids)
    assert after[0] == (SPLIT_EXAMPLES[0][0], "Ngô Văn Minh", before[0][2])  # slug giữ nguyên
    assert after[1][0] == SPLIT_EXAMPLES[1][0]
    assert after[2:] == before[2:]  # dòng không duyệt giữ nguyên
    assert len(json.loads(log.read_text(encoding="utf-8"))) == 2

    capsys.readouterr()
    ra_soat.main(["ap-dung", csv_path, "--ghi", "--nhat-ky", str(tmp_path / "lan2.json")])  # chạy lại
    assert "Đã sửa 0 bài" in capsys.readouterr().out and _state(ids) == after and not (tmp_path / "lan2.json").exists()

    ra_soat.main(["hoan-tac", str(log)])
    assert _state(ids) == after
    ra_soat.main(["hoan-tac", str(log), "--ghi"])
    assert _state(ids) == before


def test_apply_skips_rows_changed_after_export():
    with SessionLocal() as db:
        e = db.query(TocEntry).filter(TocEntry.slug == "ra-soat-3").one()
        row = {ra_soat.C_ID: e.id, ra_soat.C_TITLE: "tên cũ lúc xuất", ra_soat.C_AUTHOR: e.author,
               ra_soat.C_NEW_TITLE: "tên mới", ra_soat.C_NEW_AUTHOR: "-", ra_soat.C_OK: "có"}
        changes, skipped = ra_soat.apply_rows(db, [row], write=True)
        assert changes == [] and "đã đổi" in skipped[0]
        db.rollback()
    with SessionLocal() as db:  # dọn dữ liệu thử
        db.delete(db.query(Issue).filter(Issue.number == 901).one())
        db.commit()


def test_semicolon_csv(tmp_path):
    p = tmp_path / "excel.csv"
    p.write_text(";".join(ra_soat.COLUMNS) + "\n" + ";".join(["1"] + ["x"] * 10) + "\n", encoding="utf-8-sig")
    assert ra_soat.read_csv(str(p))[0][ra_soat.C_ID] == "1"


def test_one_way_of_counting(client):
    """Trang chủ, thẻ số, trang chi tiết và tìm kiếm cùng bỏ "trang đầu số"."""
    listing = client.get(f"{P}/issues").json()
    assert listing["article_total"] == client.get(f"{P}/home").json()["stats"]["article_count"]
    with SessionLocal() as db:
        slug = db.query(TocEntry).join(Issue).filter(Issue.published.is_(True), TocEntry.is_front.is_(True)).first().issue.slug
    detail = client.get(f"{P}/issues/{slug}").json()
    listed = sum(len(g["items"]) for g in detail["groups"])
    assert detail["total"] == detail["issue"]["article_count"] == listed
    found = client.get(f"{P}/search", params={"issue": slug}).json()
    assert found["total"] == listed
    assert listing["article_total"] == sum(client.get(f"{P}/search", params={"issue": i["slug"]}).json()["total"] for i in listing["issues"])
