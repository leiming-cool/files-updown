"""pytest 全局配置：测试环境隔离与公共夹具。

关键约束：``upload_tools.config`` 与 ``upload_tools.storage`` 在 **导入时**
就读取 ``UPLOAD_TOOLS_DATA_DIR`` 并创建仓储单例，因此必须在导入 upload_tools
之前设置好环境变量。conftest 先于测试模块被 pytest 导入，在此处设置即可保证
隔离生效，测试永远不会读写真实的 ``data/`` 目录。

测试用户采用 **唯一用户名**（``testuser_<n>``），避免某个测试修改密码后
影响后续测试（共享账户会被并发改密破坏）。
"""
from __future__ import annotations

import atexit
import itertools
import os
import shutil
import tempfile

# ---- 在导入 upload_tools 之前设置隔离的数据目录 ----
_TEST_DATA_DIR = tempfile.mkdtemp(prefix="upload_tools_test_")
os.environ["UPLOAD_TOOLS_DATA_DIR"] = _TEST_DATA_DIR
# 固定的管理员密码，便于测试登录（仅测试环境使用）
os.environ["UPLOAD_TOOLS_ADMIN_PASSWORD"] = "TestPass123"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from upload_tools.app import create_app  # noqa: E402
from upload_tools.config import reload_settings  # noqa: E402

# 进程退出时清理临时数据目录
atexit.register(shutil.rmtree, _TEST_DATA_DIR, ignore_errors=True)

# 测试用户计数器（保证用户名唯一）
_user_seq = itertools.count(1)
DEFAULT_TEST_PASSWORD = "TestPass123"


@pytest.fixture(scope="session")
def data_dir() -> str:
    """隔离的测试数据目录（会话级，所有测试共享）。"""
    return _TEST_DATA_DIR


@pytest.fixture
def client():
    """每个测试独立的 FastAPI 测试客户端（应用实例级隔离）。"""
    # 重新加载配置，确保数据目录指向测试临时目录
    reload_settings()
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin_token(client) -> str:
    """默认管理员令牌。"""
    response = client.post(
        "/login",
        data={"username": "admin", "password": DEFAULT_TEST_PASSWORD},
    )
    return response.json().get("access_token")


@pytest.fixture
def admin_headers(admin_token) -> dict:
    """默认管理员请求头。"""
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def test_user(client) -> dict:
    """创建一个唯一用户并返回其信息（用户名 + 密码）。

    通过公开 `/register` 接口注册，保证每个测试拿到独立账户，
    互不干扰（不会因其他测试改密而失效）。
    """
    n = next(_user_seq)
    username = f"testuser_{n}"
    password = DEFAULT_TEST_PASSWORD
    response = client.post(
        "/register",
        data={"username": username, "password": password, "invite_code": "FILE2024"},
    )
    assert response.status_code == 200, f"创建测试用户失败: {response.text}"
    return {"username": username, "password": password}


@pytest.fixture
def user_token(client, test_user) -> str:
    """测试用户令牌。"""
    response = client.post(
        "/login",
        data={
            "username": test_user["username"],
            "password": test_user["password"],
        },
    )
    return response.json().get("access_token")


@pytest.fixture
def user_headers(user_token) -> dict:
    """测试用户请求头。"""
    return {"Authorization": f"Bearer {user_token}"}