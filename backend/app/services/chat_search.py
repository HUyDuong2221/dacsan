"""Tìm và xếp hạng bài, dùng chung cho trang Tìm kiếm và trợ lý Đặc san (chưa dùng LLM).

So khớp theo TỪ NGUYÊN VẸN (không khớp chuỗi con): gõ có dấu thì so đúng dấu ("đổi" khác "đời"), gõ không dấu
thì so không dấu. Bài phải có ĐỦ mọi từ (trong tên bài và tác giả, hoặc đúng cả cụm trong lời dẫn/toàn văn),
để không trả kết quả khớp yếu. Trợ lý chỉ thêm bước bỏ từ hỏi chung chung khi cả câu không ra kết quả.
"""
import re
import unicodedata

# cụm hỏi chung chung, bỏ cả cụm trước khi tách từ (bỏ từng từ sẽ làm mất "giả", "hội"... trong từ khóa thật)
_PHRASES = ("tác giả", "bài viết", "bài báo", "đặc san", "tìm kiếm", "câu hỏi", "liên quan đến", "liên quan tới", "mới nhất")
_STOPWORDS = ("bài", "trong", "số", "tìm", "theo", "có", "nào", "về", "của", "và", "cho", "tôi", "là", "các", "những",
              "một", "xin", "muốn", "đọc", "không", "gì", "ai", "với", "được", "ở", "hay", "hoặc", "giúp", "mình", "bạn")
COMMON = frozenset(_STOPWORDS) | {"để", "từ", "đến", "khi", "đã", "đang", "sẽ", "này", "đó", "như", "ra", "vào", "trên", "tại", "do", "bởi"}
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


def is_accented(text: str) -> bool:
    t = normalize(text)
    return fold(t) != t


def _has_phrase(tokens: list[str], words: list[str]) -> bool:
    return f" {' '.join(words)} " in f" {' '.join(tokens)} "


def rank(entries, words: list[str], accented: bool, limit: int | None = None) -> list:
    """Các bài có đủ mọi từ, xếp: tên bài mở đầu bằng cụm cần tìm, cụm nằm liền trong tên bài/tác giả,
    nhiều từ nằm trong tên bài, rồi số mới hơn. Bài chỉ có đúng cả cụm trong lời dẫn/toàn văn xếp cuối."""
    if not words:
        return []
    scored = []
    for e in entries:
        title, author = _tokens(e.title, accented), _tokens(e.author, accented)
        if set(words) <= set(title) | set(author):
            score = (1, title[: len(words)] == words, _has_phrase(title, words) or _has_phrase(author, words),
                     len(set(words) & set(title)))
        elif _has_phrase(_tokens(f"{getattr(e, 'lead', None) or ''} {getattr(e, 'body', None) or ''}", accented), words):
            score = (0, False, False, 0)
        else:
            continue
        scored.append(((*score, e.issue.number, -e.sort_order, e.id), e))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [e for _, e in scored[:limit]]


def search(entries, q: str) -> list:
    """Tìm theo đúng chữ người dùng gõ (không bỏ từ nào): ô từ khóa của trang Tìm kiếm và trợ lý."""
    accented = is_accented(q)
    return rank(entries, _tokens(q, accented), accented)


def by_author(entries, name: str) -> list:
    """Chỉ tìm trong ô tác giả, giữ nguyên thứ tự đưa vào."""
    accented = is_accented(name)
    words = _tokens(name, accented)
    return [e for e in entries if words and _has_phrase(_tokens(e.author, accented), words)]
