<h1 align="center">vinted-mcp</h1>

<p align="center"><sub>From the same series: <a href="https://github.com/Samxel/willhaben-mcp">willhaben-mcp</a> · <a href="https://github.com/Samxel/geizhals-mcp">geizhals-mcp</a> · <a href="https://github.com/Samxel/kleinanzeigen-mcp">kleinanzeigen-mcp</a></sub></p>

An MCP server that lets an AI search [Vinted](https://www.vinted.at) (vinted.at
and vinted.de) and pull the full details of items and sellers. It uses the
same anonymous interface the Vinted website uses, needs no account, and returns
only the fields that matter to the AI.

<p align="center">
  <a href="#highlights">Highlights</a> ·
  <a href="#setup">Setup</a> ·
  <a href="#add-it-to-claude-and-other-mcp-clients">Add to Claude</a> ·
  <a href="#run-it-yourself">Run</a> ·
  <a href="#tools">Tools</a> ·
  <a href="#disclaimer">Disclaimer</a> ·
  <a href="#license">License</a>
</p>

<p align="center"><sub><a href="README.de.md">Diese Anleitung auf Deutsch</a></sub></p>

## Highlights

- **Visual item analysis**  
  Downloads the item photos and hands them over as real images, so a
  vision-capable AI can judge condition, wear and fit instead of trusting the
  description. Small by default, sharp enough to read a care label when asked.

- **Vinted's own filters**  
  Category, brand, size, condition, colour, pattern, material and price, with
  the same ids Vinted uses, plus filters Vinted lacks: title-only matching and
  excluding words.

- **What it really costs**  
  Every item comes with the buyer protection fee, the cheapest shipping option
  and the total, so prices are comparable with other marketplaces.

## Setup

Pick one of two ways. Neither needs anything running in the background: the
client starts the server when it needs it.

**With [uv](https://docs.astral.sh/uv/), no clone.** One command runs the
current version straight from GitHub:

```bash
uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

**From a clone.** Requires Python 3.10+.

```bash
git clone https://github.com/Samxel/vinted-mcp
cd vinted-mcp
pip install -r requirements.txt
python main.py --stdio
```

`uv run main.py --stdio` also works without the `pip install`: `main.py`
declares its own dependencies.

## Add it to Claude (and other MCP clients)

### Claude Code

```bash
claude mcp add vinted -- uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

From a clone, point it at `main.py` instead:

```bash
claude mcp add vinted -- python /path/to/vinted-mcp/main.py --stdio
```

Add `--scope user` to have it in every project instead of only the current one.

### Claude Desktop

Open **Settings > Developer > Edit Config**, add the `vinted` entry to
`claude_desktop_config.json` and restart Claude Desktop:

```json
{
  "mcpServers": {
    "vinted": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Samxel/vinted-mcp", "vinted-mcp", "--stdio"]
    }
  }
}
```

From a clone, use `"command": "python"` and `"args":
["C:\\path\\to\\vinted-mcp\\main.py", "--stdio"]`.

Every tool is marked read-only, so clients that honour that hint won't ask
before each call.

### Cursor, Codex, VS Code and other JSON-config clients

The same entry as for Claude Desktop, in the client's MCP config. Clients that
connect to a URL instead take `"type": "http"` and `"url":
"http://127.0.0.1:8020/mcp"`, with the server started as below.

## Run it yourself

Without `--stdio`, the server starts over streamable HTTP:

```bash
python main.py
```

```
Starting vinted-mcp server on http://127.0.0.1:8020/mcp
```

Host, port and path live at the top of `vinted/server.py`. Installed with pip
or uv, the `vinted-mcp` command and `python -m vinted` do the same.

## Tools

Every tool takes `site`: `"at"` (vinted.at, default) or `"de"` (vinted.de).
Results come as compact JSON, fields without a value are left out, and every
item carries its `url`.

**`search_vinted(keyword, ...)`**

Search items. Needs a `keyword`, a `category` or both.
- `category`: id or name. A name may give its ancestors, `"Herren > Jeans"`
  or `"Herren Jeans"`; an ambiguous one lists its candidates
- `brand` (ids from `search_brands`), `size` and `material` (ids from
  `list_filter_values`)
- `condition` (`new_with_tags`, `new`, `very_good`, `good`, `satisfactory`),
  `color`, `pattern`, `price_from` / `price_to`
- `sort_by`: `relevance`, `newest`, `price_asc`, `price_desc`
- `title_only`, `exclude` and `hide_promoted` are applied here, paging on until
  `rows` matches turn up or 288 items were scanned
- `rows` (up to 50), `offset`, `next_offset` / `has_more`. Vinted ends every
  search at its 960th hit; `capped` says when that happened

Hits carry price, total price with buyer protection, brand, size, condition,
favourites and the seller.

**`get_item_detail(item_id | ids)`**

One item in full: description, attributes, category path, `buyer_fee`,
`shipping_from`, `total_price`, sold/reserved status, seller rating and how
many photos it has. Pass up to 10 `ids` to compare several; they come back as
`{count, items, failed}`.

**`get_item_images(item_id, max_images=4, detail="low")`**

The photos as image content (at most 10). `detail="low"` (310×430) is enough
for condition and completeness; `detail="high"` (600×800) reads labels and
small print.

**`get_seller(seller_id | item_id)`**

Public profile: rating, review count, items for sale, location, last seen,
holiday mode, verification and followers.

**`list_categories(query, parent_id, limit=50)`**, **`search_brands(term,
category)`**, **`list_filter_values(filter, category)`**

Look up the ids the search takes. The category tree is in German; sizes and
materials depend on the category.

## Disclaimer

This is an independent, unofficial project and is not affiliated with, endorsed
by, or connected to Vinted. "Vinted" and all related trademarks belong to their
respective owners.

It uses an unofficial interface of the Vinted website, which can change or go
away at any time. You are responsible for how you use it: respect Vinted's
Terms of Service and applicable law, don't hammer their servers, and don't
collect personal data from listings.

## License

[`MIT LICENSE`](LICENSE). Provided "as is", without warranty.

<p align="center"><sub><a href="README.de.md">Diese Anleitung auf Deutsch</a></sub></p>
