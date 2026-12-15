"""Làm sạch HTML từ trình soạn thảo CKEditor trước khi lưu (chống XSS lưu trữ).

Chỉ giữ các thẻ/thuộc tính mà CKEditor tạo ra; bỏ <script>, <iframe>, thuộc tính on*, liên kết javascript:...
Thuộc tính style chỉ giữ các thuộc tính CSS an toàn (cỡ chữ, màu, căn lề, kích thước bảng/ảnh).
"""
import nh3

TAGS = {
    "p", "br", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "u", "s", "sub", "sup", "span", "div",
    "ul", "ol", "li", "blockquote", "hr", "a", "img", "figure", "figcaption",
    "table", "thead", "tbody", "tfoot", "tr", "td", "th", "colgroup", "col", "caption",
}
ATTRS = {
    "*": {"class", "style", "dir", "lang"},
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height", "srcset", "sizes"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "col": {"span"},
    "ol": {"start", "type"},
    "li": {"value"},
}
STYLE_PROPS = {
    "color", "background-color", "font-size", "font-family", "font-weight", "font-style", "text-align", "text-indent",
    "text-decoration", "line-height", "width", "height", "min-width", "max-width", "margin", "margin-left",
    "margin-right", "padding", "border", "border-color", "border-style", "border-width", "border-collapse",
    "vertical-align", "aspect-ratio",
}
SCHEMES = {"http", "https", "mailto", "tel"}


def clean_html(html: str | None) -> str | None:
    if not html:
        return html
    return nh3.clean(
        html,
        tags=TAGS,
        attributes=ATTRS,
        filter_style_properties=STYLE_PROPS,
        url_schemes=SCHEMES,
        link_rel="noopener noreferrer",
        strip_comments=True,
    )
