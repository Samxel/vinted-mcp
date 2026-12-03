<h1 align="center">vinted-mcp</h1>

<p align="center"><sub>Aus derselben Reihe: <a href="https://github.com/Samxel/willhaben-mcp">willhaben-mcp</a> · <a href="https://github.com/Samxel/geizhals-mcp">geizhals-mcp</a> · <a href="https://github.com/Samxel/kleinanzeigen-mcp">kleinanzeigen-mcp</a></sub></p>

Ein MCP-Server, mit dem eine KI in allen 23 Länderversionen von
[Vinted](https://www.vinted.com) suchen und Artikel samt Verkäufer im Detail
abrufen kann. Er nutzt dieselbe anonyme Schnittstelle wie die Vinted-Website
und gibt der KI nur die Felder zurück, auf die es ankommt. Konto, Cookies oder
Proxy braucht es nicht.

<p align="center">
  <a href="#highlights">Highlights</a> ·
  <a href="#was-du-fragen-kannst">Beispiele</a> ·
  <a href="#einrichtung">Einrichtung</a> ·
  <a href="#in-claude-und-andere-mcp-clients-einbinden">In Claude einbinden</a> ·
  <a href="#tools">Tools</a> ·
  <a href="#haftungsausschluss">Haftungsausschluss</a> ·
  <a href="#lizenz">Lizenz</a>
</p>

<p align="center"><sub><a href="README.md">English version</a></sub></p>

## Highlights

- **Fotos selbst ansehen**  
  Lädt die Artikelfotos und übergibt sie als echte Bilder, damit eine KI mit
  Bildverständnis Zustand, Gebrauchsspuren und Passform selbst beurteilen kann,
  statt nur der Beschreibung zu glauben. Standardmäßig klein, auf Wunsch scharf
  genug für ein Pflegeetikett.

- **Vinteds eigene Filter**  
  Kategorie, Marke, Größe, Zustand, Farbe, Muster, Material und Preis, dazu
  Filter, die Vinted selbst nicht hat: Treffer nur im Titel und Wörter
  ausschließen.

- **Was es wirklich kostet**  
  Die Artikeldetails zeigen neben dem Preis auch Käuferschutz und günstigsten
  Versand, damit sich Angebote fair mit anderen Marktplätzen vergleichen lassen.

- **Jedes Vinted-Land**  
  Die KI wählt die Vinted-Seite deines Landes (vinted.at, .de, .fr, .co.uk,
  ...), damit Preise, Währung und Versand zu deinem Wohnort passen.

## Was du fragen kannst

- „Such mir Levi's 501 in W32, sehr guter Zustand, unter 30 €, und zeig mir
  die Fotos vom besten Angebot.“
- „Ist diese Jacke 60 € wert? Vergleich sie mit ähnlichen und prüf den
  Verkäufer.“
- „Welcher dieser fünf Artikel ist inklusive Versand am günstigsten?“

## Einrichtung

Zwei Wege, beide ohne Hintergrunddienst: der Client startet den Server, wenn
er ihn braucht.

**Mit [uv](https://docs.astral.sh/uv/), ohne Klonen.** Ein Befehl startet
die aktuelle Version direkt von GitHub:

```bash
uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

**Aus einem Klon.** Braucht Python 3.10+.

```bash
git clone https://github.com/Samxel/vinted-mcp
cd vinted-mcp
pip install -r requirements.txt
python main.py --stdio
```

`uv run main.py --stdio` geht auch ohne `pip install`, weil `main.py` seine
Abhängigkeiten selbst angibt.

## In Claude (und andere MCP-Clients) einbinden

### Claude Code

```bash
claude mcp add vinted -- uvx --from git+https://github.com/Samxel/vinted-mcp vinted-mcp --stdio
```

Aus einem Klon stattdessen auf `main.py` zeigen:

```bash
claude mcp add vinted -- python /pfad/zu/vinted-mcp/main.py --stdio
```

Mit `--scope user` steht er in jedem Projekt zur Verfügung, nicht nur im
aktuellen.

### Claude Desktop

**Einstellungen > Entwickler > Konfiguration bearbeiten** öffnen, den Eintrag
`vinted` in `claude_desktop_config.json` ergänzen und Claude Desktop neu
starten:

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

Aus einem Klon: `"command": "python"` und `"args":
["C:\\pfad\\zu\\vinted-mcp\\main.py", "--stdio"]`.

Alle Tools sind als rein lesend markiert. Clients, die das beachten, fragen
deshalb nicht vor jedem Aufruf nach.

### Cursor, Codex, VS Code und andere Clients mit JSON-Konfiguration

Derselbe Eintrag wie bei Claude Desktop, in der MCP-Konfiguration des
Clients. Clients, die sich per URL verbinden, bekommen `"type": "http"` und
`"url": "http://127.0.0.1:8020/mcp"`; den Server dafür ohne `--stdio` starten
(`python main.py`).

## Tools

Die Tools rufst du nicht selbst auf: du fragst ganz normal, und die KI wählt
Tools, Filter und die Vinted-Seite deines Landes. Unterstützt werden alle
Vinted-Länder, von vinted.at und vinted.de bis vinted.co.uk, vinted.pl und
vinted.com; Preise kommen in der Währung der jeweiligen Seite.

<details>
<summary><h3>Suche</h3></summary>

**`search_vinted`**

Sucht nach Stichwort, Kategorie (ID oder Name wie `"Men > Jeans"`), Marke,
Größe, Zustand, Farbe, Muster, Material und Preis (in der Währung der Seite),
sortiert nach Relevanz, Neuheit oder Preis. Treffer zeigen den Preis samt
Käuferschutz; den Versand liefert `get_item_detail`.

Zusätzlich zu Vinteds Filtern:
- `title_only`: jedes Stichwort muss im Titel stehen, damit eine Suche nach
  „PS5“ keine Spiele und Controller liefert, die die Konsole nur erwähnen
- `exclude`: Titel mit einem dieser Wörter fallen weg, z. B. `["pro", "max"]`
- `hide_promoted`: bezahlte Platzierungen ausblenden

Bis zu 50 Treffer pro Aufruf, weiterblättern mit `offset`. Vinted selbst
beendet jede Suche beim 960. Treffer.

**`list_categories`**, **`search_brands`**, **`list_filter_values`**

Liefern die Kategorie-, Marken-, Größen- und Material-IDs für die Suche.
Kategorienamen sind auf allen Seiten englisch.

</details>

<details>
<summary><h3>Artikel und Verkäufer</h3></summary>

**`get_item_detail`**

Ein Artikel komplett: Beschreibung, Attribute, Kategorie, Zustand, verkauft
oder reserviert, die Bewertung des Verkäufers und die Kosten: Preis,
Käuferschutz, Gesamtpreis und der günstigste Versand, der noch dazukommt. Bis
zu 10 Artikel auf einmal, zum Vergleichen.

**`get_item_images`**

Die Fotos als echte Bilder. `low` (310×430) reicht, um den Zustand zu
beurteilen, `high` (600×800) liest Etiketten und Kleingedrucktes.

**`get_seller`**

Das öffentliche Profil: Bewertung, Rezensionen, Artikel im Angebot, Standort,
zuletzt online, Urlaubsmodus und Verifizierung.

</details>

## Haftungsausschluss

Dies ist ein unabhängiges, inoffizielles Projekt. Es steht in keiner
Verbindung zu Vinted UAB oder verbundenen Unternehmen und wird von diesen
weder unterstützt, gesponsert noch genehmigt. „Vinted“ sowie zugehörige Namen
und Logos sind Marken ihrer jeweiligen Inhaber und werden hier nur verwendet,
um zu beschreiben, womit die Software arbeitet.

Die Software liest öffentlich zugängliche Seiten und Schnittstellen der
Vinted-Websites, also dieselben, die ein Browser ohne Konto lädt. Diese
Schnittstellen sind nicht dokumentiert und können sich jederzeit ändern oder
wegfallen. Die Software meldet sich nicht an, umgeht keine
Zugangsbeschränkungen und kauft, verkauft oder schreibt nichts auf Vinted.

Sie ist für die private, nicht kommerzielle Nutzung gedacht, etwa um selbst
einen Artikel zu finden. Für die Nutzung bist allein du verantwortlich,
insbesondere für die Einhaltung der Nutzungsbedingungen von Vinted, des
geltenden Datenschutzrechts (etwa der DSGVO) und aller sonstigen für dich
geltenden Gesetze. Nutze sie nicht, um Angebote oder personenbezogene Daten
anderer Nutzer in großem Umfang zu sammeln, zu speichern oder zu
veröffentlichen, und halte die Zahl der Anfragen auf dem Niveau eines
Menschen, der die Seite durchstöbert.

Preise, Verfügbarkeit und andere Daten werden so weitergegeben, wie Vinted
sie liefert, und können veraltet oder falsch sein. Nichts, was die Software
zurückgibt, ist eine Empfehlung, etwas zu kaufen oder zu verkaufen.

Wenn du Vinted oder einen anderen Rechteinhaber vertrittst und Bedenken zu
diesem Repository hast, eröffne bitte ein Issue. Es wird zeitnah bearbeitet.

## Lizenz

[`MIT LICENSE`](LICENSE). Die Software wird ohne jede Gewährleistung
bereitgestellt („as is“); soweit gesetzlich zulässig, haften die Autoren nicht
für Schäden, die aus ihrer Nutzung entstehen.

<p align="center"><sub><a href="README.md">English version</a></sub></p>
