"""Rà soát tên bài và tác giả bị tách sai trong mục lục.

Ba lệnh (chạy trong thư mục backend hoặc trong container backend):

    python -m app.services.ra_soat xuat --url https://... --pdf-dir thu-muc --out ra-soat-bai.csv
    python -m app.services.ra_soat ap-dung ra-soat-bai.csv --nhat-ky nhat-ky.json [--ghi]
    python -m app.services.ra_soat hoan-tac nhat-ky.json [--ghi]

`xuat` CHỈ ĐỌC (API công khai + PDF của từng số), không đụng cơ sở dữ liệu. `ap-dung` chỉ sửa các dòng
Ban biên tập ghi "có" ở cột duyệt. `ap-dung` và `hoan-tac` mặc định chạy thử; thêm --ghi mới ghi thật.
Đường dẫn (slug) của bài không bao giờ đổi.
"""
import argparse
import csv
import difflib
import json
import re
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

from .toc import extract_toc, split_author

COLUMNS = ["mã bài", "số", "trang", "tên hiện tại", "tác giả hiện tại", "loại nghi vấn", "tên đề xuất",
           "tác giả đề xuất", "căn cứ", "Ban biên tập duyệt (có/không)", "ghi chú"]
C_ID, C_TITLE, C_AUTHOR, C_NEW_TITLE, C_NEW_AUTHOR, C_OK = (COLUMNS[i] for i in (0, 3, 4, 6, 7, 9))
CLEAR = "-"  # ghi "-" ở cột "tác giả đề xuất" để xóa tác giả; để trống là giữ nguyên
USER_AGENT = "audit-script/1.0"
SURNAMES = set("""Nguyễn Trần Lê Phạm Huỳnh Hoàng Phan Vũ Võ Đặng Bùi Đỗ Hồ Ngô Dương Lý Đinh Mai Trương Lâm Tô
Đào Đoàn Vương Trịnh Lưu Thái Châu Tạ Phùng Tần Cao Hà Chu Quách Tôn Kiều Lương Tăng Thân""".split())
NAME_DASH = re.compile(r"^((?:\w+\s+){1,4}\w+)\s*[-–—]\s*(.+)$")


def clean(s: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", s or "").split())


def key(s: str | None) -> str:
    """Khóa so khớp: bỏ hoa thường và dấu câu, giữ dấu tiếng Việt."""
    return " ".join(re.findall(r"\w+", clean(s).lower()))


def looks_like_phrase(author: str) -> bool:
    words = re.findall(r"\w+", clean(author))
    return bool(words) and (words[0][0].isdigit() or any(w[0].islower() and w != "và" for w in words))


def name_at_start(title: str) -> tuple[str, str] | None:
    """(tên người, phần còn lại) nếu tên bài mở đầu bằng "Họ Tên - ..." (in hoa hoặc viết thường)."""
    author, rest = split_author(title)
    if author:
        return author, rest
    m = NAME_DASH.match(clean(title))
    if m and all(w[0].isupper() for w in m[1].split()) and m[1].split()[0].title() in SURNAMES:
        return m[1].title() if m[1].isupper() else m[1], m[2]
    return None


def flags(title: str, author: str, duplicated: bool) -> list[str]:
    out = []
    if not clean(author):
        out.append("thiếu tác giả")
    first = next((c for c in title if c.isalpha()), "")
    if first.islower():
        out.append("tên bài bắt đầu chữ thường")
    if name_at_start(title):
        out.append("tên người ở đầu tên bài")
    if looks_like_phrase(author):
        out.append("tác giả giống cụm từ")
    if duplicated:
        out.append("tên bài trùng")
    return out


def _junk(item: dict) -> bool:
    """Dòng mục lục PDF bị dính nhiều bài: còn cụm chữ in hoa của tên tác giả bên trong tên bài."""
    words = re.findall(r"\w+", item["title"])
    run = 0
    for w in words:
        run = run + 1 if len(w) > 1 and w.isupper() and w[0] in "".join(s[0] for s in SURNAMES) else 0
        if run >= 3:
            return True
    return False


def suggest(title: str, author: str, pdf_items: list[dict]) -> dict:
    """Đề xuất từ mục lục PDF của chính số đó.

    Chỉ đề xuất khi chữ khớp HOÀN TOÀN (không tính hoa thường, dấu câu); gần giống thì chỉ ghi chú.
    """
    title, author = clean(title), clean(author)
    stored = {key(title), key(f"{author} {title}")}
    exact = []
    for it in pdf_items:
        p_title, p_author = clean(it["title"]), clean(it["author"])
        if _junk(it):
            continue
        if key(p_title) in stored or key(f"{p_author} {p_title}") in stored:
            exact.append((p_title, p_author))
    if len({(key(t), key(a)) for t, a in exact}) == 1:
        p_title, p_author = exact[0]
        same_title = key(p_title) == key(title)
        if same_title and (not p_author or key(p_author) == key(author)):
            return {}
        # PDF không tách được tác giả và dòng in = tác giả + tên đang lưu: cách tách hiện tại vẫn đúng,
        # trừ khi có dấu hiệu tách sai (tên bài mở đầu chữ thường, "tác giả" là một cụm từ)
        first = next((c for c in title if c.isalpha()), "")
        if not same_title and not p_author and not (first.islower() or looks_like_phrase(author)):
            return {}
        # tên bài giữ nguyên chữ đang lưu khi chỉ khác hoa thường/dấu câu; chỉ bổ sung tác giả
        return {"title": title if same_title else p_title, "author": p_author,
                "basis": f"Mục lục PDF: {p_author + ' | ' if p_author else ''}{p_title}"}
    best, score = None, 0.0
    for it in pdf_items:
        for cand in (it["title"], f"{it['author']} {it['title']}"):
            r = difflib.SequenceMatcher(None, key(f"{author} {title}"), key(cand)).ratio()
            if r > score:
                best, score = it, r
    if best and score >= 0.8:
        return {"note": f"Mục lục PDF gần giống, cần xem tay: {best['author'] or '(không tác giả)'} | {best['title']}"}
    return {}


def build_rows(issues: list[dict]) -> list[dict]:
    """issues: [{"number", "articles": [{"id","title","author","page_label"}], "toc": [mục lục PDF]}]."""
    seen = Counter(key(a["title"]) for i in issues for a in i["articles"])
    rows = []
    for issue in issues:
        for a in issue["articles"]:
            title, author = clean(a["title"]), clean(a["author"])
            found = flags(title, author, seen[key(a["title"])] > 1)
            s = suggest(title, author, issue["toc"])
            notes = [s["note"]] if "note" in s else []
            if "title" in s and "tên người ở đầu tên bài" not in found and not found:
                found = ["khác mục lục PDF"]
            guess = name_at_start(title)
            if guess and "title" not in s:
                notes.append(f"Có thể «{guess[0]}» là tác giả hoặc đồng tác giả, cũng có thể là nhân vật của bài; cần đối chiếu bản in")
            row = dict.fromkeys(COLUMNS, "")
            row.update({C_ID: a["id"], "số": issue["number"], "trang": a["page_label"], C_TITLE: title, C_AUTHOR: author,
                        "loại nghi vấn": "; ".join(found), "ghi chú": " / ".join(notes)})
            if "title" in s:
                new_author = s["author"] or (CLEAR if looks_like_phrase(author) else author)
                row.update({C_NEW_TITLE: s["title"], C_NEW_AUTHOR: new_author, "căn cứ": s["basis"]})
            rows.append(row)
    return rows


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COLUMNS)
        w.writeheader()
        w.writerows(rows)


def read_csv(path: str) -> list[dict]:
    """Đọc cả tệp Excel lưu lại bằng dấu ";" (máy đặt vùng Việt Nam)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        head = f.readline()
        f.seek(0)
        rows = list(csv.DictReader(f, delimiter=";" if head.count(";") > head.count(",") else ","))
    missing = [c for c in (C_ID, C_TITLE, C_AUTHOR, C_NEW_TITLE, C_NEW_AUTHOR, C_OK) if rows and c not in rows[0]]
    if missing:
        raise SystemExit(f"Tệp CSV thiếu cột: {', '.join(missing)}")
    return rows


# ---------- xuất (chỉ đọc) ----------
def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def fetch_issues(base: str, pdf_dir: str) -> list[dict]:
    base = base.rstrip("/")
    pdfs = Path(pdf_dir)
    pdfs.mkdir(parents=True, exist_ok=True)
    out = []
    listing = json.loads(_get(f"{base}/api/v1/public/issues"))["issues"]
    for card in sorted(listing, key=lambda i: i["number"]):
        d = json.loads(_get(f"{base}/api/v1/public/issues/{card['slug']}"))
        toc = []
        if card.get("pdf_url"):
            path = pdfs / f"{card['number']:02d}.pdf"
            if not path.exists():
                url = card["pdf_url"]
                path.write_bytes(_get(url if url.startswith("http") else base + url))
            try:
                toc = extract_toc(str(path))["items"]
            except ValueError as e:
                print(f"Số {card['number']}: {e}")
        articles = d["front"] + [a for g in d["groups"] for a in g["items"]]
        print(f"Số {card['number']}: {len(articles)} bài, mục lục PDF {len(toc)} dòng")
        out.append({"number": card["number"], "articles": articles, "toc": toc})
    return out


# ---------- áp dụng / hoàn tác ----------
def _approved(v: str | None) -> bool:
    return clean(v).lower() in {"có", "co", "x", "yes"}


def apply_rows(db, rows: list[dict], write: bool) -> tuple[list[dict], list[str]]:
    """Trả (thay đổi, dòng bỏ qua). Không commit. Chỉ sửa khi giá trị hiện tại còn đúng như lúc xuất."""
    from ..models import TocEntry

    changes, skipped = [], []
    for row in rows:
        if not _approved(row.get(C_OK)):
            continue
        ref = clean(str(row.get(C_ID)))
        entry = db.get(TocEntry, int(ref)) if ref.isdigit() else None
        if not entry:
            skipped.append(f"{ref}: không có bài này")
            continue
        now = {"title": clean(entry.title), "author": clean(entry.author)}
        new_title, new_author = clean(row.get(C_NEW_TITLE)), clean(row.get(C_NEW_AUTHOR))
        was = {"title": clean(row.get(C_TITLE)), "author": clean(row.get(C_AUTHOR))}
        target = {"title": new_title or was["title"],
                  "author": "" if new_author == CLEAR else new_author or was["author"]}
        if target == was:
            skipped.append(f"{ref}: đã duyệt nhưng không có đề xuất")
        elif now == target:
            skipped.append(f"{ref}: đã áp dụng từ trước")
        elif now != was:
            skipped.append(f"{ref}: tên hoặc tác giả đã đổi sau khi xuất, cần xem lại")
        elif len(target["title"]) > 600 or len(target["author"]) > 300:
            skipped.append(f"{ref}: tên hoặc tác giả quá dài")
        else:
            changes.append({"id": entry.id, "old": {"title": entry.title, "author": entry.author}, "new": target})
            if write:
                entry.title, entry.author = target["title"], target["author"]
    return changes, skipped


def undo_changes(db, changes: list[dict], write: bool) -> tuple[list[dict], list[str]]:
    from ..models import TocEntry

    done, skipped = [], []
    for c in changes:
        entry = db.get(TocEntry, c["id"])
        if not entry or {"title": entry.title, "author": entry.author} != c["new"]:
            skipped.append(f"{c['id']}: giá trị hiện tại khác lúc áp dụng, giữ nguyên")
            continue
        done.append(c)
        if write:
            entry.title, entry.author = c["old"]["title"], c["old"]["author"]
    return done, skipped


def _report(changes: list[dict], skipped: list[str], write: bool, undo: bool = False) -> None:
    for c in changes:
        a, b = (c["new"], c["old"]) if undo else (c["old"], c["new"])
        print(f"{c['id']}: [{a['author']}] {a['title']}  ->  [{b['author']}] {b['title']}")
    for s in skipped:
        print("Bỏ qua", s)
    print(f"{'Đã sửa' if write else 'Chạy thử, sẽ sửa'} {len(changes)} bài; bỏ qua {len(skipped)}.")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("xuat")
    x.add_argument("--url", required=True)
    x.add_argument("--pdf-dir", required=True)
    x.add_argument("--out", required=True)
    for name, arg in (("ap-dung", "csv"), ("hoan-tac", "log")):
        p = sub.add_parser(name)
        p.add_argument(arg)
        p.add_argument("--ghi", action="store_true", help="ghi thật (mặc định chỉ chạy thử)")
        if name == "ap-dung":
            p.add_argument("--nhat-ky", help="tệp lưu giá trị cũ, bắt buộc khi --ghi")
    args = ap.parse_args(argv)

    if args.cmd == "xuat":
        rows = build_rows(fetch_issues(args.url, args.pdf_dir))
        write_csv(args.out, rows)
        print(f"{len(rows)} bài; {sum(bool(r['loại nghi vấn']) for r in rows)} bài có nghi vấn; "
              f"{sum(bool(r[C_NEW_TITLE]) for r in rows)} bài có đề xuất. Đã ghi {args.out}")
        return

    from ..db import SessionLocal

    with SessionLocal() as db:
        if args.cmd == "ap-dung":
            if args.ghi and (not args.nhat_ky or Path(args.nhat_ky).exists()):
                raise SystemExit("Khi --ghi cần --nhat-ky là một tệp CHƯA tồn tại (để không ghi đè giá trị cũ)")
            changes, skipped = apply_rows(db, read_csv(args.csv), args.ghi)
            if args.ghi and changes:
                # ghi nhật ký trước khi commit: thà thừa nhật ký còn hơn đã sửa mà mất giá trị cũ
                Path(args.nhat_ky).write_text(json.dumps(changes, ensure_ascii=False, indent=1), encoding="utf-8")
                db.commit()
            _report(changes, skipped, args.ghi)
        else:
            changes, skipped = undo_changes(db, json.loads(Path(args.log).read_text(encoding="utf-8")), args.ghi)
            if args.ghi:
                db.commit()
            _report(changes, skipped, args.ghi, undo=True)


if __name__ == "__main__":
    main()
