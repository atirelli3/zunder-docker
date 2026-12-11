# docker verbs selftest: every `docker --act verb` against a fake `docker`/`core.run_in_terminal`, and check()'s
# argument validation — an id must look like a real docker id, free text is bounded and printable.
import contextlib

import core as C
import verbs
from selftest_fx import IMAGE, SEARXNG_CONTAINER, STOPPED_CONTAINER, eq, fake_run, handler_for

CID = SEARXNG_CONTAINER["Id"]


@contextlib.contextmanager
def fake_terminal():
    calls = []
    keep = C.run_in_terminal
    C.run_in_terminal = lambda title, *argv: calls.append((title, argv))
    try: yield calls
    finally: C.run_in_terminal = keep


def t_check_rejects_bad_ids_and_unknown_verbs():
    assert not verbs.check("container-stop", ["not-an-id", "name"])
    assert not verbs.check("container-stop", [CID])
    assert not verbs.check("container-stop", [CID, "name", "extra"])
    assert not verbs.check("nope", [CID, "name"])
    assert verbs.check("container-stop", [CID, "name"])
    assert verbs.check("container-stop", [C.short(CID), "name"])


def t_check_rejects_a_hostile_container_name():
    assert not verbs.check("container-stop", [CID, "x" * 300])
    assert not verbs.check("container-stop", [CID, "a\nb"])


def t_project_name_is_bounded():
    assert verbs.check("project-start", ["searxng"])
    assert not verbs.check("project-start", ["", ])
    assert not verbs.check("project-start", ["a b"])
    assert not verbs.check("project-start", ["searxng", "extra"])


def t_image_create_validates_all_five_fields():
    good = [IMAGE["Id"], "my-app", "8080:80", "/h:/c", "K=V"]
    assert verbs.check("image-create", good)
    assert verbs.check("image-create", [IMAGE["Id"], "", "", "", ""]), "every field but the image id may be blank"
    assert not verbs.check("image-create", good[:4])
    assert not verbs.check("image-create", ["not-an-id"] + good[1:])
    assert not verbs.check("image-create", [IMAGE["Id"], "bad name", "", "", ""])


def t_container_lifecycle_calls_the_right_docker_subcommand():
    with fake_run(handler_for()) as (fk, notes):
        verbs.run(["container-start", CID, "searxng"])
        verbs.run(["container-stop", CID, "searxng"])
        verbs.run(["container-restart", CID, "searxng"])
        verbs.run(["container-remove", CID, "searxng"])
    eq([c[1:] for c in fk.calls], [("start", CID), ("stop", CID), ("restart", CID), ("rm", CID)])
    eq(notes, [])


def t_stop_and_remove_runs_both_and_stops_if_stop_fails():
    with fake_run(handler_for()) as (fk, notes):
        verbs.run(["container-stopremove", CID, "searxng"])
    eq([c[1:] for c in fk.calls], [("stop", CID), ("rm", CID)])
    with fake_run(lambda argv: C.Result(1, "", "already stopped") if argv[1] == "stop" else C.Result(0, "", "")) as (fk, notes):
        verbs.run(["container-stopremove", CID, "searxng"])
    eq(notes, ["Stop Failed|already stopped"], "a failed stop never reaches rm")


def t_failures_toast_the_stderr_first_line():
    with fake_run(lambda argv: C.Result(1, "", "container is already stopped\nignored")) as (fk, notes):
        verbs.run(["container-stop", CID, "searxng"])
    eq(notes, ["Stop Failed|container is already stopped"])


def t_project_start_stop_only_acts_on_the_half_that_needs_it():
    with fake_run(handler_for(containers_list=[SEARXNG_CONTAINER, STOPPED_CONTAINER])) as (fk, notes):
        verbs.run(["project-stop", "searxng"])
    stop_calls = [c for c in fk.calls if c[1] == "stop"]
    eq(stop_calls, [("docker", "stop", CID)], "only the running member of the project is stopped")
    with fake_run(handler_for(containers_list=[STOPPED_CONTAINER])) as (fk, notes):
        verbs.run(["project-start", "no-such-project"])
    eq([c for c in fk.calls if c[1] == "start"], [], "nothing to start when the project has no members")


def t_image_remove_and_create():
    with fake_run(handler_for()) as (fk, notes):
        verbs.run(["image-remove", IMAGE["Id"], "searxng/searxng:latest"])
    eq([c[1:] for c in fk.calls], [("rmi", IMAGE["Id"])])
    with fake_run(handler_for()) as (fk, notes):
        verbs.run(["image-create", IMAGE["Id"], "my-app", "9999:8080", "/h:/c", "K=V"])
    run_call = next(c for c in fk.calls if c[1] == "run")
    eq(run_call, ("docker", "run", "-d", "--name", "my-app", "-p", "9999:8080", "-v", "/h:/c", "-e", "K=V", IMAGE["Id"]))
    eq(notes, ["Container Created|The container was created successfully"])


def t_image_create_defaults_ports_from_the_image_itself():
    with fake_run(handler_for(images_list=[IMAGE])) as (fk, notes):
        verbs.run(["image-create", IMAGE["Id"], "", "", "", ""])
    run_call = next(c for c in fk.calls if c[1] == "run")
    eq(run_call, ("docker", "run", "-d", "-p", "8080:8080", IMAGE["Id"]), "a blank port: maps the image's own exposed port to itself, not the Raycast bug of a literal '8080/tcp' host port")


def t_logs_and_shell_open_a_terminal_not_a_blocking_call():
    with fake_terminal() as calls:
        verbs.run(["container-logs", CID, "searxng"])
        verbs.run(["container-shell", CID, "searxng"])
    eq(calls[0], (f"logs:searxng", (C.DOCKER, "logs", "-f", "--tail", "200", CID)))
    eq(calls[1], (f"shell:searxng", (C.DOCKER, "exec", "-it", CID, "sh", "-c", "exec bash 2>/dev/null || exec sh")))


def t_bad_actions_run_nothing():
    with fake_run(handler_for()) as (fk, notes):
        for args in ([], ["nope"], ["container-stop"], ["container-stop", "bad-id", "x"]): verbs.run(args)
    eq(fk.calls, [])
    assert all(n.startswith("Docker|bad action: ") for n in notes)


def t_a_bad_image_create_never_logs_the_env_field_raw():
    logged, keep = [], verbs.syslog.syslog
    verbs.syslog.syslog = logged.append
    try:
        with fake_run(handler_for()):
            verbs.run(["image-create", IMAGE["Id"], "bad name", "", "", "API_KEY=sk-super-secret"])
    finally: verbs.syslog.syslog = keep
    eq(len(logged), 1)
    assert "API_KEY" not in logged[0] and "sk-super-secret" not in logged[0], logged[0]
    assert "<redacted>" in logged[0], logged[0]
