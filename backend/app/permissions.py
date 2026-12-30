"""Danh mục chức năng (quyền) và các vai trò mặc định.

Vai trò lưu ở bảng `roles` (models.Role), cột `permissions` là danh sách khóa quyền khai báo ở đây. Quản trị viên tự tạo
vai trò và tích chọn quyền ở trang "Quản lý vai trò". Thêm chức năng mới: khai báo vào PERMISSION_GROUPS, dùng
require("khóa") ở API (security.py) và thêm khóa vào TAB_PERMS của frontend (components/admin/resources.ts) nếu có mục menu.

`requires`: quyền phải có kèm theo; khi lưu vai trò, hệ thống tự thêm (xem expand()).
`sensitive`: quyền mà người giữ nó chi phối được tài khoản hoặc toàn bộ dữ liệu; giao diện đánh dấu để cân nhắc khi cấp.
Người dùng có ít nhất một quyền nhạy cảm bắt buộc bật xác thực hai lớp (security.needs_totp, tắt bằng REQUIRE_2FA=false).
"""

PERMISSION_GROUPS = [
    {"title": "Số đặc san và mục lục", "items": [
        {"key": "issues.manage", "label": "Tạo, sửa số đặc san", "requires": ["toc.edit"],
         "hint": "Gồm tạo, sửa mục lục, toàn văn và tạo mục lục từ PDF. Số đã công bố cần thêm quyền Công bố."},
        {"key": "issues.publish", "label": "Công bố, hẹn giờ, gỡ công bố số", "requires": ["issues.manage"],
         "hint": "Gồm sửa số và mục lục đã công bố. Lần công bố đầu tự gửi thư báo số mới."},
        {"key": "issues.delete", "label": "Xóa số đặc san", "requires": ["issues.manage"],
         "hint": "Gồm xóa dòng mục lục."},
        {"key": "toc.edit", "label": "Chỉ nhập, sửa mục lục và toàn văn",
         "hint": "Chỉ ở số chưa công bố, không tạo, sửa hay xóa số. Dành cho cộng tác viên."},
    ]},
    {"title": "Bài viết", "items": [
        {"key": "posts.manage", "label": "Đăng bài: soạn, sửa bài viết", "hint": "Gồm tạo nội dung từ PDF. Bài đã công bố cần thêm quyền Công bố."},
        {"key": "posts.publish", "label": "Công bố, hẹn giờ, gỡ công bố bài viết", "requires": ["posts.manage"]},
        {"key": "posts.delete", "label": "Xóa bài viết", "requires": ["posts.manage"]},
    ]},
    {"title": "Bài gửi", "items": [
        {"key": "submissions.view", "label": "Xem bài gửi", "hint": "Thông tin tác giả, bản thảo, email đã gửi."},
        {"key": "submissions.review", "label": "Phân công phản biện, nhắc hạn", "requires": ["submissions.view"]},
        {"key": "submissions.decide", "label": "Quyết định biên tập, phản hồi tác giả",
         "hint": "Gồm chuyển trạng thái bài, gửi email, đưa vào mục lục, ghi chú nội bộ.",
         "requires": ["submissions.view"]},
        {"key": "submissions.delete", "label": "Xóa bài gửi và bản thảo", "requires": ["submissions.view"]},
    ]},
    {"title": "Danh mục và truyền thông", "items": [
        {"key": "fields.manage", "label": "Quản lý chuyên mục", "hint": "Thêm, đổi tên, gộp, xóa."},
        {"key": "authors.manage", "label": "Quản lý hồ sơ tác giả"},
        {"key": "spotlights.manage", "label": "Quản lý Tiêu điểm"},
        {"key": "activities.manage", "label": "Quản lý hoạt động và loại hoạt động"},
        {"key": "pages.manage", "label": "Quản lý trang nội dung"},
    ]},
    {"title": "Báo cáo", "items": [
        {"key": "stats.view", "label": "Xem và xuất thống kê"},
    ]},
    {"title": "Hệ thống", "items": [
        {"key": "appearance.manage", "label": "Giao diện", "hint": "Thông tin website, logo, banner, menu, bố cục trang chủ."},
        {"key": "subscribers.manage", "label": "Danh sách đăng ký email"},
        {"key": "outbox.manage", "label": "Hộp thư đi", "sensitive": True,
         "hint": "Đọc được nội dung mọi email, kể cả liên kết đặt lại mật khẩu."},
        {"key": "mail.config", "label": "Cấu hình gửi email (SMTP)", "sensitive": True, "requires": ["outbox.manage"],
         "hint": "Đổi được máy chủ gửi thư và địa chỉ trong link, kể cả thư đặt lại mật khẩu."},
        {"key": "users.manage", "label": "Quản lý người dùng", "sensitive": True,
         "hint": "Chỉ cấp và quản lý được tài khoản có quyền không vượt quá quyền của mình."},
        {"key": "roles.manage", "label": "Quản lý vai trò", "sensitive": True,
         "hint": "Chỉ cấp được những quyền mà chính mình đang có."},
        {"key": "audit.view", "label": "Nhật ký hoạt động"},
        {"key": "backups.manage", "label": "Sao lưu và khôi phục dữ liệu", "sensitive": True,
         "hint": "Tải được toàn bộ dữ liệu và ghi đè dữ liệu khi khôi phục."},
    ]},
]

_ITEMS = {p["key"]: p for g in PERMISSION_GROUPS for p in g["items"]}
ALL_PERMISSIONS = tuple(_ITEMS)
LABELS = {k: p["label"] for k, p in _ITEMS.items()}
SENSITIVE = frozenset(k for k, p in _ITEMS.items() if p.get("sensitive"))


def expand(keys) -> list[str]:
    """Thêm các quyền bắt buộc đi kèm, bỏ trùng và khóa không còn tồn tại; trả theo thứ tự khai báo."""
    have: set[str] = set()
    todo = list(keys)
    while todo:
        k = todo.pop()
        if k in _ITEMS and k not in have:
            have.add(k)
            todo.extend(_ITEMS[k].get("requires", []))
    return [k for k in ALL_PERMISSIONS if k in have]


ADMIN_ROLE = "admin"  # toàn quyền, không sửa/xóa được; quyền tính động nên chức năng mới tự có
DEFAULT_ROLE = "contributor"  # vai trò gán cho tài khoản tự đăng ký, không xóa được
SYSTEM_ROLES = (ADMIN_ROLE, DEFAULT_ROLE)

# Tạo một lần khi cài đặt / nâng cấp. Biên tập viên và Cộng tác viên giữ đúng quyền như trước khi tách bảng.
DEFAULT_ROLES = (
    {"code": ADMIN_ROLE, "name": "Quản trị viên",
     "description": "Toàn quyền trên hệ thống.", "permissions": list(ALL_PERMISSIONS)},
    {"code": "editor", "name": "Biên tập viên",
     "description": "Quản lý nội dung, công bố và xử lý bài gửi.",
     "permissions": expand([
         "issues.publish", "issues.delete", "posts.publish", "posts.delete",
         "submissions.review", "submissions.decide", "fields.manage", "spotlights.manage", "activities.manage",
         "pages.manage", "stats.view", "authors.manage",
     ])},
    {"code": DEFAULT_ROLE, "name": "Cộng tác viên",
     "description": "Nhập, sửa mục lục và toàn văn của số chưa công bố.", "permissions": ["toc.edit"]},
)
