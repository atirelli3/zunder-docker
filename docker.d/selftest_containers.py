# docker containers selftest: cname/running/project_of, fetch_all, the filtered+sorted list, action ordering
# (1:1 against Raycast's own ActionPanel order), and the Inspect detail page.
import containers as K
from selftest_fx import IMAGE, SEARXNG_CONTAINER, STOPPED_CONTAINER, eq, fake_run, handler_for


def t_cname_running_project_of():
    eq(K.cname(SEARXNG_CONTAINER), "searxng")
    eq(K.cname(STOPPED_CONTAINER), "old-app")
    eq((K.running(SEARXNG_CONTAINER), K.running(STOPPED_CONTAINER)), (True, False))
    eq((K.project_of(SEARXNG_CONTAINER), K.project_of(STOPPED_CONTAINER)), ("searxng", ""))


def t_fetch_all_empty_when_no_containers():
    with fake_run(handler_for()):
        eq(K.fetch_all(), ([], ""))


def t_fetch_all_propagates_ps_error():
    with fake_run(handler_for(fail_ps=True)):
        containers, err = K.fetch_all()
    eq(containers, None)
    assert "Docker daemon" in err, err


def t_view_sorts_running_before_exited():
    with fake_run(handler_for(containers_list=[STOPPED_CONTAINER, SEARXNG_CONTAINER])):
        rows = K.view("")
    eq([r["title"] for r in rows], ["searxng", "old-app"])


def t_view_filters_by_name_image_and_compose_project():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER, STOPPED_CONTAINER])):
        eq([r["title"] for r in K.view("nginx")], ["old-app"], "matches by image")
        eq([r["title"] for r in K.view("searxng")], ["searxng"], "matches by name AND by compose project label")
        eq(K.view("zzz")[0]["title"], 'No container matches "zzz"')


def t_view_no_containers_at_all():
    with fake_run(handler_for()):
        eq(K.view("")[0]["title"], "No containers")


def t_running_row_shape_and_action_order():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        row = K.view("")[0]
    eq((row["title"], row["subtitle"], row["hint"]), ("searxng", "docker.io/searxng/searxng:latest", "running"))
    titles = [a["title"] for a in row["actions"]]
    eq(titles, ["Stop Container", "Restart Container", "Copy Container Id", "Inspect", "Stop and Remove Container", "View Logs", "Open Shell"])
    eq(row["action"], {"run": row["actions"][0]["run"]}, "Enter mirrors the first Ctrl+K action, same as Raycast's default")
    eq(next(a for a in row["actions"] if a["title"] == "Copy Container Id")["copy"], SEARXNG_CONTAINER["Id"])


def t_stopped_row_action_order():
    with fake_run(handler_for(containers_list=[STOPPED_CONTAINER])):
        row = K.view("")[0]
    titles = [a["title"] for a in row["actions"]]
    eq(titles, ["Start Container", "Inspect", "Remove Container", "View Logs"])


def t_detail_has_no_redundant_inspect_entry():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        rows = K.detail("dd9864ddbdc9")
    header = rows[0]
    assert "Inspect" not in [a["title"] for a in header["actions"]], "the detail page is already the inspect view"
    eq([a["title"] for a in header["actions"]], ["Stop Container", "Restart Container", "Copy Container Id", "Stop and Remove Container", "View Logs", "Open Shell"])


def t_detail_mutating_actions_reopen_the_same_detail_page():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        rows = K.detail("dd9864ddbdc9")
    stop = next(a for a in rows[0]["actions"] if a["title"] == "Stop Container")
    assert stop["run"].rstrip("'").endswith("docker container dd9864ddbdc9 "), stop["run"]
    remove = next(a for a in rows[0]["actions"] if a["title"] == "Stop and Remove Container")
    assert remove["run"].rstrip("'").endswith("docker container "), remove["run"]


def t_detail_shows_ports_and_env():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        rows = K.detail("dd9864ddbdc9")
    facts = {r["title"]: r["hint"] for r in rows[1:]}
    eq(facts.get("Port"), "8080/tcp")
    eq(facts.get("Host Port"), "8888")


def t_detail_not_found():
    with fake_run(handler_for(containers_list=[])):
        rows = K.detail("ffffffffffff")
    eq(rows[0]["title"], "Container not found")
