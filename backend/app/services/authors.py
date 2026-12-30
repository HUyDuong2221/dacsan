"""Hồ sơ tác giả: khớp tên ghi ở mục lục và bài viết với hồ sơ do ban biên tập tạo.

Tên tác giả trong mục lục là chữ tự do ("TS. Nguyễn Văn A, Trần B"), không có khóa ngoại. Mỗi hồ sơ có tên chính và các
cách ghi khác (aliases, mỗi dòng một tên). Hai tên là một khi giống nhau sau khi bỏ học hàm học vị, dấu câu và hoa thường;
vẫn phân biệt dấu tiếng Việt. Chỉ tên đã có hồ sơ đang hiển thị mới có trang riêng, nên ô nhập nhầm không sinh ra trang rác.
"""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from ..models import Author, Issue, Post, TocEntry
from .chat_search import fold, normalize

_DEGREE = re.compile(r"^(?:(?:GS|PGS|TSKH|TS|THS|KTS|KS|BSCKII|BSCKI|BS|CKII|CKI|CN|DS|LS|NCS|NGND|NGƯT|TTND|TTƯT)(?:\.\s*|\s+|$))+", re.I)
_SEP = re.compile(r"\s*[,;\n]\s*|\s+(?:và|&|–|-)\s+")
# bút danh chung của tòa soạn, không phải một người
GENERIC = {"pv", "p v", "ban biên tập", "bbt", "tòa soạn", "nhiều tác giả"}


def bare(name: str) -> str:
    return " ".join(_DEGREE.sub("", name.strip()).split())


def key(name: str) -> str:
    return " ".join(re.findall(r"\w+", normalize(bare(name))))


def split_names(text: str | None) -> list[str]:
    """Các tên trong ô tác giả, giữ nguyên cách ghi; bỏ mẩu chỉ có học vị."""
    return [p for p in (" ".join(x.split()) for x in _SEP.split(text or "")) if key(p)]


def own_keys(a: Author) -> set[str]:
    return {k for k in map(key, [a.name, *(a.aliases or "").splitlines()]) if k}


def index(db: Session, published_only: bool = True) -> dict[str, Author]:
    q = select(Author).order_by(Author.id)
    if published_only:
        q = q.where(Author.published.is_(True))
    out: dict[str, Author] = {}
    for a in db.scalars(q):
        for k in own_keys(a):
            out.setdefault(k, a)
    return out


def linked(db: Session, text: str | None) -> list[dict]:
    """Tên trong ô tác giả kèm slug hồ sơ (None nếu chưa có); bare: tên bỏ học vị, dùng cho trích dẫn và SEO."""
    names = split_names(text)
    idx = index(db) if names else {}
    return [{"name": n, "bare": bare(n), "slug": idx[key(n)].slug if key(n) in idx else None} for n in names]


def entries(db: Session) -> list[TocEntry]:
    """Mọi bài công khai, số mới trước, không nạp toàn văn."""
    return db.scalars(select(TocEntry).join(Issue).where(Issue.published.is_(True), TocEntry.is_front.is_(False))
                      .options(defer(TocEntry.body), defer(TocEntry.lead))
                      .order_by(Issue.number.desc(), TocEntry.sort_order, TocEntry.id)).unique().all()


def posts(db: Session) -> list[Post]:
    return db.scalars(select(Post).where(Post.published.is_(True)).order_by(Post.published_at.desc().nullslast(), Post.id.desc())).all()


def given_name_order(a: Author):
    """Xếp theo tên gọi (từ cuối), rồi cả họ tên, như danh sách tiếng Việt thông thường."""
    k = key(a.name)
    return fold(k.split()[-1]) if k else "", fold(k), k
