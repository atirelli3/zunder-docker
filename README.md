# Docker

overview: containers, compose projects, images

Part of the [zunder](https://github.com/atirelli3/zunder) launcher plugin set used by [archx](https://github.com/atirelli3/archx) — see it listed in [zunder-plugins](https://github.com/atirelli3/zunder-plugins). Vendored into archx by commit + sha256 pin in `tools/vendor/zunder-plugins.txt`.

## Commands

- `docker [filter]` — overview: containers, compose projects, images
- `docker container [filter]` — Manage Containers: start/stop/restart/remove, Inspect, View Logs, Open Shell
- `docker project [filter]` — Manage Compose Projects: Show Containers, Start/Stop All
- `docker image [filter]` — Manage Images: Inspect, Remove, Create Container
- `docker create <image-id> [name: x] [port: h:c,...] [volume: h:c,...] [env: K=V,...]` — Create Container

## Demo

![Docker demo](demo.gif)

## Requirements

Needs the [zunder](https://github.com/atirelli3/zunder) launcher itself. See the plugin's own source for any further runtime dependency.
