# docker router selftest: the bare overview, keyword dispatch, and the id-vs-filter disambiguation on
# `docker container <token>` / `docker image <token>`.
import router
from selftest_fx import IMAGE, SEARXNG_CONTAINER, eq, fake_run, handler_for


def t_bare_overview():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER], images_list=[IMAGE])):
        rows = router.build("")
    eq([r["title"] for r in rows], ["Docker", "Containers", "Compose Projects", "Images"])
    eq(rows[0]["subtitle"], "1 running of 1 containers · 1 images")


def t_bare_overview_when_docker_is_unreachable():
    with fake_run(handler_for(fail_ps=True)):
        rows = router.build("")
    eq(rows[0]["subtitle"], "docker is not answering")


def t_container_keyword_dispatches_to_list_or_detail():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        eq(router.build("container")[0]["title"], "searxng", "no token: the list")
        eq(router.build("container nginx")[0]["title"], 'No container matches "nginx"', "a non-id token: a filter")
        eq(router.build("container dd9864ddbdc9")[0]["title"], "searxng", "a 12-hex token: the detail page")


def t_image_keyword_dispatches_to_list_or_detail():
    with fake_run(handler_for(images_list=[IMAGE])):
        eq(router.build("image")[0]["title"], "searxng/searxng:latest")
        eq(router.build("image 85b212359139")[0]["title"], "searxng/searxng:latest")


def t_project_and_create_keywords():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER])):
        eq(router.build("project")[0]["title"], "searxng")
    with fake_run(handler_for(images_list=[IMAGE])):
        assert router.build("create 85b212359139")[0]["title"].startswith("Create container from")


def t_unknown_keyword():
    eq(router.build("zzz")[0]["title"], 'No docker command matches "zzz"')
