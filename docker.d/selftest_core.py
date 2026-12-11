# docker core selftest: text cleaning, short id / id-prefix detection, and the act/act_entry/reopen command strings.
import core as C
from selftest_fx import eq


def t_short_and_looks_like_id():
    eq(C.short("sha256:" + "a" * 64), "a" * 12)
    eq(C.short("dd9864ddbdc9308f6b94"), "dd9864ddbdc9")
    assert C.looks_like_id("dd9864ddbdc9") and C.looks_like_id("DD9864DDBDC9")
    assert not C.looks_like_id("dd9864ddbdc") and not C.looks_like_id("searxng") and not C.looks_like_id("")


def t_text_strips_control_characters():
    eq(C.text("ok\x07bell"), "ok bell")
    eq(C.text("  spaced  "), "spaced")


def t_act_and_act_entry_build_the_reopen_suffix():
    a = C.act("container-stop", "abc123", "name", then="docker container ")
    assert a["run"].startswith(C.me("--act", "container-stop", "abc123", "name"))
    assert a["run"].rstrip("'").endswith("docker container ")
    no_reopen = C.act("project-start", "x")
    eq(no_reopen["run"], C.me("--act", "project-start", "x"), "then=None means no reopen suffix at all")
    e = C.act_entry("Stop Container", C.G_STOP, "container-stop", "abc123", "name", then="docker container ")
    eq((e["title"], e["glyph"]), ("Stop Container", C.G_STOP))
    assert "run" in e
