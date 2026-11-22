"""Beta Academy 的最小真机 UI Smoke：冷启动、关键锚点、真实导航点击。"""

from __future__ import annotations

import pytest

from flows import (
    HOME_LANGUAGE,
    HOME_SEARCH,
    MINE_STUDY,
    TAB_HOME,
    TAB_MINE,
    goto_home,
    open_tab,
)

pytestmark = pytest.mark.platform("android")


async def test_beta_academy_ui_smoke(app):
    """启动应用 -> 检查首页 -> 打开我的 -> 返回首页。"""

    landing = await goto_home(app)
    assert landing == "home", (
        "冷启动后未进入已登录首页；当前可能停留在登录页。"
        "请在真机上人工完成登录后重新运行 UI Smoke，不会自动输入凭据。"
    )

    assert await app.wait_for(HOME_SEARCH, timeout=8), (
        "首页关键元素缺失：accessibility desc=Search"
    )
    assert await app.wait_for(HOME_LANGUAGE, timeout=8), (
        "首页关键元素缺失：accessibility desc=language"
    )

    assert await open_tab(app, TAB_MINE, anchor=MINE_STUDY, timeout=8), (
        "点击「我的」后未出现「学习时长」关键区块"
    )

    assert await open_tab(app, TAB_HOME, anchor=HOME_SEARCH, timeout=8), (
        "点击「首页」后未返回首页 Search 锚点"
    )