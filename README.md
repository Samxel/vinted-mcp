<h1 align="center">vinted-mcp</h1>

<p align="center"><sub>From the same series: <a href="https://github.com/Samxel/willhaben-mcp">willhaben-mcp</a> · <a href="https://github.com/Samxel/geizhals-mcp">geizhals-mcp</a> · <a href="https://github.com/Samxel/kleinanzeigen-mcp">kleinanzeigen-mcp</a></sub></p>

An MCP server that lets an AI search [Vinted](https://www.vinted.com/) and
pull the full details of items and sellers. No account, cookies or proxy
needed.

<p align="center">
  <a href="#highlights">Highlights</a> ·
  <a href="#what-you-can-ask">Examples</a> ·
  <a href="#setup">Setup</a> ·
  <a href="#add-it-to-claude-and-other-mcp-clients">Add to Claude</a> ·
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
  An item's details show the buyer protection fee and the cheapest shipping
  next to the price, so it compares fairly with other marketplaces.

- **Every Vinted country**  
  The AI picks the Vinted site of your country (vinted.at, .de, .fr, .co.uk,
  ...), so prices, currency and shipping fit where you live.

## What you can ask

- "Find me Levi's 501 in W32, very good condition, under 30 €, and show me the
  photos of the best one."
- "Is this jacket worth 60 €? Compare it with similar ones and check the seller."
- "Which of these five items is cheapest including shipping?"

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
"http://127.0.0.1:8020/mcp"`, with the server started without `--stdio`
(`python main.py`).

## Tools

You don't call these yourself: ask in plain words and the AI picks the tools,
the filters and your country's Vinted site. Supported are all Vinted
countries, from vinted.at and vinted.de to vinted.co.uk, vinted.pl and
vinted.com; prices come in that site's currency.

<details>
<summary><h3>Search</h3></summary>

**`search_vinted`**

Search items by keyword, category (id or name like `"Men > Jeans"`), brand,
size, condition, colour, pattern, material, price (in the site's currency)
and the category's own filters such as platform, model or storage, sorted by relevance, newest or price. Hits carry the price with
the buyer protection fee; shipping comes from `get_item_detail`.

On top of Vinted's filters:
- `title_only`: every keyword word must be in the title, so a "PS5" search
  doesn't drag in games and controllers that only mention it
- `exclude`: drop titles with any of these words, e.g. `["pro", "max"]`
- `hide_promoted`: drop paid placements

Up to 50 hits per call, paged on with `offset`. Vinted itself stops every
search at the 960th hit.

**`list_categories`**, **`search_brands`**, **`list_filter_values`**

Look up the ids for the search: categories, brands, sizes, and the values of a category's own filters.

</details>

<details>
<summary><h3>Items and sellers</h3></summary>

**`get_item_detail`**

One item in full: description, attributes, category, condition, sold or
reserved, the seller's rating, and the cost: price, buyer protection fee, the
total, and the cheapest shipping on top. Up to 10 items at once for comparing.

**`get_item_images`**

The photos as real images, 10 per call, `offset` pages through the rest. `low` (310×430) gives a first look; `high`
(600×800, the largest Vinted keeps) shows cracks, scratches and stains and
reads labels and small print.

**`get_seller`**

The seller's public profile: rating, reviews, items for sale, location, last
seen, holiday mode and verification.

</details>

## Disclaimer

This is an independent, unofficial project, not affiliated with or endorsed
by Vinted. "Vinted" is a trademark of its owner and is used here only to
describe what the software works with.

It reads only publicly accessible Vinted pages, without logging in or getting
around any access control, and those interfaces can change at any time. It is
meant for personal, non-commercial use. You are responsible for using it in
line with Vinted's Terms of Service and applicable law, including data
protection law: don't collect or republish listings or personal data at
scale, and keep the request rate to that of a person browsing. Data is passed
on as Vinted provides it and may be outdated or wrong.

## License

[`MIT LICENSE`](LICENSE). The software is provided "as is", without warranty
of any kind, and the authors are not liable for any damages arising from its
use, to the extent permitted by law.

<p align="center"><sub><a href="README.de.md">Diese Anleitung auf Deutsch</a></sub></p>
