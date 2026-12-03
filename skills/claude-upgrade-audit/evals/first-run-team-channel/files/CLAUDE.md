# trailmap-api

Go 1.23 service that serves hiking trail tiles.

- Build: `make build`; test: `make test`; run locally: `make run` (needs `docker compose up db`)
- Handlers in `internal/http/`, tile rendering in `internal/tiles/`.
- Never change the tile URL scheme `/v1/tiles/{z}/{x}/{y}.pbf`: mobile clients cache it.
- Always respond in English. Keep explanations short.
