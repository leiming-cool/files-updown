"""文件相关 API 测试：上传、列表、详情、下载、删除、权限、分页。"""
from __future__ import annotations

import io


def _upload(client, token: str, filename: str = "test.txt", content: bytes = b"x"):
    return client.post(
        "/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": (filename, io.BytesIO(content), "application/octet-stream")},
    )


# ---- 上传 ----


def test_upload_file(client, admin_token):
    """上传文件成功，返回存储名称与元数据。"""
    response = _upload(client, admin_token, "hello.txt", b"hello world")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["filename"].endswith(".txt")  # 存储名以原始扩展名结尾
    assert data["original_name"] == "hello.txt"
    assert data["size"] == 11
    assert "download_url" in data


def test_upload_without_auth(client):
    """未登录上传返回 401。"""
    response = _upload(client, "", )
    assert response.status_code == 401


def test_upload_invalid_token(client):
    """无效令牌返回 401。"""
    response = _upload(client, "invalid-token-xyz")
    assert response.status_code == 401


def test_upload_filename_path_traversal(client, admin_token):
    """文件名含路径穿越字符时被清理，只取 basename。"""
    response = _upload(client, admin_token, "../../etc/passwd", b"evil")
    assert response.status_code == 200
    data = response.json()
    # 存储名不含路径分隔符（take basename 后清理）
    assert "/" not in data["filename"]
    assert "\\" not in data["filename"]
    # 原始名记录的是请求里传入的文件名
    assert data["original_name"] == "../../etc/passwd"


def test_upload_empty_file_rejected(client, admin_token):
    """上传空文件返回 400。"""
    response = _upload(client, admin_token, "empty.txt", b"")
    assert response.status_code == 400


def test_upload_duplicate_name_generates_unique(client, admin_token):
    """同名文件多次上传生成不同存储名。"""
    content = b"same content"
    r1 = _upload(client, admin_token, "dup.txt", content)
    r2 = _upload(client, admin_token, "dup.txt", content)
    name1 = r1.json()["filename"]
    name2 = r2.json()["filename"]
    assert name1 != name2
    assert name1.endswith(".txt")
    assert name2.endswith(".txt")


# ---- 列表 ----


def test_list_files(client, admin_token):
    """获取文件列表包含已上传文件。"""
    _upload(client, admin_token, "listfile.txt", b"123")
    response = client.get("/files", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert "files" in data
    # 存储名以 _<时间戳>_<随机> 形式生成，前缀仍是原始主名
    assert any("listfile" in f["filename"] for f in data["files"])
    assert any(f["original_name"] == "listfile.txt" for f in data["files"])


def test_list_files_pagination(client, admin_token):
    """分页返回预期的字段。"""
    response = client.get(
        "/files",
        params={"page": 1, "page_size": 1},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["page_size"] == 1
    assert isinstance(data["total"], int)
    assert data["total_pages"] >= 1
    assert "has_next" in data
    assert "has_prev" in data


def test_list_files_filter_by_type(client, admin_token):
    """按文件类型过滤（text 前缀匹配 text/plain）。"""
    _upload(client, admin_token, "filter_test.txt", b"x")
    response = client.get(
        "/files",
        params={"file_type": "text"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    for f in data["files"]:
        assert "text" in f["type"]


def test_list_files_search(client, admin_token):
    """按文件名/原名搜索。"""
    _upload(client, admin_token, "searchname.txt", b"x")
    response = client.get(
        "/files",
        params={"search": "searchname"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    data = response.json()
    matched = [f for f in data["files"] if "searchname" in f["original_name"]]
    assert len(matched) >= 1


def test_list_files_only_mine(client, admin_token):
    """列表只返回当前用户自己的文件。"""
    _upload(client, admin_token, "myprivate.txt", b"x")
    response = client.get("/files", headers={"Authorization": f"Bearer {admin_token}"})
    data = response.json()
    for f in data["files"]:
        assert f["uploaded_by"] == "admin"


# ---- 详情 ----


def test_get_file_detail(client, admin_token):
    """获取上传文件的详情，内容正确。"""
    response = _upload(client, admin_token, "detail.txt", b"detail-content")
    file_id = response.json()["filename"]

    response = client.get(f"/file/{file_id}", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["filename"] == file_id
    assert data["original_name"] == "detail.txt"
    assert data["size"] == 14


def test_get_file_not_found(client, admin_token):
    """文件不存在返回 404。"""
    response = client.get(
        "/file/doesnotexist.txt",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404


# ---- 下载 ----


def test_download_file(client, admin_token):
    """带令牌下载文件返回内容。"""
    content = b"download-contents"
    response = _upload(client, admin_token, "download.txt", content)
    file_id = response.json()["filename"]

    response = client.get(
        f"/download/admin/{file_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert response.content == content


def test_download_file_without_token(client, admin_token):
    """未登录下载返回 401。"""
    response = _upload(client, admin_token, "nodeed.txt", b"x")
    file_id = response.json()["filename"]

    response = client.get(f"/download/admin/{file_id}")
    assert response.status_code == 401


def test_download_nonexistent_file(client, admin_token):
    """下载不存在的文件返回 404。"""
    response = client.get(
        "/download/admin/doesnotexist.txt",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404


# ---- 删除 ----


def test_delete_file(client, admin_token):
    """删除文件成功。"""
    response = _upload(client, admin_token, "todelete.txt", b"deleted")
    file_id = response.json()["filename"]

    response = client.delete(
        f"/file/{file_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 200
    assert "删除" in response.json()["message"]
    # 再请求一次已不存在
    response = client.get(
        f"/file/{file_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404


def test_delete_nonexistent_file(client, admin_token):
    """删除不存在的文件返回 404。"""
    response = client.delete(
        "/file/doesnotexist.txt",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 404


# ---- 权限：普通用户 / 他人文件 ----


def test_user_upload_and_list_own_file(client, user_token):
    """普通用户上传后可以列出自己的文件。"""
    _upload(client, user_token, "mine.txt", b" mine ")
    response = client.get("/files", headers={"Authorization": f"Bearer {user_token}"})
    assert response.status_code == 200
    names = [f["filename"] for f in response.json()["files"]]
    assert any("mine" in n for n in names)


def test_user_cannot_delete_another_user_file(client, admin_token, user_token):
    """普通用户不能删除他人上传的文件（403/404）。"""
    # admin 上传一个文件
    up = _upload(client, admin_token, "secret.txt", b"admin's data")
    file_id = up.json()["filename"]

    # 普通用户尝试删除
    response = client.delete(
        f"/file/{file_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code in (403, 404)


def test_user_cannot_access_other_user_file(client, admin_token, user_token):
    """普通用户无权限访问他人上传的文件详情。"""
    up = _upload(client, admin_token, "private.txt", b"private data")
    file_id = up.json()["filename"]

    response = client.get(
        f"/file/{file_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code in (403, 404)


def test_user_cannot_download_other_user_file(client, admin_token, user_token):
    """普通用户无法下载他人文件（URL 中的 username 与他人不符，403）。"""
    up = _upload(client, admin_token, "priv.txt", b"private")
    file_id = up.json()["filename"]

    # 以普通用户身份请求下载 /download/admin/...（路径里的 username 是 admin）
    response = client.get(
        f"/download/admin/{file_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    # 用户不匹配 → 403 或 404
    assert response.status_code in (403, 404)


# ---- API 别名 ----


def test_api_prefix_list_files(client, admin_token):
    """/api 别名能正常获取文件列表。"""
    response = client.get("/api/files", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    assert "files" in response.json()


def test_api_prefix_upload(client, admin_token):
    """/api 别名上传。"""
    response = client.post(
        "/api/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("apitest.txt", io.BytesIO(b"api"), "text/plain")},
    )
    assert response.status_code == 200
    assert response.json()["success"] is True