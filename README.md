# SWA Secure Web 0.1

**Itsenäisesti kehitetty selainversio · Unofficial community fork · MVP**

SWA Secure Web on erillinen, Linuxille suunnattu julkaisuversio, joka hyödyntää alkuperäisen Share Watching App -projektin C++20 NTF -analyysikirjastoa. Se ei ole alkuperäisen kehittäjän virallinen julkaisu, päivitys Qt-työpöytäsovellukseen eikä sen täydellinen selainporttaus.

| | SWA Secure Web | Alkuperäinen Share Watching App |
|---|---|---|
| Kehitys | [MarcoBrandt](https://github.com/MarcoBrandt), ChatGPT-avusteinen | [ChillinItsRainy](https://github.com/ChillinItsRainy) |
| Käyttöliittymä | Selain, suomenkielinen HTML/CSS/JavaScript | Qt 6 -työpöytäsovellus |
| Käyttöympäristö | Linux / Rootless Docker; testattu CachyOS:ssa | Upstreamin dokumentoima Windows / MinGW |
| Arkkitehtuuri | Python REST API + eristetty C++ NTF -worker | Natiivi C++/Qt-sovellus |
| Data | Synteettinen demo; kokeellinen EODHD-päivädata | Upstreamin EODHD-ominaisuudet |
| Kehityshaara | `secure-web` | Upstreamin oma kehityshistoria |
| Versio | 0.1 (MVP, lähdekoodiversio) | Upstreamin oma versiointi |

> **Julkaisun tila:** kehitysversio, tarkoitettu yhden luotetun käyttäjän paikalliseen käyttöön. Versiomerkintä 0.1 ei tarkoita GitHub Releases -julkaisua tai tietoturvasertifiointia. Web-version ominaisuudet ja testitulokset eivät koske alkuperäistä työpöytäsovellusta.

[Asennus, arkkitehtuuri ja tietoturva](secure-web/README.md) · [CI-tulokset](https://github.com/MarcoBrandt/share-watching-app/actions) · [Alkuperäinen projekti](https://github.com/ChillinItsRainy/share-watching-app)

## Ominaisuudet

- Suomenkielinen selainkäyttöliittymä, seurantalista, päiväkaaviot ja manuaaliset positiot.
- Alkuperäinen NTF-laskentamoottori: SMA20, EMA50, RSI14 ja MACD.
- Uusi Python 3.12 REST API; SQLite-välimuisti valinnaisessa EODHD-tilassa.
- Kaksi erillistä Debian 13 Trixie -pohjaista konttia ja Rootless Docker.
- Ei root-oikeuksia konteissa, kirjoitussuojatut juuritiedostojärjestelmät, rajatut oikeudet ja loopback-julkaisu.
- Regressiotestit, integraatiotesti, Trivy, Gitleaks ja CodeQL.

## Käynnistys

Edellyttää Rootless Docker Engineä ja Compose V2:ta. Tarkempi asennusohje on [teknisessä dokumentaatiossa](secure-web/README.md).

```sh
git clone --branch secure-web https://github.com/MarcoBrandt/share-watching-app.git
cd share-watching-app
docker compose -f secure-web/compose.yaml up -d --build --wait
python3 secure-web/tests/smoke.py
```

Avaa selaimessa **http://127.0.0.1:8088**. Demodata on synteettistä. Älä julkaise sovellusta lähiverkkoon tai internetiin; paikallisessa API:ssa ei ole autentikointia eikä TLS:ää.

## Testaus ja tietoturvan tila

Varmennettu 30.11.2026: paikallinen Linux/Docker-käännös, 16 API-testiä, NTF-integraatiotesti ja konttien eristys. [GitHub Actions -ajo 46385810697](https://github.com/MarcoBrandt/share-watching-app/actions/runs/46385810697) läpäisi native-testit, API- ja JavaScript-tarkastukset, konttikäännöksen, integraatiotestin, Trivy-portin sekä kolmen kielen CodeQL-analyysin.

| Tarkastus | Viimeisin varmennettu tulos |
|---|---|
| CRITICAL-CVE | 0 / konttikuva |
| HIGH-CVE, joille on korjattu versio | 0 / konttikuva |
| Muut HIGH-pakettilöydökset | 53 / konttikuva; jäännösriski arvioitava |
| Dockerfile | 0 konfiguraatiolöydöstä |
| Gitleaks | 0 raportoituja vuotoja, 7 yksilöityä varmennettua väärää positiivista poikkeusta |
| Native CI, API, smoke ja CodeQL-ajot | Onnistuneet |

CodeQL-ajon onnistuminen ei yksin osoita hälytysten puuttumista. Oikea EODHD-yhteys, manuaalinen auditointi, dynaaminen web-testaus ja jäljellä olevien CVE-riskien arviointi eivät ole vielä valmiit.

## Alkuperä, tekijät ja lisenssi

SWA Secure Web perustuu [ChillinItsRainy/share-watching-app](https://github.com/ChillinItsRainy/share-watching-app) -projektiin, lähtöcommit `7e25c80cd785ca52e598d32988b86f464964fd07`. Upstreamin tekijänoikeudet ja Apache-2.0-lisenssi säilytetään: [LICENSE](LICENSE), [NOTICE](NOTICE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Forkin web-laajennus on kehitetty MarcoBrandt-repositoriossa iteratiivisesti ChatGPT:n avustuksella ja varmennettu paikallisilla testeillä sekä GitHub Actionsilla. Web-versiolla on oma arkkitehtuuri, dokumentaatio ja kehityspolku. Alkuperäisen sovelluksen dokumentaatio on säilytetty erikseen: [README.upstream.md](README.upstream.md). Sen ominaisuusluettelo, kehittäjän lausunnot ja asennusohjeet eivät kuvaa SWA Secure Webiä.

SWA Secure Web ei ole EODHD:n tai upstream-kehittäjän virallinen tuote.
