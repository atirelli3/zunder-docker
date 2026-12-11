# docker entry: `docker --act <verb> <args>` / `--selftest` / plain `show`.
import json, sys, syslog, traceback

import core as C
import ui


def show(build, raw):
    try: rows = build(raw)
    except Exception as e:
        syslog.syslog(C.text(traceback.format_exc())[:2000])
        rows = [ui.err_row(f"{type(e).__name__}: {e}")]
    for row in rows: print(json.dumps(row, ensure_ascii=False))
def main(argv, build):
    if argv == ["--selftest"]:
        if not sys.stdout.isatty(): sys.exit("docker: --selftest needs a terminal")
        import selftest
        selftest.run()
    elif len(argv) >= 1 and argv[0] == "--act":
        import verbs
        verbs.run(argv[1:])
    else: show(build, argv[0] if argv else "")
