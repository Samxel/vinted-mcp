<h1 align="center">vinted-mcp</h1>

<p align="center"><sub>Aus derselben Reihe: <a href="https://github.com/Samxel/willhaben-mcp">willhaben-mcp</a> · <a href="https://github.com/Samxel/geizhals-mcp">geizhals-mcp</a> · <a href="https://github.com/Samxel/kleinanzeigen-mcp">kleinanzeigen-mcp</a></sub></p>

Ein MCP-Server, mit dem eine KI auf [Vinted](https://www.vinted.com/) suchen
und Artikel samt Verkäufer im Detail abrufen kann. Du brauchst weder Konto noch
Cookies oder Proxy.

<p align="center">
  <a href="#highlights">Highlights</a> ·
  <a href="#was-du-fragen-kannst">Beispiele</a> ·
  <a href="#einrichtung">Einrichtung</a> ·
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
  Filter, die Vinted selbst nicht hat: nur im Titel suchen und Wörter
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

### 1. uv installieren

[uv](https://docs.astral.sh/uv/getting-started/installation/) lädt den Server
herunter und startet ihn, mehr brauchst du nicht. Öffne nach der Installation
ein neues Terminal.

Windows:

```powershell
winget install --id=astral-sh.uv -e
```

macOS / Linux:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Server im Client eintragen

Der Client startet den Server selbst, wenn er ihn braucht.

**Claude Code**

```bash
claude mcp add --scope user vinted -- uvx --from https://github.com/Samxel/vinted-mcp/archive/main.zip vinted-mcp --stdio
```

**Claude Desktop**

Öffne **Settings > Developer > Edit Config**, füg das ein, beende Claude
Desktop vollständig und starte es neu:

```json
{
  "mcpServers": {
    "vinted": {
      "command": "uvx",
      "args": ["--from", "https://github.com/Samxel/vinted-mcp/archive/main.zip", "vinted-mcp", "--stdio"]
    }
  }
}
```

Steht `mcpServers` schon in der Datei, ergänz nur den Eintrag `vinted`. Wird `uvx`
nicht gefunden, trag bei `command` den vollen Pfad ein (`which uvx` unter
macOS, `where.exe uvx` unter Windows).

**Codex**

```bash
codex mcp add vinted -- uvx --from https://github.com/Samxel/vinted-mcp/archive/main.zip vinted-mcp --stdio
```

**Cursor, VS Code und andere Clients**

Trag das JSON von oben in die MCP-Konfiguration des Clients ein. In der
`.vscode/mcp.json` von VS Code heißt der oberste Schlüssel `servers` statt
`mcpServers`.

### 3. Ausprobieren

Sag zum Beispiel: „Such mir Levi's 501 in W32 unter 30 €“. Alle Tools lesen
nur, du kannst sie also bedenkenlos immer erlauben.

### Andere Startmöglichkeiten

<details>
<summary>Aus einem Klon</summary>

```bash
git clone https://github.com/Samxel/vinted-mcp
```

Ersetz in Schritt 2 alles ab `uvx` durch:

```bash
uv run /pfad/zu/vinted-mcp/main.py --stdio
```

Im JSON sind das `"command": "uv"` und
`"args": ["run", "/pfad/zu/vinted-mcp/main.py", "--stdio"]`, auch unter Windows
mit normalen Schrägstrichen.

Ohne uv brauchst du Python 3.10+: Führ `pip install -r requirements.txt` im
geklonten Ordner aus und nimm `python` (unter macOS/Linux `python3`) statt
`uv run`.

</details>

<details>
<summary>Über HTTP, für claude.ai und die Mobil-Apps</summary>

Ohne `--stdio` lauscht der Server auf `http://127.0.0.1:8020/mcp`:

```bash
uv run /pfad/zu/vinted-mcp/main.py
```

Host, Port und Pfad stehen oben in `vinted/server.py`.

claude.ai und die Mobil-Apps erreichen deinen Rechner nicht direkt, dafür
brauchst du eine öffentliche HTTPS-URL, z. B. über cloudflared. Der Server
nimmt nur Anfragen an localhost an, der Tunnel muss also den Host-Header
umschreiben:

```bash
cloudflared tunnel --url http://127.0.0.1:8020 --http-host-header 127.0.0.1:8020
```

Trag die URL des Tunnels mit `/mcp` am Ende unter **Settings > Connectors > Add
custom connector** ein. Jeder, der die URL kennt, kann den Server nutzen, also
stell eine Authentifizierung davor.

</details>

## Tools

Die Tools rufst du nicht selbst auf: Du fragst ganz normal, und die KI wählt
Tools, Filter und die Vinted-Seite deines Landes. Unterstützt werden alle
Vinted-Länder, von vinted.at und vinted.de bis vinted.co.uk, vinted.pl und
vinted.com; Preise kommen in der Währung der jeweiligen Seite.

<details>
<summary><h3>Suche</h3></summary>

**`search_vinted`**

Sucht nach Stichwort, Kategorie (ID oder Name wie `"Men > Jeans"`), Marke,
Größe, Zustand, Farbe, Muster, Material, Preis (in der Währung der Seite) und
den eigenen Filtern der Kategorie wie Plattform, Modell oder Speicher, sortiert nach Relevanz, Neuheit oder Preis. Treffer zeigen den Preis samt
Käuferschutz; den Versand liefert `get_item_detail`.

Zusätzlich zu Vinteds Filtern:
- `title_only`: jedes Stichwort muss im Titel stehen, damit eine Suche nach
  „PS5“ keine Spiele und Controller liefert, die die Konsole nur erwähnen
- `exclude`: Titel mit einem dieser Wörter fallen weg, z. B. `["pro", "max"]`
- `hide_promoted`: bezahlte Platzierungen ausblenden

Bis zu 50 Treffer pro Aufruf, weiterblättern mit `offset`. Vinted selbst
beendet jede Suche beim 960. Treffer.

**`list_categories`**, **`search_brands`**, **`list_filter_values`**

Liefern die IDs für die Suche: Kategorien, Marken, Größen und die Werte der
eigenen Filter einer Kategorie.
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

Die Fotos als echte Bilder, bis zu 10 pro Aufruf, `offset` blättert weiter. `low` (310×430) für einen ersten Blick; `high`
(600×800, die größte Stufe, die Vinted speichert) zeigt Risse, Kratzer und Flecken und macht Etiketten und Kleingedrucktes lesbar.

**`get_seller`**

Das öffentliche Profil: Bewertung, Rezensionen, Artikel im Angebot, Standort,
zuletzt online, Urlaubsmodus und Verifizierung.

</details>

## Haftungsausschluss

Dies ist ein unabhängiges, inoffizielles Projekt ohne Verbindung zu Vinted
und nicht von Vinted unterstützt. „Vinted“ ist eine Marke ihres Inhabers und
wird hier nur genannt, um zu beschreiben, womit die Software arbeitet.

Sie liest nur öffentlich zugängliche Vinted-Seiten, ohne Anmeldung und ohne
Zugangsbeschränkungen zu umgehen; diese Schnittstellen können sich jederzeit
ändern. Gedacht ist sie für die private, nicht kommerzielle Nutzung. Für eine
Nutzung im Einklang mit Vinteds Nutzungsbedingungen und geltendem Recht,
einschließlich Datenschutzrecht, bist du selbst verantwortlich: Sammle oder
veröffentliche keine Angebote oder personenbezogenen Daten in großem Umfang und
stell nicht mehr Anfragen, als ein Mensch beim Stöbern stellen würde. Die Daten
werden so weitergegeben, wie Vinted sie liefert, und können veraltet oder
falsch sein.

## Lizenz

[`MIT LICENSE`](LICENSE). Die Software wird ohne jede Gewährleistung
bereitgestellt („as is“); soweit gesetzlich zulässig, haften die Autoren nicht
für Schäden, die aus ihrer Nutzung entstehen.

<p align="center"><sub><a href="README.md">English version</a></sub></p>
