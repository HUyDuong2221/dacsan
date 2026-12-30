import math
import re
from collections import Counter
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import BANNER_POSITIONS, Activity, Author, Banner, Field, Issue, Page, Post, Setting, Spotlight, TocEntry
from ..security import chat_limiter, client_ip, preview_issue_id, search_limiter
from ..services import authors as people, chat_search, mailer
from ..services.util import headings, html_add_heading_ids, html_excerpt, html_first_image

router = APIRouter()
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- serializers ----------
def has_text(a: TocEntry) -> bool:
    return bool(a.body and a.body.strip())


def article_card(a: TocEntry) -> dict:
    return {
        "id": a.id,
        "slug": a.slug,
        "title": a.title,
        "author": a.author,
        "page_label": a.page_label,
        "field": a.field.name if a.field else None,
        "issue": {"slug": a.issue.slug, "label": a.issue.label},
        "has_fulltext": has_text(a),
    }


def issue_card(i: Issue, counts: dict[int, int]) -> dict:
    n = counts.get(i.id) or i.printed_articles or 0
    return {
        "slug": i.slug,
        "number": i.number,
        "label": i.label,
        "title": i.title,
        "published_at": i.published_at.isoformat() if i.published_at else None,
        "theme": i.theme,
        "summary": i.summary,
        "cover_url": i.cover_url,
        "pdf_url": i.pdf_url,
        "page_count": i.page_count,
        "article_count": n,
    }


# Một cách đếm "bài công khai" cho trang chủ, thẻ số, trang chi tiết số và trang tìm kiếm: mọi dòng mục lục
# trừ "trang đầu số" (trang chi tiết số gọi phần này là "mục", không tính là bài).
COUNTED = TocEntry.is_front.is_(False)


def counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(TocEntry.issue_id, func.count()).where(COUNTED).group_by(TocEntry.issue_id)
    ).all()
    return {r[0]: r[1] for r in rows}


def published_articles():
    return select(TocEntry).join(Issue).where(Issue.published.is_(True))


def article_total(db: Session) -> int:
    """Số bài của các số đã công bố, xem COUNTED. Dùng chung cho trang chủ và trang Đặc san."""
    return db.scalar(
        select(func.count()).select_from(TocEntry).join(Issue)
        .where(Issue.published.is_(True), COUNTED)
    ) or 0


def visible_articles(preview_id: int | None):
    """Như published_articles, cộng thêm các bài của số đang được xem trước (token hợp lệ)."""
    if preview_id is None:
        return published_articles()
    return select(TocEntry).join(Issue).where(or_(Issue.published.is_(True), Issue.id == preview_id))


def activity_dict(a: Activity) -> dict:
    return {"id": a.id, "title": a.title, "kind": a.kind, "date": a.event_date.isoformat() if a.event_date else None, "url": a.url, "content": a.content, "attachment_url": a.attachment_url}


def sections_of(entries) -> list[str]:
    """Các phần (chuyên mục) của một số, theo thứ tự xuất hiện trong mục lục."""
    out: list[str] = []
    for e in entries:
        if e.field and e.field.name not in out:
            out.append(e.field.name)
    return out


def ordered(q):
    return q.order_by(TocEntry.sort_order, TocEntry.id)


def latest_issue(db: Session) -> Issue | None:
    return db.scalars(select(Issue).where(Issue.published.is_(True)).order_by(Issue.number.desc())).first()


def spotlight_items(db: Session, limit: int | None = None) -> list[dict]:
    """Tiêu điểm đã chọn trong quản trị, theo thứ tự sắp xếp. Bỏ qua nội dung đã xóa hoặc chưa công bố.
    Mỗi mục có kind (issue|activity|page|post), tiêu đề, tóm tắt, ảnh, đường dẫn; title/excerpt/image_url nhập tay được ưu tiên."""
    out: list[dict] = []
    rows = db.scalars(select(Spotlight).where(Spotlight.published.is_(True)).order_by(Spotlight.sort_order, Spotlight.id)).all()
    for r in rows:
        if r.issue_id:
            i = db.get(Issue, r.issue_id)
            if not i or not i.published:
                continue
            it = {"kind": "issue", "slug": i.slug, "label": i.label, "kicker": f"Đặc san {i.label.lower()}",
                  "title": i.title or i.theme, "excerpt": i.summary or "", "href": f"/issues/{i.slug}", "img": i.cover_url,
                  "date": i.published_at.isoformat() if i.published_at else None}
        elif r.activity_id:
            a = db.get(Activity, r.activity_id)
            if not a or not a.published:
                continue
            it = {"kind": "activity", "kicker": a.kind or "Hoạt động", "title": a.title, "excerpt": html_excerpt(a.content),
                  "href": f"/tin-hoat-dong/{a.id}", "img": html_first_image(a.content),
                  "date": a.event_date.isoformat() if a.event_date else None}
        elif r.page_id:
            pg = db.get(Page, r.page_id)
            if not pg or not pg.published:
                continue
            it = {"kind": "page", "kicker": "Giới thiệu", "title": pg.title, "excerpt": html_excerpt(pg.content),
                  "href": f"/trang/{pg.slug}", "img": html_first_image(pg.content), "date": None}
        elif r.post_id:
            po = db.get(Post, r.post_id)
            if not po or not po.published:
                continue
            it = {"kind": "post", "kicker": po.author or "Bài viết", "title": po.title, "excerpt": html_excerpt(po.body),
                  "href": f"/bai-viet/{po.slug}", "img": po.cover_url or html_first_image(po.body),
                  "date": po.published_at.isoformat() if po.published_at else None}
        else:
            continue
        it["key"] = f"spot-{r.id}"
        it["title"] = r.title or it["title"]
        it["excerpt"] = r.excerpt or it["excerpt"]
        it["img"] = r.image_url or it["img"]
        out.append(it)
        if limit and len(out) >= limit:
            break
    return out


# ---------- endpoints ----------
# Ô thông tin chân trang: chỗ còn để trong ngoặc vuông ("[Số nhà, đường]", "[email]") là chữ mẫu, không được ra website.
CONTACT_KEYS = ("contact", "license", "address", "phone", "email", "license_no", "license_authority", "license_date")
PLACEHOLDER_RE = re.compile(r"\[[^\]]*\]")


@router.get("/site")
def site(db: Session = Depends(get_db)):
    out = {s.key: s.value for s in db.scalars(select(Setting))}
    for k in CONTACT_KEYS:  # bỏ cả dòng còn chữ mẫu
        if k in out:
            out[k] = "\n".join(x for x in (out[k] or "").splitlines() if x.strip() and not PLACEHOLDER_RE.search(x))
    return out


@router.get("/features")
def features(db: Session = Depends(get_db)):
    """Phần nào đang bật trên website: trợ lý (cấu hình máy chủ) và mục Nghiên cứu – Trao đổi (khi đã có bài)."""
    has_research = db.scalar(published_articles().where(TocEntry.is_research.is_(True)).limit(1)) is not None
    has_authors = db.scalar(select(Author.id).where(Author.published.is_(True)).limit(1)) is not None
    return {"assistant": settings.assistant_enabled, "research": has_research, "authors": has_authors}


@router.get("/home")
def home(db: Session = Depends(get_db)):
    c = counts(db)
    latest = latest_issue(db)
    site_ = {s.key: s.value for s in db.scalars(select(Setting))}
    slides = []
    # Tiêu điểm: các mục chọn trong quản trị "Tiêu điểm" (số đặc san, hoạt động, trang nội dung, bài viết), tối đa 10.
    spot = spotlight_items(db, 10)
    for it in spot:
        slides.append({k: it[k] for k in ("key", "kicker", "title", "excerpt", "href", "img")} | {"kind": it["kind"]})
    featured = []
    if not spot:  # chưa chọn mục tiêu điểm nào: giữ cách hiển thị cũ (số mới nhất + bài nổi bật)
        if latest:
            slides.append({
                "key": f"issue-{latest.slug}",
                "kicker": f"Đặc san {latest.label.lower()}",
                "title": latest.title or latest.theme,
                "excerpt": site_.get("hero_intro", ""),
                "href": f"/issues/{latest.slug}",
                "img": latest.cover_url,
            })
        featured = db.scalars(
            ordered(published_articles().where(TocEntry.featured.is_(True), TocEntry.is_front.is_(False))).limit(5)
        ).unique().all()
    for a in featured:
        slides.append({
            "key": a.slug,
            "kicker": " · ".join(x for x in (a.author, a.page_label) if x),
            "title": a.title,
            "excerpt": a.hero_excerpt or a.lead or "",
            "href": f"/articles/{a.slug}",
        })
    in_issue = []
    if latest:
        in_issue = db.scalars(ordered(published_articles().where(TocEntry.issue_id == latest.id))).unique().all()
    acts = db.scalars(select(Activity).where(Activity.published.is_(True)).order_by(Activity.event_date.desc().nullslast()).limit(5)).all()
    n_issues, y0, y1 = db.execute(
        select(func.count(), func.min(Issue.year), func.max(Issue.year)).where(Issue.published.is_(True))
    ).one()
    n_articles = article_total(db)
    # Chuyên mục: mỗi số đặc san thuộc một chuyên mục qua "Chủ đề (chuyên mục)" (Issue.theme = Field.name).
    # Liệt kê mọi chuyên mục, kể cả chuyên mục chưa có số nào (count = 0).
    published = db.scalars(select(Issue).where(Issue.published.is_(True)).order_by(Issue.number.desc())).all()
    topics = []
    for f in db.scalars(select(Field).order_by(Field.sort_order, Field.id)):
        mine = [i for i in published if (i.theme or "").strip() == f.name.strip()]
        topics.append({"name": f.name, "count": len(mine), "issues": [issue_card(i, c) for i in mine[:4]]})  # chỉ 4 số mới nhất
    return {
        "latest_issue": issue_card(latest, c) if latest else None,
        "hero": slides,
        "articles": [article_card(a) for a in in_issue],
        "fields": sections_of(in_issue),
        "activities": [activity_dict(a) for a in acts],
        "topics": topics,
        "stats": {"issue_count": n_issues, "article_count": n_articles, "year_from": y0, "year_to": y1},
    }


@router.get("/issues")
def issues(db: Session = Depends(get_db)):
    c = counts(db)
    rows = db.scalars(select(Issue).where(Issue.published.is_(True)).order_by(Issue.number.desc())).all()
    top = rows[0] if rows else None
    fields_ = sections_of(db.scalars(ordered(published_articles().where(TocEntry.issue_id == top.id))).unique().all()) if top else []
    return {
        "issues": [issue_card(i, c) for i in rows],
        "fields": fields_,
        "article_total": article_total(db),
    }


@router.get("/issues/{slug}")
def issue_detail(slug: str, preview: str | None = None, db: Session = Depends(get_db)):
    pid = preview_issue_id(preview)
    i = db.scalars(select(Issue).where(Issue.slug == slug)).first()
    if not i or not (i.published or i.id == pid):
        raise HTTPException(404, "Không tìm thấy số này")
    arts = db.scalars(ordered(visible_articles(pid).where(TocEntry.issue_id == i.id))).unique().all()
    groups: list[dict] = []
    for a in arts:
        if a.is_front:
            continue
        name = a.field.name if a.field else "Khác"
        g = next((g for g in groups if g["field"] == name), None)
        if not g:
            g = {"field": name, "items": []}
            groups.append(g)
        g["items"].append(article_card(a))
    return {
        "issue": issue_card(i, counts(db)),
        "front": [article_card(a) for a in arts if a.is_front],
        "groups": groups,
        "total": sum(not a.is_front for a in arts),
        "preview": not i.published,
    }


def share_description(a: TocEntry) -> str:
    """Mô tả cho thẻ chia sẻ: lời dẫn nếu có, không thì ghép từ tên bài, tác giả (nếu có), số và trang."""
    lead = " ".join((a.lead or "").split())
    if lead:
        return lead if len(lead) <= 200 else lead[:200].rsplit(" ", 1)[0] + "…"
    head = f"{a.title} – {a.author}" if a.author else a.title
    place = ", ".join(x for x in ("Đặc san Khoa học & Phát triển thành phố Đà Nẵng", a.issue.label, a.page_label) if x)
    return f"{head}. {place}."


def _topics(title: str) -> set[str]:
    """Các cặp tiếng liền nhau trong tên bài ("chuyển đổi", "đổi số"), bỏ cặp có từ chung chung. Tiếng Việt mỗi tiếng một
    chữ nên so từng tiếng riêng lẻ sẽ ra kết quả nhiễu."""
    w = re.findall(r"\w+", chat_search.normalize(title))
    return {f"{x} {y}" for x, y in zip(w, w[1:]) if not ({x, y} & chat_search.COMMON) and not (x + y).isdigit()}


RELATED_MIN = 5.0  # và phải trùng từ hai cặp tiếng trở lên: trùng một cặp ("năm 2025") thường là ngẫu nhiên


def related_entries(db: Session, a: TocEntry, limit: int = 4) -> list[TocEntry]:
    """Bài cùng tác giả hoặc cùng chủ đề (tên bài trùng cặp tiếng ít gặp) ở mọi số đã công bố."""
    rows = people.entries(db)
    topics = {r.id: _topics(r.title) for r in rows}
    df = Counter(t for ts in topics.values() for t in ts)
    mine, names = _topics(a.title), {people.key(n) for n in people.split_names(a.author)} - people.GENERIC
    scored = []
    for r in rows:
        if r.id == a.id or r.title == a.title:
            continue
        shared = mine & topics[r.id]
        s = sum(math.log((len(rows) + 1) / df[t]) for t in shared) if len(shared) > 1 else 0.0
        if names & {people.key(n) for n in people.split_names(r.author)}:
            s += RELATED_MIN
        if s >= RELATED_MIN:
            scored.append((s, r.issue.number, -r.sort_order, r))
    scored.sort(key=lambda x: x[:3], reverse=True)
    return [x[3] for x in scored[:limit]]


@router.get("/articles/{slug}")
def article_detail(slug: str, preview: str | None = None, db: Session = Depends(get_db)):
    pid = preview_issue_id(preview)
    a = db.scalars(visible_articles(pid).where(TocEntry.slug == slug)).unique().first()
    if not a:
        raise HTTPException(404, "Không tìm thấy bài viết")
    siblings = db.scalars(ordered(visible_articles(pid).where(TocEntry.issue_id == a.issue_id))).unique().all()
    pos = next(k for k, s in enumerate(siblings) if s.id == a.id)
    prev_, next_ = siblings[(pos - 1) % len(siblings)], siblings[(pos + 1) % len(siblings)]
    toc = ([ "Lời dẫn" ] if a.lead else []) + headings(a.body)
    place = ", ".join(x for x in ("Đặc san Khoa học & Phát triển thành phố Đà Nẵng", a.issue.label.lower(), a.page_label) if x)
    # không có tác giả thì tên bài đứng đầu, theo cách trích dẫn thông thường
    cite = (f"{a.author} ({a.issue.year}). {a.title}. " if a.author else f"{a.title} ({a.issue.year}). ") + f"{place}."
    # mục lục của cả số cho ngăn kéo
    groups: list[dict] = []
    for s in siblings:
        name = s.field.name if s.field else "Khác"
        g = next((g for g in groups if g["field"] == name), None)
        if not g:
            g = {"field": name, "items": []}
            groups.append(g)
        g["items"].append({"slug": s.slug, "title": s.title, "page_label": s.page_label})
    related = related_entries(db, a)
    return {
        **article_card(a),
        "authors": people.linked(db, a.author),
        "issue_number": a.issue.number,
        "is_research": a.is_research,
        "year": a.issue.year,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
        "lead": a.lead,
        "body": a.body or "",
        "toc": toc,
        "citation": cite,
        "description": share_description(a),
        "cover_url": a.issue.cover_url,
        "published_at": a.issue.published_at.isoformat() if a.issue.published_at else None,
        "pdf_url": a.issue.pdf_url,
        "position": {"index": pos + 1, "total": len(siblings)},
        "prev": {"slug": prev_.slug, "title": prev_.title},
        "next": {"slug": next_.slug, "title": next_.title},
        "issue_toc": groups,
        "preview": not a.issue.published,
        # không có bài cùng chủ đề thì gợi ý vài bài trong số
        "related_by": "topic" if related else "issue",
        "related": [article_card(s) for s in (related or [s for s in siblings if s.id != a.id and not s.is_front][2:5])],
    }


def post_card(p: Post) -> dict:
    """Thẻ bài viết: đoạn đầu làm tóm tắt, ảnh đầu tiên (nếu có) làm ảnh đại diện. p.body là HTML từ trình soạn thảo."""
    return {"slug": p.slug, "title": p.title, "author": p.author, "published_at": p.published_at.isoformat() if p.published_at else None,
            "excerpt": html_excerpt(p.body), "cover": p.cover_url or html_first_image(p.body)}


@router.get("/posts")
def posts_list(db: Session = Depends(get_db)):
    """Bài viết độc lập đã công bố, mới nhất trước."""
    q = select(Post).where(Post.published.is_(True)).order_by(Post.published_at.desc().nullslast(), Post.id.desc())
    return [post_card(p) for p in db.scalars(q)]


@router.get("/posts/{slug}")
def post_detail(slug: str, db: Session = Depends(get_db)):
    p = db.scalars(select(Post).where(Post.slug == slug, Post.published.is_(True))).first()
    if not p:
        raise HTTPException(404, "Không tìm thấy bài viết")
    body, toc = html_add_heading_ids(p.body)
    return {**post_card(p), "body": body, "toc": toc, "cover_url": p.cover_url, "authors": people.linked(db, p.author),
            "updated_at": p.updated_at.isoformat() if p.updated_at else None}


# ---------- tác giả ----------
def author_card(a: Author) -> dict:
    return {"slug": a.slug, "name": a.name, "degree": a.degree, "workplace": a.workplace, "photo_url": a.photo_url}


class _ProfileRow:
    """Cho chat_search.by_author tìm trong hồ sơ như tìm trong bài."""
    def __init__(self, p: Author):
        self.profile, self.author = p, " , ".join([p.name, *(p.aliases or "").splitlines()])


@router.get("/authors")
def authors_list(db: Session = Depends(get_db)):
    """Tác giả có hồ sơ đang hiển thị, xếp theo tên gọi, kèm số bài."""
    idx, n = people.index(db), Counter()
    for x in [*people.entries(db), *people.posts(db)]:
        n.update({idx[k].id for k in map(people.key, people.split_names(x.author)) if k in idx})
    rows = sorted(db.scalars(select(Author).where(Author.published.is_(True))), key=people.given_name_order)
    return [{**author_card(a), "count": n[a.id]} for a in rows]


@router.get("/authors/{slug}")
def author_detail(slug: str, db: Session = Depends(get_db)):
    a = db.scalars(select(Author).where(Author.slug == slug, Author.published.is_(True))).first()
    if not a:
        raise HTTPException(404, "Không tìm thấy tác giả")
    keys = people.own_keys(a)

    def wrote(x) -> bool:
        return any(people.key(n) in keys for n in people.split_names(x.author))
    return {**author_card(a), "bio": a.bio or "", "bio_text": html_excerpt(a.bio), "link": a.link,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None,
            "articles": [{**article_card(x), "year": x.issue.year} for x in people.entries(db) if wrote(x)],
            "posts": [post_card(x) for x in people.posts(db) if wrote(x)]}


SEARCH_LIMIT = 100
ASSISTANT_LIMIT = 5


def candidates(db: Session, stmt=None) -> list[TocEntry]:
    """Bài công khai để tìm kiếm, số mới trước. Trang Tìm kiếm và trợ lý cùng lấy từ đây."""
    stmt = published_articles().where(COUNTED) if stmt is None else stmt
    return db.scalars(stmt.order_by(Issue.number.desc(), TocEntry.sort_order, TocEntry.id)).unique().all()


@router.get("/search")
def search(
    request: Request,
    q: str = Query("", max_length=100),
    issue: str | None = None,
    field: str | None = None,
    author: str = Query("", max_length=100),
    year: int | None = Query(None, ge=1, le=9999),  # số ngoài khoảng: 422 thay vì lỗi tràn số ở DB
    db: Session = Depends(get_db),
):
    """Tìm bài theo từ khóa (tiêu đề, tác giả, lời dẫn, toàn văn) và/hoặc lọc theo số, chuyên mục, tác giả, năm."""
    ip = client_ip(request)
    search_limiter.check(ip)
    search_limiter.record(ip)
    q, author = q.strip(), author.strip()
    if q and len(q) < 2:
        raise HTTPException(422, "Từ khóa cần ít nhất 2 ký tự")
    if author and len(author) < 2:
        raise HTTPException(422, "Tên tác giả cần ít nhất 2 ký tự")
    if not (q or issue or field or author or year):
        raise HTTPException(422, "Nhập từ khóa hoặc chọn ít nhất một bộ lọc")
    stmt = published_articles().where(COUNTED)
    if issue:
        stmt = stmt.where(Issue.slug == issue)
    if year:
        stmt = stmt.where(Issue.year == year)
    if field:
        stmt = stmt.join(Field, TocEntry.field_id == Field.id).where(Field.name == field)
    found = candidates(db, stmt)
    if author:
        found = chat_search.by_author(found, author)
    if q:
        found = chat_search.search(found, q)  # xếp theo mức phù hợp
    rows = found[:SEARCH_LIMIT]
    profiles = []
    if q or author:  # từ khóa là tên người có hồ sơ: đưa hồ sơ lên đầu
        fake = [_ProfileRow(p) for p in db.scalars(select(Author).where(Author.published.is_(True)))]
        profiles = [author_card(r.profile) for r in chat_search.by_author(fake, author or q)[:3]]
    return {"q": q, "count": len(rows), "total": len(found), "authors": profiles, "results": [article_card(a) for a in rows]}


@router.get("/search/options")
def search_options(db: Session = Depends(get_db)):
    """Giá trị cho các ô lọc ở trang tìm kiếm: số, chuyên mục, năm (chỉ những gì có trong số đã công bố)."""
    issues_ = db.scalars(select(Issue).where(Issue.published.is_(True)).order_by(Issue.number.desc())).all()
    used = db.scalars(select(Field).join(TocEntry, TocEntry.field_id == Field.id).join(Issue, TocEntry.issue_id == Issue.id)
                      .where(Issue.published.is_(True)).distinct()).all()
    return {
        "issues": [{"slug": i.slug, "label": i.label} for i in issues_],
        "fields": [f.name for f in sorted(used, key=lambda f: (f.sort_order, f.id))],
        "years": sorted({i.year for i in issues_ if i.year}, reverse=True),
    }


@router.get("/research")
def research(db: Session = Depends(get_db)):
    rows = db.scalars(published_articles().where(TocEntry.is_research.is_(True)).order_by(Issue.number.desc(), TocEntry.sort_order)).unique().all()
    return [article_card(a) for a in rows]


@router.get("/activities")
def activities(db: Session = Depends(get_db)):
    rows = db.scalars(select(Activity).where(Activity.published.is_(True)).order_by(Activity.event_date.desc().nullslast())).all()
    return [activity_dict(a) for a in rows]


@router.get("/activities/{aid}")
def activity(aid: int, db: Session = Depends(get_db)):
    a = db.get(Activity, aid)
    if not a or not a.published:
        raise HTTPException(404, "Không tìm thấy hoạt động")
    return activity_dict(a)


@router.get("/featured")
def featured_items(db: Session = Depends(get_db)):
    """Trang "Tiêu điểm": mọi mục chọn trong quản trị (số đặc san, hoạt động, trang nội dung, bài viết), theo thứ tự sắp xếp."""
    return spotlight_items(db)


class ChatIn(BaseModel):
    question: str
    mode: str = ""  # "author": câu này là tên tác giả (sau khi trợ lý hỏi tên)


RULES_PAGE = "/trang/the-le-gui-bai"
ASK_AUTHOR = "Bạn cần tìm tác giả nào? Hãy nhập tên tác giả."


def _reply(answer: str, link: str | None = None, rows=(), expect: str = "", link_label: str = "Mở trang") -> dict:
    return {"answer": answer, "link": link, "link_label": link_label,
            "articles": [article_card(a) for a in rows], "expect": expect}


def _found(answer: str, rows: list, **query) -> dict:
    """Tối đa 5 bài, kèm liên kết sang trang Tìm kiếm với đúng điều kiện đó (cùng thứ tự)."""
    return _reply(answer, "/search?" + urlencode(query), rows[:ASSISTANT_LIMIT], link_label="Xem tất cả kết quả")


def _by_author(db: Session, name: str) -> dict:
    name = name.strip(" :?.\"“”")[:100]
    if len(name) < 2:
        return _reply(ASK_AUTHOR, expect="author")
    rows = chat_search.by_author(candidates(db), name)
    if not rows:
        return _reply(f"Không tìm thấy tác giả “{name}”. Bạn nhập lại tên tác giả nhé.", expect="author")
    return _found(f"Tìm thấy {len(rows)} bài của tác giả “{name}”:", rows, author=name)


@router.post("/chat")
def chat(body: ChatIn, request: Request, db: Session = Depends(get_db)):
    """Trợ lý tra cứu, dùng chung bộ tìm kiếm với trang Tìm kiếm (chưa dùng LLM)."""
    if not settings.assistant_enabled:
        raise HTTPException(404, "Trợ lý đang tạm tắt. Bạn dùng trang Tìm kiếm nhé.")
    ip = client_ip(request)
    chat_limiter.check(ip)
    chat_limiter.record(ip)
    q = body.question.strip()[:100]
    if len(q) < 2:
        raise HTTPException(422, "Câu hỏi quá ngắn")
    low = chat_search.normalize(q)
    if "gửi bài" in low or "thể lệ" in low or "bản thảo" in low:
        return _reply("Thể lệ gửi bài và cách gửi bản thảo có ở trang dưới đây.", RULES_PAGE, link_label="Xem thể lệ gửi bài")
    if body.mode == "author":
        return _by_author(db, q)
    ask = chat_search.parse(q)
    words = ask["words"]
    if ask["author"] and ask["number"] is None:
        name = q[low.index("tác giả") + len("tác giả"):] if "tác giả" in low else ""
        return _by_author(db, name)
    issue = None
    if ask["number"] is not None:
        issue = db.scalars(select(Issue).where(Issue.published.is_(True), Issue.number == ask["number"])).first()
        if not issue:
            return _reply(f"Số {ask['number']} không có hoặc chưa được công bố trên website. "
                          "Bạn xem danh sách các số đã phát hành nhé.", "/issues")
    elif ask["latest"]:
        issue = latest_issue(db)
    if issue:
        rows = candidates(db, published_articles().where(COUNTED, TocEntry.issue_id == issue.id))
        if words:
            rows = chat_search.rank(rows, words, ask["accented"])
        if not rows:
            return _reply(f"Chưa tìm thấy bài phù hợp trong {issue.label}.", f"/issues/{issue.slug}")
        return _found(f"Bài trong {issue.label}:", rows, issue=issue.slug)
    entries = candidates(db)
    keyword, rows = q, chat_search.search(entries, q)
    if not rows and words:  # câu hỏi có từ đệm: bỏ từ hỏi chung chung rồi tìm lại
        keyword, rows = " ".join(words), chat_search.rank(entries, words, ask["accented"])
    if not rows:
        return _reply("Không tìm thấy bài phù hợp. Bạn thử từ khóa khác hoặc dùng trang Tìm kiếm.", "/search")
    return _found(f"Tìm thấy {len(rows)} bài phù hợp:", rows, q=keyword)


# ---------- dữ liệu cho sitemap.xml, robots.txt, thẻ chia sẻ ----------
@router.get("/seo")
def seo():
    """Địa chỉ website (SITE_URL) và công tắc sitemap/canonical: tắt cho tới khi chốt tên miền chính thức."""
    return {"site_url": mailer.site_url(), "indexing": settings.seo_indexing}


@router.get("/sitemap")
def sitemap(db: Session = Depends(get_db)):
    """Mọi đường dẫn công khai đang hiển thị, kèm ngày sửa gần nhất. SEO_INDEXING tắt thì trả danh sách rỗng."""
    if not settings.seo_indexing:
        return {"site_url": mailer.site_url(), "urls": []}
    out: list[dict] = [{"path": p, "updated": None} for p in
                       ("/", "/issues", "/bai-viet", "/tin-hoat-dong", "/tieu-diem", "/research", "/gui-bai")]

    def add(path: str, updated) -> None:
        out.append({"path": path, "updated": updated.isoformat() if updated else None})

    for i in db.scalars(select(Issue).where(Issue.published.is_(True))):
        add(f"/issues/{i.slug}", i.updated_at)
    for a in db.scalars(published_articles()).unique():
        add(f"/articles/{a.slug}", a.updated_at)
    for p in db.scalars(select(Post).where(Post.published.is_(True))):
        add(f"/bai-viet/{p.slug}", p.updated_at)
    for x in db.scalars(select(Activity).where(Activity.published.is_(True))):
        add(f"/tin-hoat-dong/{x.id}", x.updated_at)
    for pg in db.scalars(select(Page).where(Page.published.is_(True))):
        add(f"/trang/{pg.slug}", pg.updated_at)
    profiles = db.scalars(select(Author).where(Author.published.is_(True))).all()
    if profiles:
        add("/tac-gia", None)
    for au in profiles:
        add(f"/tac-gia/{au.slug}", au.updated_at)
    return {"site_url": mailer.site_url(), "urls": out}


@router.get("/feed")
def feed(db: Session = Depends(get_db)):
    """Dữ liệu cho /rss.xml: 30 nội dung mới nhất gồm số đặc san, bài viết, tin hoạt động có trang riêng."""
    items = [{"title": i.label + (f": {i.title or i.theme}" if i.title or i.theme else ""), "path": f"/issues/{i.slug}",
              "date": i.published_at, "summary": i.summary or ""}
             for i in db.scalars(select(Issue).where(Issue.published.is_(True)))]
    items += [{"title": p.title, "path": f"/bai-viet/{p.slug}", "date": p.published_at, "summary": html_excerpt(p.body)}
              for p in people.posts(db)]
    items += [{"title": x.title, "path": f"/tin-hoat-dong/{x.id}", "date": x.event_date, "summary": html_excerpt(x.content)}
              for x in db.scalars(select(Activity).where(Activity.published.is_(True))) if x.content]
    items = sorted((x for x in items if x["date"]), key=lambda x: x["date"], reverse=True)[:30]
    return {"site_url": mailer.site_url(), "items": [{**x, "date": x["date"].isoformat()} for x in items]}


# ---------- trang nội dung tĩnh ----------
@router.get("/pages")
def pages(db: Session = Depends(get_db)):
    rows = db.scalars(select(Page).where(Page.published.is_(True)).order_by(Page.sort_order, Page.id)).all()
    return [{"slug": p.slug, "title": p.title} for p in rows]


@router.get("/pages/{slug}")
def page_detail(slug: str, db: Session = Depends(get_db)):
    p = db.scalars(select(Page).where(Page.slug == slug, Page.published.is_(True))).first()
    if not p:
        raise HTTPException(404, "Không tìm thấy trang")
    return {"slug": p.slug, "title": p.title, "content": p.content or "", "attachment_url": p.attachment_url,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None}


# ---------- banner trang chủ ----------
@router.get("/banners")
def banners(db: Session = Depends(get_db)):
    """Banner đang hiển thị, theo vị trí rồi thứ tự. Kích thước theo vị trí: cấu hình banner_layout trong /site."""
    rows = db.scalars(select(Banner).where(Banner.published.is_(True), Banner.position.in_(BANNER_POSITIONS))
                      .order_by(Banner.position, Banner.sort_order, Banner.id)).all()
    return [{"id": b.id, "image_url": b.image_url, "link": b.link, "alt": b.alt, "position": b.position} for b in rows]
