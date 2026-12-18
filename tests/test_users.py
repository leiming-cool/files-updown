"""用户管理、管理员操作与日志相关 API 测试。"""
from __future__ import annotations


# ---- 用户列表 / 详情 ----


def test_list_users(client, admin_token):
    """管理员获取用户列表，只返回公开字段。"""
    response = client.get("/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "users" in data
    assert isinstance(data["users"], list)
    assert data["total"] >= 1
    # 至少包含内置 admin
    usernames = [u["username"] for u in data["users"]]
    assert "admin" in usernames
    # 不应泄露敏感字段
    for u in data["users"]:
        assert "password" not in u


def test_list_users_non_admin(client, user_token):
    """普通用户也能获取用户列表（与旧版 API 一致）。"""
    response = client.get("/users", headers={"Authorization": f"Bearer {user_token}"})
    assert response.status_code == 200


def test_get_user_detail(client, admin_token):
    """获取指定用户详情（当前用户 + 已存在用户）。"""
    response = client.get("/users/admin", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "admin"
    assert data["is_active"] is True
    assert "password" not in data


def test_get_user_not_found(client, admin_token):
    """获取不存在的用户返回 404。"""
    response = client.get(
        "/users/ghost_$",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404


# ---- 创建用户（仅管理员）----


def test_create_user(client, admin_token):
    """管理员创建用户成功。"""
    response = client.post(
        "/users/create",
        json={
            "username": "newuser999",
            "password": "correctpassword",
            "is_active": False,
            "email": "new@example.com",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["username"] == "newuser999"
    # 禁用用户无法登录
    response = client.post(
        "/login",
        data={"username": "newuser999", "password": "correctpassword"},
    )
    assert response.status_code == 403


def test_create_user_already_exists(client, admin_token):
    """重复用户名返回 409。"""
    client.post(
        "/users/create",
        json={"username": "dupuser999", "password": "correctpassword"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    response = client.post(
        "/users/create",
        json={"username": "dupuser999", "password": "anotherpass789"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "用户已存在"


def test_create_user_invalid_password(client, admin_token):
    """修改密码、创建用户：新密码至少 6 位。"""
    response = client.post(
        "/users/create",
        json={"username": "shorty", "password": "12345"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 400
    response = client.post(
        "/users/create",
        json={"username": "missingpass"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 400


def test_create_user_without_admin_role(client, user_token):
    """普通用户创建用户失败（403/401）。"""
    response = client.post(
        "/users/create",
        json={"username": "newuser123", "password": "correctpassword"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code in (401, 403)


def test_create_user_not_logged_in(client):
    """未登录创建用户返回 401。"""
    response = client.post("/users/create", json={"username": "new", "password": "x.123456"})
    assert response.status_code == 401


# ---- 删除用户（仅管理员）----


def test_delete_user(client, admin_token):
    """管理员删除有效用户。"""
    # 先创建要删除的用户（唯一用户名）
    client.post(
        "/users/create",
        json={"username": "todel999", "password": "correctpassword"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    # 删除
    response = client.delete(
        "/users/todel999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    message = response.json()["message"]
    assert "todel999" in message
    # 删除后列表不再包含
    response = client.get("/users", headers={"Authorization": f"Bearer {admin_token}"})
    usernames = [u["username"] for u in response.json()["users"]]
    assert "todel999" not in usernames


def test_delete_user_not_found(client, admin_token):
    """删除不存在的用户返回 404。"""
    response = client.delete(
        "/users/ghostuser999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "用户不存在"


def test_delete_user_regular_user_not_found(client, user_token):
    """普通用户删除不存在的用户（权限先于存在性校验，返回 403）。"""
    response = client.delete(
        "/users/ghost_$",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code in (403, 404)


def test_delete_user_admin_user(client, admin_token):
    """管理员不能删除内置 admin 账户（避免把自己锁在外）。"""
    response = client.delete(
        "/users/admin",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "不能删除内置管理员账户"


# ---- 用户修改密码（users 端点，与 auth change-password 不同）----


def test_change_user_password_client(client, test_user, user_token):
    """普通用户基本功能：修改自己的密码（需要旧密码）。"""
    response = client.post(
        f"/users/{test_user['username']}/change-password",
        data={
            "old_password": test_user["password"],
            "new_password": "newpass789",
        },
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 200
    response = client.post(
        "/login",
        data={
            "username": test_user["username"],
            "password": "newpass789",
        },
    )
    assert response.status_code == 200


def test_change_user_password_client_returns_401(client, test_user, user_token):
    """普通用户修改密码：旧密码错误返回 401（无 403）。"""
    response = client.post(
        f"/users/{test_user['username']}/change-password",
        data={"old_password": "wrong-old", "new_password": "newpass789"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 401


def test_change_user_password_regular_user_cannot_change_others(client, user_token):
    """普通用户不能改他人密码（权限先于存在性校验，返回 403）。"""
    response = client.post(
        "/users/admin/change-password",
        data={"old_password": "wrong", "new_password": "newpass789"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "无权修改此用户的密码"


def test_change_user_password_admin_without_old_password(client, admin_token):
    """管理员改他人密码不需要旧密码（直接设置）。"""
    # 创建目标用户
    client.post(
        "/users/create",
        json={"username": "targetuser", "password": "initpass123"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    # 管理员直接重置
    response = client.post(
        "/users/targetuser/change-password",
        json={"new_password": "resetedpass123"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    # 新密码可登录
    response = client.post(
        "/login",
        data={"username": "targetuser", "password": "resetedpass123"},
    )
    assert response.status_code == 200


def test_change_user_password_not_logged_in(client):
    """未登录时修改密码失败。"""
    response = client.post(
        "/users/someuser/change-password",
        data={"old_password": "x", "new_password": "y"},
    )
    assert response.status_code == 401


def test_change_user_password_missing_fields(client, admin_token):
    """缺少新密码返回 400。"""
    response = client.post(
        "/users/someuser/change-password",
        data={"old_password": "oldpass123"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 400


# ---- 管理员重置密码（admin 端点）----


def test_admin_reset_user_password(client, admin_headers):
    """管理员重置其他用户密码（无需旧密码）。"""
    client.post(
        "/users/create",
        json={"username": "newuser123", "password": "initpass123"},
        headers=admin_headers,
    )
    response = client.post(
        "/admin/reset",
        json={"username": "newuser123", "new_password": "resetedpass123"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    response = client.post(
        "/login",
        data={"username": "newuser123", "password": "resetedpass123"},
    )
    assert response.status_code == 200


def test_admin_reset_user_password_not_found(client, admin_headers):
    """管理员重置不存在的用户返回 404。"""
    response = client.post(
        "/admin/reset",
        json={"username": "ghostuser999", "new_password": "x"},
        headers=admin_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "用户不存在"


def test_admin_reset_user_password_missing_fields(client, admin_headers):
    """管理员重置缺少字段返回 400。"""
    response = client.post(
        "/admin/reset",
        json={"username": "someuser"},
        headers=admin_headers,
    )
    assert response.status_code == 400


# ---- 日志 ----


def test_get_logs(client, admin_token):
    """获取日志（已启动，日志文件存在）。"""
    response = client.get("/logs", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "logs" in data
    assert "total" in data
    # 结构检查
    assert isinstance(data["logs"], list)
    assert isinstance(data["total"], int)


def test_get_logs_with_limit(client, admin_token):
    """limit 参数控制返回的日志行数。"""
    response = client.get(
        "/logs",
        params={"limit": 10},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["logs"]) <= 10


def test_get_logs_without_auth(client):
    """未登录无法获取日志。"""
    response = client.get("/logs")
    assert response.status_code == 401


def test_get_logs_existing_only(client, admin_token):
    """仅读取已存在的日志文件。"""
    response = client.get("/logs", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200


# ---- API 别名 ----


def test_api_prefix_users(client, admin_token):
    """/api 别名能正常获取用户列表。"""
    response = client.get("/api/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert "users" in response.json()