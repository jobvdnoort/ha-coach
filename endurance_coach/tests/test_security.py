"""The security rating Home Assistant shows on the Info tab (1.2: 8, the highest)."""

import re

from test_config import ADDON, ROOT


def rating(addon: dict, has_profile: bool) -> int:
    """The same sum the Supervisor makes (supervisor/addons/utils.py: rating_security)."""
    r = 5
    if addon.get("apparmor") is False:
        r -= 1
    elif has_profile:
        r += 1
    if addon.get("ingress"):
        r += 2
    elif addon.get("auth_api"):
        r += 1
    if set(addon.get("privileged", [])) & {"NET_ADMIN", "SYS_ADMIN", "SYS_RAWIO", "SYS_PTRACE", "SYS_MODULE",
                                           "DAC_READ_SEARCH"}:
        r -= 1
    r -= {"manager": 1, "admin": 2}.get(addon.get("hassio_role", "default"), 0)
    if addon.get("host_network"):
        r -= 1
    if addon.get("host_pid"):
        r -= 2
    if addon.get("docker_api") or addon.get("full_access"):
        r = 1
    return max(min(8, r), 1)


def test_rating_is_8():
    assert rating(ADDON, (ROOT / "apparmor.txt").exists()) == 8


def test_profile_is_for_this_app():
    text = (ROOT / "apparmor.txt").read_text(encoding="utf-8")
    assert re.search(rf"^profile {ADDON['slug']} flags=\(", text, re.M)
    assert "/data/** rwk" in text
    assert not re.search(r"^\s*capability", text, re.M)  # no extra rights
