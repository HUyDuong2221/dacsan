"""Tra cứu cho trợ lý Đặc san (chưa dùng LLM).

So khớp theo TỪ NGUYÊN VẸN (không khớp chuỗi con): câu hỏi gõ có dấu thì so đúng dấu ("đổi" khác "đời"),
gõ không dấu thì so không dấu. Từ hỏi chung chung bị bỏ, bài phải khớp phần lớn số từ còn lại.
"""
import math
import re
import unicodedata

# cụm hỏi chung chung, bỏ cả cụm trước khi tách từ (bỏ từng từ sẽ làm mất "giả", "hội"... trong từ khóa thật)
_PHRASES = ("tác giả", "bài viết", "bài báo", "đặc san", "tìm kiếm", "câu hỏi", "liên quan đến", "liên quan tới", "mới nhất")
_STOPWORDS = ("bài", "trong", "số", "tìm", "theo", "có", "nào", "về", "của", "và", "cho", "tôi", "là", "các", "những",
              "một", "xin", "muốn", "đọc", "không", "gì", "ai", "với", "được", "ở", "hay", "hoặc", "giúp", "mình", "bạn")
# hai cách đặt dấu ("hoà"/"hòa", "quý"/"quí" không gộp): quy về một cách
_TONES = (("oà", "òa"), ("oá", "óa"), ("oả", "ỏa"), ("oã", "õa"), ("oạ", "ọa"), ("oè", "òe"), ("oé", "óe"), ("oẻ", "ỏe"),
          ("uỳ", "ùy"), ("uý", "úy"), ("uỷ", "ủy"), ("uỹ", "ũy"), ("uỵ", "ụy"))
_ISSUE_NO = re.compile(r"(?<!đổi )(?<!doi )\b(?:số|so) (\d{1,3})\b(?![.,]\d)")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    for a, b in _TONES:
        text = text.replace(a, b)
    return text


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def parse(question: str) -> dict:
    """Tách câu hỏi: từ khóa, số đặc san được nhắc tới, có hỏi "số mới nhất" / "tác giả" hay không."""
    q = " ".join(re.findall(r"\w+(?:[.,]\d+)?", normalize(question)))
    accented = fold(q) != q
    plain = (lambda s: s) if accented else fold
    m = _ISSUE_NO.search(q)
    number = int(m.group(1)) if m else None
    if m:
        q = q[: m.start()] + " " + q[m.end():]
    latest = plain("số mới") in q
    author = plain("tác giả") in q
    padded = f" {q} "
    for p in _PHRASES:
        padded = padded.replace(f" {plain(p)} ", " ")
    stop = {plain(w) for w in _STOPWORDS}
    words = [w for w in re.findall(r"\w+", padded) if len(w) >= 2 and w not in stop]
    return {"words": list(dict.fromkeys(words)), "accented": accented, "number": number, "latest": latest, "author": author}


def _tokens(text: str, accented: bool) -> list[str]:
    t = normalize(text)
    return re.findall(r"\w+", t if accented else fold(t))


def rank(entries, words: list[str], accented: bool, limit: int = 5) -> list:
    """Xếp hạng các dòng mục lục theo tiêu đề, tác giả, chuyên mục. Trả tối đa `limit` bài đủ liên quan."""
    if not words:
        return []
    need = math.ceil(len(words) * 0.6)
    scored = []
    for e in entries:
        title, author = _tokens(e.title, accented), _tokens(e.author, accented)
        field = set(_tokens(e.field.name if e.field else "", accented))
        in_title = [w for w in words if w in title]
        in_author = [w for w in words if w in author]
        matched = set(in_title) | set(in_author) | (field & set(words))
        if len(matched) < need:
            continue
        line = f" {' '.join(title)} | {' '.join(author)} "
        phrases = sum(1 for a, b in zip(words, words[1:]) if f" {a} {b} " in line)
        score = 2 * len(in_title) + 3 * len(in_author) + len(field & set(words)) + 4 * phrases
        scored.append((score, e.issue.number, -e.sort_order, e.id, e))
    scored.sort(key=lambda x: x[:4], reverse=True)
    return [x[4] for x in scored[:limit]]
