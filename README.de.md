<h1 align="center">vinted-mcp</h1>

<p align="center"><sub>Aus derselben Reihe: <a href="https://github.com/Samxel/willhaben-mcp">willhaben-mcp</a> · <a href="https://github.com/Samxel/geizhals-mcp">geizhals-mcp</a> · <a href="https://github.com/Samxel/kleinanzeigen-mcp">kleinanzeigen-mcp</a></sub></p>

Ein MCP-Server, mit dem eine KI auf [Vinted](https://www.vinted.at) (vinted.at
und vinted.de) suchen und Artikel samt Verkäufer im Detail abrufen kann. Er
nutzt dieselbe anonyme Schnittstelle wie die Vinted-Website, braucht kein Konto
und gibt der KI nur die Felder zurück, auf die es ankommt.

<p align="center"><sub><a href="README.md">English version</a></sub></p>

## Highlights

- **Fotos ansehen**  
  Lädt die Artikelfotos und übergibt sie als echte Bilder, damit eine KI mit
  Bildverständnis Zustand, Gebrauchsspuren und Passform selbst beurteilen
  kann. Standardmäßig klein, auf Wunsch scharf genug für ein Pflegeetikett.

- **Vinteds eigene Filter**  
  Kategorie, Marke, Größe, Zustand, Farbe, Muster, Material und Preis mit
  Vinteds eigenen IDs, dazu Filter, die Vinted nicht hat: Treffer nur im Titel
  und Wörter ausschließen.

- **Was es wirklich kostet**  
  Jeder Artikel kommt mit Käuferschutz-Gebühr, günstigster Versandoption und
  Gesamtpreis, damit Preise mit anderen Marktplätzen vergleichbar sind.

## Einrichtung

**Mit [uv](https://docs.astral.sh/uv/), ohne Klonen:**

```bash
uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

**Aus einem Klon** (Python 3.10+):

```bash
git clone https://github.com/Samxel/vinted-mcp
cd vinted-mcp
pip install -r requirements.txt
python main.py --stdio
```

### Claude Code

```bash
claude mcp add vinted -- uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

### Claude Desktop und andere JSON-Clients

In **Einstellungen > Entwickler > Konfiguration bearbeiten** in
`claude_desktop_config.json` eintragen und Claude Desktop neu starten:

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

Ohne `--stdio` startet der Server über HTTP auf `http://127.0.0.1:8020/mcp`.

## Tools

Alle Tools nehmen `site`: `"at"` (vinted.at, Standard) oder `"de"`.

- **`search_vinted`**: Suche mit Kategorie (ID oder Name, auch `"Herren >
  Jeans"`), Marke, Größe, Material, Zustand, Farbe, Muster, Preis, Sortierung,
  dazu `title_only`, `exclude` und `hide_promoted`. Bis zu 50 Treffer pro
  Aufruf; Vinted liefert höchstens 960 Treffer pro Suche.
- **`get_item_detail`**: ein Artikel komplett, mit Beschreibung, Attributen,
  Käuferschutz, Versand ab, Gesamtpreis und Status. Bis zu 10 IDs auf einmal.
- **`get_item_images`**: die Fotos als Bilder, `low` (310×430) oder `high`
  (600×800).
- **`get_seller`**: öffentliches Profil mit Bewertung, Standort und zuletzt
  online.
- **`list_categories`**, **`search_brands`**, **`list_filter_values`**: IDs
  für die Suche nachschlagen. Der Kategoriebaum ist deutsch.

## Hinweis

Unabhängiges, inoffizielles Projekt ohne Verbindung zu Vinted. Es nutzt eine
inoffizielle Schnittstelle der Vinted-Website, die sich jederzeit ändern kann.
Halte dich an Vinteds Nutzungsbedingungen, belaste die Server nicht und sammle
keine personenbezogenen Daten.

## Lizenz

[`MIT LICENSE`](LICENSE). Ohne Gewähr.
