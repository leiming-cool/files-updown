"""认证相关 API 测试：登录、注册、登出、当前用户、密码管理。"""
from __future__ import annotations


def _login(client, username: str, password: str):
    return client.post("/login", data={"username": username, "password": password})


def _register(client, username: str, password: str, invite_code: str = "FILE2024"):
    return client.post(
        "/register",
        data={"username": username, "password": password, "invite_code": invite_code},
    )


# ---- 登录 ----


def test_login_success(client):
    """正确用户名密码登录成功，返回 token 与用户信息。"""
    response = _login(client, "admin", "TestPass123")
    assert response.status_code == 200
    data = response.json()
    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["username"] == "admin"


def test_login_wrong_password(client):
    """密码错误返回 401。"""
    response = _login(client, "admin", "wrong-password")
    assert response.status_code == 401
    assert response.json()["detail"] == "密码错误"


def test_login_nonexistent_user(client):
    """用户不存在返回 401。"""
    response = _login(client, "ghost", "whatever")
    assert response.status_code == 401
    assert response.json()["detail"] == "用户不存在"


def test_login_missing_fields(client):
    """缺少用户名或密码返回 400。"""
    response = client.post("/login", data={"username": "admin"})
    assert response.status_code == 400
    response = client.post("/login", data={"password": "x"})
    assert response.status_code == 400


def test_login_disabled_user(client, admin_headers):
    """被禁用的用户无法登录（403）。

    通过管理员接口创建一个 is_active=False 的用户，再尝试登录。
    """
    client.post(
        "/users/create",
        json={
            "username": "disabledbob",
            "password": "correctpassword",
            "is_active": False,
        },
        headers=admin_headers,
    )
    response = _login(client, "disabledbob", "correctpassword")
    assert response.status_code == 403
    assert response.json()["detail"] == "用户已被禁用"


# ---- 注册 ----


def test_register_success(client):
    """有效邀请码注册成功，之后能登录。"""
    response = _register(client, "newalice", "newpass123")
    assert response.status_code == 200
    assert response.json()["message"] == "注册成功"
    response = _login(client, "newalice", "newpass123")
    assert response.status_code == 200


def test_register_duplicate_username(client):
    """重复用户名返回 409。"""
    _register(client, "dupuser", "correctpass123")
    response = _register(client, "dupuser", "anotherpass123")
    assert response.status_code == 409
    assert response.json()["detail"] == "用户已存在"


def test_register_invalid_invite_code(client):
    """错误邀请码返回 403。"""
    response = _register(client, "newuser", "correctpass123", invite_code="wrong")
    assert response.status_code == 403
    assert response.json()["detail"] == "邀请码错误"


def test_register_missing_fields(client):
    """缺少用户名或密码返回 400。"""
    response = client.post("/register", data={"username": "onlyname"})
    assert response.status_code == 400
    response = client.post("/register", data={"password": "onlypass"})
    assert response.status_code == 400
    response = client.post("/register", data={})
    assert response.status_code == 400


def test_register_validation_rules(client):
    """注册校验规则：用户名 < 3 字符、密码 < 6 字符。"""
    response = _register(client, "ab", "correctpass123")  # 用户名 < 3 字符
    assert response.status_code == 400
    response = _register(client, "ab", "short")  # 密码 < 6 字符
    assert response.status_code == 400
    response = _register(client, "ab", "correctpass123")
    assert response.status_code == 400


# ---- 登出 ----


def test_logout(client, admin_token):
    """登出后 token 失效。"""
    response = client.get("/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    response = client.post("/logout", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    response = client.get("/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 401


def test_logout_not_logged_in(client):
    """未登录时登出也返回成功（幂等）。"""
    response = client.post("/logout")
    assert response.status_code == 200


# ---- 获取当前用户 ----


def test_get_current_user(client, admin_token):
    """获取当前用户信息（不含密码）。"""
    response = client.get("/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "admin"
    assert data["is_active"] is True
    assert "password" not in data


def test_get_current_user_no_token(client):
    """未登录返回 401。"""
    response = client.get("/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "未登录或会话已过期"


# ---- 修改密码 ----


def test_change_password_client(client, test_user, user_token):
    """普通用户修改自己的密码需要验证旧密码，改后用新密码可登录。"""
    response = client.post(
        "/change-password",
        data={"old_password": test_user["password"], "new_password": "newpass789"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 200
    # 用新密码能登录
    response = _login(client, test_user["username"], "newpass789")
    assert response.status_code == 200
    # 旧密码不能再登录
    response = _login(client, test_user["username"], test_user["password"])
    assert response.status_code == 401


def test_change_password_wrong_old_password(client, test_user, user_token):
    """旧密码错误时修改失败。"""
    response = client.post(
        "/change-password",
        data={"old_password": "wrong-old", "new_password": "newpass123"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "旧密码错误"


def test_change_password_not_logged_in(client):
    """未登录时修改密码失败。"""
    response = client.post(
        "/change-password",
        data={"old_password": "x", "new_password": "y"},
    )
    assert response.status_code == 401


def test_change_password_missing_fields(client, test_user, user_token):
    """缺少旧密码或新密码返回 400。"""
    response = client.post(
        "/change-password",
        data={"old_password": test_user["password"]},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 400
    response = client.post(
        "/change-password",
        data={"new_password": "x"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 400


# ---- 重置密码（管理员） ----


def test_reset_password_admin_success(client, admin_headers):
    """管理员成功重置用户密码（无需旧密码）。"""
    client.post(
        "/users/create",
        json={"username": "newuser123", "password": "initpass123"},
        headers=admin_headers,
    )
    response = client.post(
        "/reset-password",
        data={"username": "newuser123", "new_password": "resetedpass123"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["message"] == "用户 newuser123 的密码已重置"
    # 重置后能登录
    response = _login(client, "newuser123", "resetedpass123")
    assert response.status_code == 200


def test_reset_password_admin_not_found(client, admin_headers):
    """管理员重置不存在的用户返回 404。"""
    response = client.post(
        "/reset-password",
        data={"username": "ghostuser", "new_password": "x"},
        headers=admin_headers,
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "用户不存在"


def test_reset_password_admin_missing_fields(client, admin_headers):
    """缺少字段返回 400。"""
    response = client.post(
        "/reset-password",
        data={"username": "someuser"},
        headers=admin_headers,
    )
    assert response.status_code == 400
    response = client.post(
        "/reset-password",
        data={"new_password": "x"},
        headers=admin_headers,
    )
    assert response.status_code == 400


def test_reset_password_regular_user_self(client, test_user, user_token):
    """普通用户能重置自己的密码（接口不强制旧密码，与 change-password 不同）。"""
    response = client.post(
        "/reset-password",
        data={"username": test_user["username"], "new_password": "newpass789"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 200
    # 重置后能用新密码登录
    response = _login(client, test_user["username"], "newpass789")
    assert response.status_code == 200


def test_reset_password_not_logged_in(client):
    """未登录时重置密码失败。"""
    response = client.post(
        "/reset-password",
        data={"username": "alice", "new_password": "x"},
    )
    assert response.status_code == 401


def test_reset_password_regular_user_others_forbidden(client, user_token):
    """普通用户不能重置他人密码（403）。"""
    response = client.post(
        "/reset-password",
        data={"username": "admin", "new_password": "x"},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "只能修改自己的密码"


# ---- API 别名（/api 前缀） ----


def test_api_prefix_login(client):
    """/api 别名能正常访问。"""
    response = client.post("/api/login", data={"username": "admin", "password": "TestPass123"})
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_api_prefix_me(client, admin_token):
    """"/api/me" 正常。"""
    response = client.get("/api/me", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert response.json()["username"] == "admin"