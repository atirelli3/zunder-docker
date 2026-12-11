# docker images selftest: title_of/human_size/dedup, fetch_all, the list + Inspect detail, and the `docker create`
# free-text wizard's parsing/validation.
import images as I
from selftest_fx import IMAGE, eq, fake_run, handler_for


def t_title_of_joins_reptags_falls_back_to_id():
    eq(I.title_of(IMAGE), "searxng/searxng:latest")
    eq(I.title_of({"RepoTags": [], "RepoDigests": [], "Id": "sha256:abc"}), "abc", "no tag, no digest: falls back to the raw id")
    eq(I.title_of({"RepoTags": ["a:1", "a:2"], "Id": "sha256:x"}), "a:1 a:2", "multiple tags join with a space, like Raycast's imageTitle")


def t_human_size():
    eq(I.human_size(0), "0 B")
    eq(I.human_size(264819668), "252.55 MB")
    eq(I.human_size("not a number"), "")


def t_dedup_preserves_order():
    eq(I.dedup(["a", "b", "a", "c", "b"]), ["a", "b", "c"])


def t_fetch_all_dedupes_multi_tag_images():
    # `docker images -q` lists the same id twice when an image has two tags; fetch_all must inspect it only once
    with fake_run(handler_for(images_list=[IMAGE, IMAGE])) as (fk, _):
        images, err = I.fetch_all()
    eq(err, "")
    eq(len(images), 1)
    calls = [c for c in fk.calls if c[1:3] == ("image", "inspect")]
    eq(len(calls), 1)


def t_view_lists_and_filters():
    with fake_run(handler_for(images_list=[IMAGE])):
        rows = I.view("")
    eq((rows[0]["title"], rows[0]["hint"]), ("searxng/searxng:latest", "252.55 MB"))
    with fake_run(handler_for(images_list=[IMAGE])):
        eq(I.view("searxng")[0]["title"], "searxng/searxng:latest")
        eq(I.view("zzz")[0]["title"], 'No image matches "zzz"')


def t_detail_shows_facts_and_actions():
    with fake_run(handler_for(images_list=[IMAGE])):
        rows = I.detail("85b212359139")
    header = rows[0]
    eq([a["title"] for a in header["actions"]], ["Create Container", "Remove Image"])
    facts = {r["title"]: r["hint"] for r in rows[1:]}
    eq(facts.get("ID"), "85b212359139")
    eq(facts.get("Size"), "252.55 MB")
    eq(facts.get("OS"), "linux")


def t_detail_not_found():
    with fake_run(handler_for(images_list=[])):
        eq(I.detail("ffffffffffff")[0]["title"], "Image not found")


def t_create_view_needs_an_image():
    with fake_run(handler_for()):
        rows = I.create_view("")
    assert rows[0]["title"].startswith("docker create"), rows[0]["title"]


def t_create_view_unknown_image():
    with fake_run(handler_for(images_list=[])):
        eq(I.create_view("85b212359139")[0]["title"], "Image not found")


def t_create_view_parses_fields_and_previews_defaults():
    with fake_run(handler_for(images_list=[IMAGE])):
        rows = I.create_view("85b212359139 name: my-searxng port: 9999:8080 volume: /h:/c env: K=V")
    eq(rows[0]["title"], "Create container from searxng/searxng:latest as my-searxng")
    eq(rows[0]["subtitle"], "name: my-searxng, port: 9999:8080, volume: /h:/c, env: K=V")
    with fake_run(handler_for(images_list=[IMAGE])):
        rows = I.create_view("85b212359139")
    eq(rows[0]["subtitle"], "default ports: 8080/tcp", "a blank port: previews the image's own exposed ports")


def t_create_view_rejects_a_bad_name():
    with fake_run(handler_for(images_list=[IMAGE])):
        rows = I.create_view("85b212359139 name: not a name")
    eq(rows[0]["title"], "Bad container name")
