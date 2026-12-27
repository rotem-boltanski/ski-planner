# Put the app on the internet

The goal: open the app on a phone from anywhere, over HTTPS, only for our group.

## What the server needs

- The code, and the map files that are not in git: `data/*_graph.json`, `data/*_runs.geojson`, `data/*_lifts.geojson`.
  Deploy from a folder that has them.
- A small disk for `ski.db` (profiles, trips and history). Without it everything is lost with every new version.
- `SKI_PASSWORD`: one password for the whole group, at least 12 characters. The server refuses to start without it.
- `ANTHROPIC_API_KEY` (optional): lets the app read notes with AI. Set a monthly spending limit in the Claude Console first.

Run one machine only: SQLite is one file on one disk.

## Cost (list prices, checked 2026-12-27, before tax)

| | Server, 512 MB | Disk, 1 GB | Together per month |
|---|---|---|---|
| [Fly.io](https://fly.io/docs/about/pricing/) | from $3.69 if it never stops, less when it sleeps | $0.15 | about $4 |
| [Render](https://render.com/pricing) | $7 | $0.25 | about $7.25 |

Fly.io prices differ by region, and Paris can cost a little more. Sleeping means the first visit takes a few seconds longer.

## Fly.io, step by step

Use your own computer and your own account. Never paste a password or key into a chat or into git.

1. Install [flyctl](https://fly.io/docs/flyctl/install/) and run `fly auth login`.
2. Choose a free name and put it in `fly.toml` (`app = "..."`), then `fly apps create that-name`.
3. Set the secrets. This way they do not stay in the terminal history (zsh):

   ```
   read -s "SKI_PASSWORD?Group password: " && printf 'SKI_PASSWORD=%s\n' "$SKI_PASSWORD" | fly secrets import; unset SKI_PASSWORD
   read -s "KEY?Claude key: " && printf 'ANTHROPIC_API_KEY=%s\n' "$KEY" | fly secrets import; unset KEY
   ```

4. `fly deploy --ha=false` (one machine, and it creates the disk).
5. Open `https://that-name.fly.dev/` and log in. On a phone: Share, then "Add to Home Screen".

Update later with `git pull && fly deploy --ha=false`.

## Good to know

- Everybody in the group sees all profiles and notes. Do not write anything private in the notes.
- To end every login, set a new `SKI_PASSWORD`.
- Fly.io keeps daily snapshots of the disk for a few days. For your own copy: `fly ssh sftp get /data/ski.db`.
- To stop paying: `fly apps destroy that-name`. This also deletes the disk, so copy `ski.db` first.
