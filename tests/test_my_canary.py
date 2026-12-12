"""Unit tests cho Bonus B1: StickyRouter (canary giữ nguyên bundle theo session)."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, lo: int, hi: int, prefix: str = "s") -> str:
    for i in range(10000):
        sid = f"{prefix}-{i}"
        if lo <= router.bucket(sid) < hi:
            return sid
    raise RuntimeError(f"Không tìm thấy session trong khoảng [{lo}, {hi})")


def test_sticky_cohort_does_not_flip_when_percent_ramps():
    """Session đã gán stable ở 5% KHÔNG được đổi sang canary khi tăng lên 25% -> 50%."""
    router = StickyRouter(salt="test-ramp")
    router.set_percent(5)

    # Tìm session có bucket trong [5, 25): ở 5% phải là stable, nhưng nếu bốc thăm lại ở 25% sẽ lật sang canary.
    sid_mid = _find_session_in_range(router, 5, 25, prefix="mid")
    sid_low = _find_session_in_range(router, 0, 5, prefix="low")

    assert router.assign(sid_mid) == "stable"
    assert router.assign(sid_low) == "canary"

    router.set_percent(25)
    assert router.assign(sid_mid) == "stable"
    assert router.assign(sid_low) == "canary"

    router.set_percent(50)
    assert router.assign(sid_mid) == "stable"
    assert router.assign(sid_low) == "canary"


def test_new_sessions_follow_updated_percent():
    """Session mới mở sau khi tăng tỉ lệ lên 50% sẽ đi vào canary nếu bucket < 50."""
    router = StickyRouter(salt="test-new")
    router.set_percent(50)
    sid_new = _find_session_in_range(router, 10, 45, prefix="new")
    assert router.assign(sid_new) == "canary"


def test_abort_routes_new_to_stable_and_returns_sorted_canary_list():
    """Khi abort: canary_percent = 0, session mới về stable, trả về danh sách canary tăng dần để drain."""
    router = StickyRouter(salt="test-abort")
    router.set_percent(50)

    c1 = _find_session_in_range(router, 0, 20, prefix="z-canary")
    c2 = _find_session_in_range(router, 20, 45, prefix="a-canary")
    s1 = _find_session_in_range(router, 55, 95, prefix="stable")

    assert router.assign(c1) == "canary"
    assert router.assign(c2) == "canary"
    assert router.assign(s1) == "stable"

    to_drain = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted([c1, c2])

    # Session đang mở vẫn giữ cohort cũ trong lúc drain
    assert router.assign(c1) == "canary"
    assert router.assign(c2) == "canary"

    # Session mới (kể cả bucket rất nhỏ) phải đi vào stable sau abort
    fresh = _find_session_in_range(router, 0, 5, prefix="after-abort")
    assert router.assign(fresh) == "stable"


def test_end_session_releases_assignment():
    """Đóng session xong mở lại sẽ được gán theo tỉ lệ hiện tại."""
    router = StickyRouter(salt="test-end")
    router.set_percent(5)
    sid = _find_session_in_range(router, 10, 30, prefix="reopen")

    assert router.assign(sid) == "stable"
    router.set_percent(50)
    assert router.assign(sid) == "stable"  # đang mở -> vẫn sticky

    router.end_session(sid)
    assert router.assign(sid) == "canary"  # đã đóng -> gán lại theo 50%
