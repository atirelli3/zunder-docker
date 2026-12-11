# docker images: `docker image [filter]` list + inspect, 1:1 ported from Raycast's image.ts/image_list.tsx/
# image_detail.tsx, and `docker create <image-id> [...]` ported from create_container.tsx (a free-text wizard —
# zunder has no Form widget, same `key:` pattern as the github plugin's create.py).
import re
import core as C
import ui

KV = re.compile(r"(?i)(?:^|\s)(name|port|volume|env):")
NAME_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")
CREATE_USAGE = "docker create <image-id> [name: x] [port: host:container,...] [volume: host:container,...] [env: KEY=VALUE,...]"


def title_of(img): return " ".join(img.get("RepoTags") or img.get("RepoDigests") or [C.short(img.get("Id", ""))])
def human_size(n):
    try: n = float(n)
    except (TypeError, ValueError): return ""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB": return f"{int(n)} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024
def dedup(ids_):
    seen = set()
    return [i for i in ids_ if not (i in seen or seen.add(i))]


def fetch_all():
    ids_, err = C.ids_("images", "-q", "--no-trunc")
    if err: return None, err
    ids_ = dedup(ids_)
    if not ids_: return [], ""
    return C.inspect("image", ids_)


def row(img):
    sid = C.short(img.get("Id", ""))
    entries = [{"title": "Inspect", "glyph": C.G_INFO, "fill": f"docker image {sid} "},
               C.act_entry("Remove Image", C.G_TRASH, "image-remove", img["Id"], title_of(img), then="docker image "),
               {"title": "Create Container", "glyph": C.G_CREATE, "fill": f"docker create {sid} "}]
    return ui.R(title_of(img), "", {"fill": f"docker image {sid} "}, human_size(img.get("Size")), C.G_IMAGE, entries)
def view(filt):
    images, err = fetch_all()
    if err: return [ui.R("Docker is not answering", err, {"fill": "docker "}, "", C.G_DOCKER)]
    f = filt.lower()
    matched = [i for i in images if f in title_of(i).lower() or C.short(i.get("Id", "")).startswith(f)]
    if not matched: return [ui.R(f'No image matches "{filt}"' if filt else "No images", "", {"fill": "docker "}, "", C.G_DOCKER)]
    return [row(i) for i in sorted(matched, key=lambda i: title_of(i).lower())]


# ═══ `docker image <id>` (Inspect)
def detail(short_id):
    found, err = C.inspect("image", [short_id])
    if err or not found: return [ui.R("Image not found", err or short_id, {"fill": "docker image "}, "", C.G_DOCKER)]
    img = found[0]
    sid = C.short(img.get("Id", ""))
    cfg = img.get("Config") or {}
    entrypoint = cfg.get("Entrypoint")
    entrypoint = " ".join(entrypoint) if isinstance(entrypoint, list) else (entrypoint or "")
    header = ui.R(title_of(img), "", {"fill": f"docker create {sid} "}, "", C.G_IMAGE,
                  [{"title": "Create Container", "glyph": C.G_CREATE, "fill": f"docker create {sid} "},
                   C.act_entry("Remove Image", C.G_TRASH, "image-remove", img["Id"], title_of(img), then="docker image ")])
    info_rows = ui.info_page(C.G_INFO,
                             [("ID", sid), ("Size", human_size(img.get("Size"))), ("OS", img.get("Os", "")), ("Architecture", img.get("Architecture", ""))],
                             [("Command", " ".join(cfg.get("Cmd") or [])), ("Entrypoint", entrypoint)],
                             [("Env", "\n".join(cfg.get("Env") or []))],
                             preview=False, split=True)
    return [header] + info_rows


# ═══ `docker create <image-id> [name: x] [port: ...] [volume: ...] [env: ...]`
def split_kv(s):
    parts = KV.split(s)
    pos, kv = parts[0], {}
    for k, v in zip((k.lower() for k in parts[1::2]), parts[2::2]): kv[k] = v.strip()
    return pos.strip(), kv
def create_view(rest):
    short_id, _, flags = rest.strip().partition(" ")
    if not short_id: return [ui.R(CREATE_USAGE, "pick an image's Create Container action, or type its short id", {"fill": "docker image "}, "", C.G_CREATE)]
    found, err = C.inspect("image", [short_id])
    if err or not found: return [ui.R("Image not found", err or short_id, {"fill": "docker image "}, "", C.G_DOCKER)]
    img = found[0]
    _, kv = split_kv(flags)
    name, ports, volumes, envs = kv.get("name", "").strip(), kv.get("port", "").strip(), kv.get("volume", "").strip(), kv.get("env", "").strip()
    if name and not NAME_RE.fullmatch(name):
        return [ui.R("Bad container name", CREATE_USAGE, {"fill": f"docker create {short_id} "}, "", C.G_CREATE)]
    exposed = sorted((img.get("Config") or {}).get("ExposedPorts") or {})
    title = f"Create container from {title_of(img)}" + (f" as {name}" if name else "")
    sub = ", ".join(p for p in (f"name: {name}" if name else "", f"port: {ports}" if ports else (f"default ports: {', '.join(exposed)}" if exposed else ""),
                                 f"volume: {volumes}" if volumes else "", f"env: {envs}" if envs else "") if p)
    return [ui.R(title, sub, C.act("image-create", img["Id"], name, ports, volumes, envs, then="docker container "), "create", C.G_CREATE)]
