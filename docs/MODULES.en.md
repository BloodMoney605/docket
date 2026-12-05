[English](MODULES.en.md) · [Español](MODULES.md)

# Modules

All modules share the `run(ctx) -> ModuleResult` contract and are registered
with `@register_module`. The central search and the individual view use the same
registry.

| Module | Types | Status | Sources |
|---|---|---|---|
| `dns` | domain | Implemented | Cloudflare DoH, Google DoH |
| `rdap` | domain, IP | Implemented | rdap.org, IANA bootstrap |
| `subdomains` | domain | Implemented | crt.sh, DoH |
| `tls` | domain, URL | Implemented | validated direct TLS connection |
| `http` | domain, URL | Implemented | target URL, robots.txt, sitemap.xml |
| `wayback` | domain, URL | Implemented | Internet Archive |
| `ip_intel` | domain, IP | Implemented | ip-api, ipinfo, RDAP, Shodan InternetDB, DoH PTR |
| `email` | email | Implemented | DoH, Gravatar (avatar and profile) |
| `phone` | phone | Implemented | libphonenumber |
| `file_intel` | file | Implemented | local parser |
| `pcap_intel` | pcap | Implemented | local PCAP parser |
| `crypto` | crypto | Implemented (unstable) | Base58Check/Bech32/Ethereum validation |
| `darkweb` | text | Not usable | visible for reference only; no Tor, no .onion indexes, no network |
| `username` | username | Implemented | 48 sites with per-site rules (Instagram, Minecraft and Roblox via API) |
| `mentions` | username | Implemented | GitHub/GitLab/HN/Stack Overflow/Mastodon public APIs + per-network searches |
| `github` | username, repo | Implemented | public GitHub API |
| `toolbox` | text | Implemented | local + optional OUI/MAC API |
| `dorks` | domain, URL, email, username, repo, text | Implemented | search-engine links |
| `paises` | text | In development | directory of OSINT sources by country |

## DNS

A, AAAA, MX, NS, TXT, SOA, CNAME and CAA records. DoH query with Cloudflare →
Google fallback and TTL preservation. NXDOMAIN is a warning, not a failure. It
returns `partial` when one query fails and others respond.

## RDAP

Domains and IPs. Registrar, dates, statuses, nameservers, entities, abuse
contact, DNSSEC and network block. If `rdap.org` fails or returns HTML, it tries
the IANA bootstrap and the registry endpoint.

## Subdomains

Certificate Transparency (`crt.sh`), with CertSpotter and HackerTarget as
fallbacks, a dictionary of common names, A resolution over DoH, deduplication and
IP association. If one source fails, the others are used and the result is
marked partial. A `www.domain.com` or `www2.domain.com` target is enumerated as
`domain.com`; the normalization is reported and non-hostable emails/values from
crt.sh are filtered.

## Typosquatting and phishing

Generates up to 160 domain permutations (omission, repetition, transposition,
nearby keys, numeric homoglyphs, hyphens, prefixes/suffixes and TLD), resolves
them over DoH and, optionally, analyzes the public page. It detects password
forms, brand in the title, similar titles and form actions pointing to another
domain. It is defensive: it does not clone pages, create evil twins or submit
forms or credentials.

## TLS

Connects to the host/port with public-target validation and IP pinning. Returns
subject, issuer, validity, days left, SAN, TLS version, cipher, serial and
SHA-256 fingerprint. If the chain does not validate, it retries without
verification only to show the certificate and marks it as unverified.

## HTTP

Status, redirects, headers, cookies and flags, technologies, forms, robots.txt,
sitemap.xml and a 0–100 score. The score weights: HTTPS 10, HSTS 20, CSP 25,
X-Frame-Options 15, X-Content-Type-Options 15 and Referrer-Policy 15. The
response includes the breakdown for each control.

## Wayback

Availability plus CDX. Returns first/last capture, total, recent captures and
links to `web.archive.org`. If CDX fails but the availability API responds, the
result is partial.

## IP Intelligence

Geolocation and ASN/ISP (ip-api with ipinfo fallback), reverse DNS over DoH,
RDAP block and ports/hostnames/CVEs from Shodan InternetDB. It performs no active
scans. Private IPs are reported as having no public data.

## Host Intelligence

Consolidated per-host view: A/AAAA resolution, PTR, ASN/ISP, country, RDAP,
ports and CVEs published by Shodan InternetDB, CDN and HTTP posture
(HTTPS/headers). It does not scan ports; ports are passive Shodan data. The HTTP
query is a normal request to the site.

## Email

MX, SPF, DMARC, common or specified DKIM selectors, Gravatar, disposable
domains, typo suggestions and domain addresses. It does not send emails or check
mailboxes.

When the email has an avatar or public Gravatar profile, the card shows the
photo, display name, username, bio, location, job, company, verified accounts
and public links. If only the avatar exists, it is shown anyway.

The `security_score` (0–100, grades A–E) summarizes MX, SPF (with `-all`/`~all`),
DMARC (with `reject`/`quarantine`), DKIM and a non-disposable domain. The
per-control detail is returned in `security_checks`.

The card includes external links to Epieos, Have I Been Pwned, Google and Bing
so the user can check the email on those services. Docket does not query those
pages: it only opens the link in the browser. When opened, the email is sent to
the external site, which applies its own terms and limits.

If the avatar exists and Gravatar publishes a profile, the link opens
`profileUrl`; if there is no public profile, it opens the avatar. If there is no
avatar, no link is shown.

## Phone

Validates an international phone number and returns country, region, carrier,
timezone, line type and E.164/national/international formats using
libphonenumber. It does not identify the subscriber or query breaches. Use the
international `+` format; `00` prefixes are normalized too.

## File Intelligence

Analyzes a local file without executing it: real magic-byte type, MD5/SHA-1/
SHA-256, entropy, strings, IOCs, EXIF, PDF metadata, Office/ZIP, macros,
external links and PE headers/sections. Returns heuristic flags and risk.

**It is not antivirus software:** it does not disinfect, delete the original
file or guarantee malware detection. When a file is uploaded by drag and drop, a
temporary copy is stored under `DOCKET_DATA_DIR/uploads` for reading and removed
after analysis. The browser only receives escaped metadata/text and never
executes the file.

## PCAP Intelligence

Parses a local classic PCAP: packet counts, protocols, top sources/destinations/
ports, DNS queries, HTTP requests, TLS SNI and events. It does not reconstruct
full flows or replay traffic. PCAPng must be converted.

## Crypto Intelligence

Locally validates Bitcoin Base58Check/Bech32 and Ethereum addresses. Returns
format, network and checksum. It does not query balances, transactions,
ownership or sanctions lists.

**Unstable:** this module is experimental. Supported formats, validation details
and results may change between versions.

## Dark Web Search

The module appears in the dashboard and API so its state is explicit, but it is
**not usable**. It does not use Tor, query `.onion` indexes or make network
requests. The API rejects execution with `module_unavailable` and the automatic
planner excludes it. The MCP server exposes `darkweb_search` only to return that
same unavailable state.

## Web & Social Mentions

Searches public mentions of an alias in two layers. First it queries public
APIs that do not require login (GitHub, GitLab, Hacker News, Stack Overflow and
Mastodon) and returns only verifiable matches. Then it provides per-network
search links for LinkedIn, X, Instagram, Facebook, TikTok, Reddit, Telegram,
YouTube, Threads, Bluesky and Pinterest.

LinkedIn, X, Instagram, Facebook and TikTok block automated search without a
session; Docket does not bypass that wall, sign in or access private content.
Results are separated into profiles, mentions and assisted searches, with
source, confidence and link. The graph only includes real results, not search
links.

## Username

48 platforms with URL, category, check method and not-found rules. It
distinguishes `found`, `not_found` and `uncertain`. A single HTTP 200 is **not**
treated as proof of existence: a public API or positive profile marker is
required, otherwise it is marked uncertain. Anti-bot blocks (403/429), login
walls and SPAs remain uncertain with a link for manual verification.
**Evidence sources:** only `found` profiles are added; uncertain and not-found
profiles are not included as graph sources.

GitHub, GitLab, Codeforces, Docker Hub, Keybase, Mastodon, Hacker News, Codeberg,
DEV, Hugging Face, Vimeo, Instagram, Minecraft and Roblox are validated via API.
LinkedIn is attempted via public profile but usually remains uncertain due to
the anti-bot wall. Cafecito, OnlyFans and Patreon open as public/manual profiles.
Instagram uses `web_profile_info` with `X-IG-App-ID`; if the API returns
401/403/429 or a non-JSON body, it requests the HTML view Instagram serves to
public crawlers and extracts the `xig_user_by_igid_v2` object (name, photo, bio,
followers, following, verification and visibility). If there is still no data,
it tries the normal HTML and, if there is a login wall, leaves it uncertain.
When Instagram confirms the profile, that data is shown in a card. PyPI and Steam
use positive profile markers. Steam is queried through its public XML endpoint
(`?xml=1`), which includes name, avatar, location and country. GitHub reads
`location`; both are normalized locally with ISO 3166 (for example
`Russian Federation` → `RU` / Russia). Profiles without an explicit country show
**Country: not declared**; Docket never guesses it from IP. Every profile name
and avatar links to its original URL. Each row includes link, method, HTTP,
confidence and detail.

## GitHub

Profile, repos, organizations, gists, public activity and event emails. For
`owner/repo`: total forks, returned forks, top by stars, owner, dates, link,
contributors and commit emails. Optional endpoints blocked by GitHub (for
example, contributors of huge repos) produce a `partial` result with the error,
without losing the rest. Optional token via environment; without a token the
60/h limit is respected and reported.

## Toolbox

Defang/refang, Base64, JWT decoding (no cryptographic validation), MD5/SHA-1/
SHA-256 hashes and identification, MAC/OUI (local table + optional API), IOC
extraction, URL normalization and domain/IP/email extraction.

## Google Dorks

Queries for a domain or person: documents, subdomains, indexed directories,
logins, configurations, GitHub, Pastebin, social networks and press. Links to
Google, Bing and DuckDuckGo; it does not automate access to private content.

They are generated automatically in central-search investigations for
compatible targets unless the **Dorks** checkbox is disabled. They can also be
run on their own from their view.

## Countries

**In development** informational module. It gathers a directory of public OSINT
sources organized by country. Each country expands on click and shows its
sources with a description, access level (public/partial/paid) and the data that
can be queried.

Loaded cards: Argentina (SETI AFIP, AFIP Monotributo, Dateas and ANSES), Chile
(SII, Poder Judicial, Registro Civil and ChileAtiende), Uruguay (DGI, Poder
Judicial, IMPO and BPS), Brazil (Receita CPF/CNPJ, Portal da Transparência and
DOU), Spain (Catastro, BOE, Agencia Tributaria and Seguridad Social) and Mexico
(CURP, SAT, DOF and IMSS). It does not query data automatically yet; cards and
links will be verified and expanded in future versions.

`File Intelligence` and `PCAP Intelligence` read local paths. Run Docket only on a
trusted machine and never expose the API to the Internet; file analysis is a
deliberate local capability.
