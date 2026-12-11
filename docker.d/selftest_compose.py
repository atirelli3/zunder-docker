# docker compose selftest: grouping containers by their com.docker.compose.project label, the project row's
# running/stopped count and actions.
import compose
from selftest_fx import SEARXNG_CONTAINER, STOPPED_CONTAINER, eq, fake_run, handler_for


def t_group_only_counts_labeled_containers():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER, STOPPED_CONTAINER])):
        projects, err = compose.group()
    eq(err, "")
    eq(set(projects), {"searxng"}, "a container with no compose label is not a project")
    eq(len(projects["searxng"]), 1)


def t_view_subtitle_and_action():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        rows = compose.view("")
    eq((rows[0]["title"], rows[0]["subtitle"]), ("searxng", "1 Running, 0 Stopped"))
    eq(rows[0]["action"], {"fill": "docker container searxng "})
    eq([a["title"] for a in rows[0]["actions"]], ["Show Containers", "Start All Containers", "Stop All Containers"])


def t_view_no_match_and_none_at_all():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        eq(compose.view("zzz")[0]["title"], 'No project matches "zzz"')
    with fake_run(handler_for(containers_list=[STOPPED_CONTAINER])):
        eq(compose.view("")[0]["title"], "No Compose projects", "no container carries a compose label")


def t_view_propagates_docker_error():
    with fake_run(handler_for(fail_ps=True)):
        rows = compose.view("")
    eq(rows[0]["title"], "Docker is not answering")
