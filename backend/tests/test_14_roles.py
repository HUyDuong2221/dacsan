"""Quản lý vai trò: danh mục chức năng, vai trò tự tạo, chống leo thang quyền."""
from helpers import A, _login

from app.db import SessionLocal
from app.permissions import ALL_PERMISSIONS
from app.services.roles import ensure_roles, role_by_code


def _roles(client, h):
    return {r["code"]: r for r in client.get(f"{A}/roles", headers=h).json()}


def _user(client, auth, email, role):
    r = client.post(f"{A}/users", headers=auth, json={"email": email, "role": role, "password": "pass-word-14"})
    assert r.status_code == 201, r.text
    return r.json()["id"], _login(client, email, "pass-word-14")[1]


def test_default_roles_and_catalog(client, auth):
    roles = _roles(client, auth)
    assert {"admin", "editor", "contributor"} <= set(roles)
    admin = roles["admin"]
    assert admin["permissions"] == list(ALL_PERMISSIONS) and not admin["editable"] and not admin["deletable"]
    assert roles["contributor"]["permissions"] == ["toc.edit"]
    assert roles["contributor"]["editable"] and not roles["contributor"]["deletable"]
    # hệ thống liệt kê đủ mọi chức năng
    groups = client.get(f"{A}/roles/permissions", headers=auth).json()
    assert [p["key"] for g in groups for p in g["items"]] == list(ALL_PERMISSIONS)
    assert all(p["label"] and p["grantable"] for g in groups for p in g["items"])
    me = client.get(f"{A}/auth/me", headers=auth).json()
    assert me["role"] == "admin" and me["role_name"] == "Quản trị viên" and me["permissions"] == list(ALL_PERMISSIONS)
    # vai trò quản trị không sửa, không xóa được
    assert client.put(f"{A}/roles/{admin['id']}", headers=auth, json={"permissions": []}).status_code == 422
    assert client.delete(f"{A}/roles/{admin['id']}", headers=auth).status_code == 422
    assert client.delete(f"{A}/roles/{roles['contributor']['id']}", headers=auth).status_code == 422


def test_custom_role_lifecycle(client, auth):
    assert client.post(f"{A}/roles", headers=auth, json={"name": " "}).status_code == 422
    assert client.post(f"{A}/roles", headers=auth, json={"name": "Lạ", "permissions": ["khong.co"]}).status_code == 422
    r = client.post(f"{A}/roles", headers=auth, json={"name": "Người đăng bài", "permissions": ["posts.manage"]})
    assert r.status_code == 201, r.text
    role = r.json()
    assert role["code"] == "nguoi-dang-bai" and role["permissions"] == ["posts.manage"] and role["deletable"]
    assert client.post(f"{A}/roles", headers=auth, json={"name": "NGƯỜI ĐĂNG BÀI"}).status_code == 409

    uid, h = _user(client, auth, "dangbai@t.vn", role["code"])
    assert client.get(f"{A}/auth/me", headers=h).json()["permissions"] == ["posts.manage"]
    assert client.get(f"{A}/users", headers=auth).json()[-1]["role_name"] == "Người đăng bài"
    # soạn được bài nhưng chưa công bố được, không xóa được, không vào mục khác
    p = client.post(f"{A}/posts", headers=h, json={"title": "Bài của người đăng bài", "published": False})
    assert p.status_code == 201, p.text
    pid = p.json()["id"]
    assert client.put(f"{A}/posts/{pid}", headers=h, json={"published": True}).status_code == 403
    assert client.post(f"{A}/posts", headers=h, json={"title": "Công bố luôn", "published": True}).status_code == 403
    assert client.delete(f"{A}/posts/{pid}", headers=h).status_code == 403
    for path in ("issues", "toc-entries", "fields", "submissions", "stats", "users", "roles", "settings", "audit-logs"):
        assert client.get(f"{A}/{path}", headers=h).status_code == 403, path

    # thêm quyền công bố: có hiệu lực ngay với token đang dùng
    r = client.put(f"{A}/roles/{role['id']}", headers=auth, json={"permissions": ["posts.publish"]})
    assert r.json()["permissions"] == ["posts.manage", "posts.publish"]  # quyền bắt buộc đi kèm được tự thêm
    assert client.put(f"{A}/posts/{pid}", headers=h, json={"published": True}).status_code == 200
    # bỏ quyền công bố: bài đang công bố không sửa được nữa
    client.put(f"{A}/roles/{role['id']}", headers=auth, json={"permissions": ["posts.delete"]})
    assert client.put(f"{A}/posts/{pid}", headers=h, json={"title": "Sửa lén"}).status_code == 403
    assert client.delete(f"{A}/posts/{pid}", headers=h).status_code == 403
    row = client.get(f"{A}/audit-logs", headers=auth, params={"entity": "roles"}).json()["items"][0]
    assert "bỏ: Công bố" in row["summary"]

    # đang có người dùng thì không xóa được vai trò
    assert client.delete(f"{A}/roles/{role['id']}", headers=auth).status_code == 409
    assert client.put(f"{A}/users/{uid}", headers=auth, json={"role": "contributor"}).status_code == 200
    assert client.delete(f"{A}/roles/{role['id']}", headers=auth).status_code == 204
    client.delete(f"{A}/users/{uid}", headers=auth)
    client.delete(f"{A}/posts/{pid}", headers=auth)


def test_no_privilege_escalation(client, auth):
    hr = client.post(f"{A}/roles", headers=auth, json={
        "name": "Quản lý nhân sự", "permissions": ["users.manage", "roles.manage", "toc.edit"]}).json()
    uid, h = _user(client, auth, "nhansu@t.vn", hr["code"])
    roles = _roles(client, h)
    assert not roles["admin"]["assignable"] and not roles["editor"]["assignable"] and roles["contributor"]["assignable"]
    admin_id = next(u["id"] for u in client.get(f"{A}/users", headers=h).json() if u["role"] == "admin")
    # không tạo, sửa, xóa, đặt lại mật khẩu được tài khoản quản trị
    new = {"email": "leo@t.vn", "password": "pass-word-14"}
    assert client.post(f"{A}/users", headers=h, json={**new, "role": "admin"}).status_code == 403
    assert client.post(f"{A}/users", headers=h, json={**new, "role": "editor"}).status_code == 403
    assert client.put(f"{A}/users/{admin_id}", headers=h, json={"password": "chiem-quyen-1"}).status_code == 403
    assert client.post(f"{A}/users/{admin_id}/reset-link", headers=h).status_code == 403
    assert client.delete(f"{A}/users/{admin_id}", headers=h).status_code == 403
    assert client.put(f"{A}/users/{uid}", headers=h, json={"role": "contributor"}).status_code == 422  # tự đổi vai trò
    # tài khoản trong phạm vi quyền thì quản lý được, nhưng không nâng lên vai trò cao hơn
    c = client.post(f"{A}/users", headers=h, json={**new, "role": "contributor"})
    assert c.status_code == 201, c.text
    cid = c.json()["id"]
    assert client.put(f"{A}/users/{cid}", headers=h, json={"role": "admin"}).status_code == 403
    assert client.put(f"{A}/users/{cid}", headers=h, json={"full_name": "Đã sửa", "role": "contributor"}).status_code == 200
    # không cấp quyền mình không có, không sửa vai trò của mình hay vai trò cao hơn
    assert client.post(f"{A}/roles", headers=h, json={"name": "Vượt", "permissions": ["backups.manage"]}).status_code == 403
    assert client.put(f"{A}/roles/{hr['id']}", headers=h, json={"permissions": []}).status_code == 403
    assert client.put(f"{A}/roles/{roles['editor']['id']}", headers=h, json={"permissions": []}).status_code == 403
    assert client.delete(f"{A}/roles/{roles['editor']['id']}", headers=h).status_code == 403
    sub = client.post(f"{A}/roles", headers=h, json={"name": "Phụ việc", "permissions": ["toc.edit"]})
    assert sub.status_code == 201, sub.text
    assert client.put(f"{A}/roles/{sub.json()['id']}", headers=h, json={"permissions": ["stats.view"]}).status_code == 403
    grant = {p["key"]: p["grantable"] for g in client.get(f"{A}/roles/permissions", headers=h).json() for p in g["items"]}
    assert grant["toc.edit"] and not grant["backups.manage"]
    assert client.delete(f"{A}/roles/{sub.json()['id']}", headers=h).status_code == 204
    for i in (cid, uid):
        client.delete(f"{A}/users/{i}", headers=auth)
    client.delete(f"{A}/roles/{hr['id']}", headers=auth)


def test_partial_permissions(client, auth):
    """Quyền "Giao diện" gồm cả thông tin website; tạo/sửa số kèm tạo/sửa mục lục nhưng không vượt được quyền xóa và
    số đã công bố; xem bài gửi không kèm quyền duyệt."""
    role = client.post(f"{A}/roles", headers=auth, json={
        "name": "Thiết kế", "permissions": ["appearance.manage", "issues.manage", "submissions.view"]}).json()
    assert "toc.edit" in role["permissions"]  # quyền số đặc san kèm quyền mục lục
    uid, h = _user(client, auth, "thietke@t.vn", role["code"])
    issn = next(x for x in client.get(f"{A}/settings", headers=h).json() if x["key"] == "issn")
    assert client.put(f"{A}/settings/{issn['id']}", headers=h, json={"value": "1111-2222"}).status_code == 200
    assert client.get("/api/v1/public/site").json()["issn"] == "1111-2222"
    client.put(f"{A}/settings/{issn['id']}", headers=h, json={"value": issn["value"]})

    n = client.post(f"{A}/issues", headers=auth, json={"number": 1400, "published_at": "2027-03-01", "theme": "x", "published": True}).json()
    body = {"items": [{"title": "Dòng nhập", "page": 1}]}
    assert client.post(f"{A}/issues/{n['id']}/toc/import", headers=h, json=body).status_code == 403
    client.put(f"{A}/issues/{n['id']}", headers=auth, json={"published": False})
    assert client.post(f"{A}/issues/{n['id']}/toc/import", headers=h, json={**body, "replace": True}).status_code == 403
    assert client.post(f"{A}/issues/{n['id']}/toc/import", headers=h, json=body).status_code == 200
    e = client.post(f"{A}/toc-entries", headers=h, json={"issue_id": n["id"], "title": "Dòng thêm tay"})
    assert e.status_code == 201, e.text
    eid = e.json()["id"]
    assert client.put(f"{A}/toc-entries/{eid}", headers=h, json={"body": "toàn văn"}).status_code == 200
    assert client.delete(f"{A}/toc-entries/{eid}", headers=h).status_code == 403
    # thêm quyền Xóa số đặc san thì xóa được dòng mục lục, nhưng số đã công bố vẫn cần quyền Công bố
    client.put(f"{A}/roles/{role['id']}", headers=auth, json={"permissions": role["permissions"] + ["issues.delete"]})
    client.put(f"{A}/issues/{n['id']}", headers=auth, json={"published": True})
    assert client.delete(f"{A}/toc-entries/{eid}", headers=h).status_code == 403
    client.put(f"{A}/issues/{n['id']}", headers=auth, json={"published": False})
    assert client.delete(f"{A}/toc-entries/{eid}", headers=h).status_code == 204

    assert client.get(f"{A}/submissions", headers=h).status_code == 200
    assert client.post(f"{A}/submissions/1/decision", headers=h, json={"status": "reviewing", "note": "x"}).status_code == 403
    assert client.put(f"{A}/submissions/1", headers=h, json={"note_internal": "x"}).status_code == 403
    assert client.post(f"{A}/submissions/1/reviews", headers=h, json={
        "reviewer_name": "AB", "reviewer_email": "a@b.vn", "due_date": "2099-01-01"}).status_code == 403
    assert client.delete(f"{A}/submissions/1", headers=h).status_code == 403
    client.delete(f"{A}/issues/{n['id']}", headers=auth)
    client.delete(f"{A}/users/{uid}", headers=auth)
    client.delete(f"{A}/roles/{role['id']}", headers=auth)


def test_deleted_default_role_stays_deleted(client, auth):
    editor = _roles(client, auth)["editor"]
    if editor["user_count"]:  # còn người dùng từ test trước thì bỏ qua phần xóa
        return
    assert client.delete(f"{A}/roles/{editor['id']}", headers=auth).status_code == 204
    with SessionLocal() as db:
        ensure_roles(db)  # chạy mỗi lần khởi động: không được tạo lại vai trò đã xóa
        assert role_by_code(db, "editor") is None
    r = client.post(f"{A}/roles", headers=auth, json={"name": editor["name"], "permissions": editor["permissions"]})
    assert r.status_code == 201 and r.json()["permissions"] == editor["permissions"]
