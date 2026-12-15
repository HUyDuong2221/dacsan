"""HTML từ trình soạn thảo được làm sạch trước khi lưu (chống XSS lưu trữ)."""
from app.services.sanitize import clean_html


def test_clean_html_strips_scripts_and_handlers():
    out = clean_html('<p onclick="x()">a<script>alert(1)</script><a href="javascript:alert(1)">l</a>'
                     '<img src="/media/a.jpg" onerror="x()"><iframe src="//e"></iframe></p>')
    assert "script" not in out and "onclick" not in out and "javascript:" not in out
    assert "onerror" not in out and "iframe" not in out
    assert '<img src="/media/a.jpg"' in out


def test_clean_html_keeps_editor_formatting():
    out = clean_html('<p style="text-align:center;color:red;position:fixed">x</p>'
                     '<figure class="table"><table><tr><td colspan="2">1</td></tr></table></figure>')
    assert "text-align:center" in out and "color:red" in out and "position" not in out
    assert 'colspan="2"' in out and 'class="table"' in out
