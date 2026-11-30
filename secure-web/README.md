# SWA Secure Web 0.1 — kehitys- ja käyttöohje

SWA Secure Web 0.1 on MarcoBrandt-repositorion itsenäisesti kehitetty, epävirallinen julkaisuversio (MVP), joka perustuu alkuperäisen Share Watching App -projektin NTF-kirjastoon. Se ei ole upstream-kehittäjän virallinen julkaisu, alkuperäisen Qt-sovelluksen täydellinen selainporttaus eikä tietoturvasertifioitu palvelu. Versiomerkintä kuvaa lähdekoodiversiota, ei julkaistua GitHub Releases -pakettia. Alkuperäisen sovelluksen dokumentaatio: [README.upstream.md](../README.upstream.md).

- **Haara:** `secure-web`; alkuperäinen `main` ei muutu näillä muutoksilla.
- **Upstream:** [ChillinItsRainy/share-watching-app](https://github.com/ChillinItsRainy/share-watching-app), lähtöcommit `7e25c80cd785ca52e598d32988b86f464964fd07`.
- **Lisenssi:** Apache-2.0. Alkuperäiset LICENSE, NOTICE ja THIRD_PARTY_NOTICES.md säilytetään.
- **Kehitystapa:** käyttäjä määritteli tavoitteet, ChatGPT avusti lähdekoodin, Docker-konfiguraation ja CI-putken toteutuksessa GitHub-haaraan. Käyttäjä suoritti paikalliset testit CachyOS:ssa; tulosten ja GitHub Actions -lokien perusteella tehtiin korjauksia. Automaattiset tarkastukset eivät korvaa ihmisen tekemää auditointia.

## 1. Toteutuksen vaiheet

| Vaihe | Toteutus |
|---|---|
| 1 — Fork ja Linux | Erillinen kehityshaara, CMake/Ninja/G++-käännös, alkuperäisen NTF:n hyödyntäminen ilman Qt-riippuvuutta. |
| 2 — Kovennukset ja CI | Rootless Docker, non-root-kontit, sisäverkko, resurssirajat, Dockerfile ja Compose, regressiotestit. |
| 3 — REST API | Python 3.12:n standardikirjasto, synteettinen demodata, valinnainen EODHD-datasovitin ja SQLite-välimuisti. |
| 4 — Web UI | Suomenkielinen HTML/CSS/JavaScript, selainpohjaiset kaaviot ja paikallisesti tallennetut seurantalistat ja positiot. |
| 5 — Auditointi ja korjaukset | Trivy, Gitleaks, konttien runtime-tarkastukset, CodeQL; Debian 12 → 13, healthcheckit, cross-origin-navigoinnin korjaus, alustariippumattomat C++-testit. |

## 2. Arkkitehtuuri

```mermaid
flowchart LR
    B["Selain — localhost:8088"] --> A["Python REST API + web UI"]
    subgraph Docker["Rootless Docker / CachyOS"]
        A -->|"HTTP /indicators :8090"| W["Indicator Worker"]
        W --> N["C++20 NTF / trading_core"]
        A -. "vain EODHD-tilassa" .-> C[("SQLite-välimuisti")]
    end
    A -. "valinnainen HTTPS" .-> E["EODHD"]
```

Docker-kontit jakavat CachyOS:n Linux-kernelin. Debian 13 Trixie on konttien käyttäjäympäristö, ei erillinen virtuaalikone eikä isäntäkoneen käyttöjärjestelmän muutos.

| Osa | Toteutus |
|---|---|
| API-kontti | `swa-web-api:local`, Python 3.12, Debian 13 slim; staattinen käyttöliittymä ja REST API. |
| Worker-kontti | `swa-web-worker:local`, Python-palvelin käynnistää valmiiksi käännetyn C++-indikaattoribinaarin ilman shelliä. |
| Build | Monivaiheinen Dockerfile: Debian 13, CMake, Ninja ja G++; kääntäjä ei siirry runtime-kuviin. Saatavilla olevat APT-päivitykset asennetaan buildissa. |
| Verkko | `analysis` on sisäinen Docker-verkko; vain API liittyy myös `edge`-verkkoon. Isäntäkoneelle julkaistaan vain `127.0.0.1:8088`. |
| Tallennus | Demodata ei tarvitse tietokantaa; EODHD-tilassa nimetty `quote_cache`-volume. Seurantalista ja positiot selaimen localStoragessa. |

## 3. Asennus CachyOS / Arch Linux

Asenna viralliset paketit:

```fish
sudo pacman -Syu --needed docker docker-compose docker-buildx base-devel git slirp4netns fuse-overlayfs
```

Rootless Dockerin käyttöönotto dokumentoidussa CachyOS-ympäristössä tehtiin AUR:n `docker-rootless-extras`-paketilla. Jos sitä ei ole asennettu, tarkista AUR-paketin ajantasaisuus, PKGBUILD, .install, sysctl- ja socket-tiedostot ennen asennusta. AUR-paketti ei ole virallinen Arch-paketti.

```fish
cd /tmp
git clone https://aur.archlinux.org/docker-rootless-extras.git
cd docker-rootless-extras
cat PKGBUILD docker-rootless-extras.install 99-docker-rootless.conf docker.socket
makepkg --verifysource
makepkg -si
grep "^$USER:" /etc/subuid /etc/subgid
```

Varmista ennen käynnistämistä, että käyttäjälle on osoitettu vähintään 65536 alisteista UID- ja GID-tunnusta ilman päällekkäisyyksiä. Rootless-paketti voi sallia käyttäjänimiavaruudet sysctl-asetuksella; tämä laajentaa kernelin hyökkäyspintaa. Pidä isäntäkone päivitettynä. Älä käytä `sudo makepkg` tai lisää käyttäjää rootful Dockerin ryhmään tätä sovellusta varten.

```fish
systemctl --user enable --now docker.socket
set -Ux DOCKER_HOST unix://$XDG_RUNTIME_DIR/docker.sock
docker info --format '{{json .SecurityOptions}}'
docker compose version
docker buildx version
```

Odotettuja Docker SecurityOptions -arvoja ovat `name=rootless` ja `name=seccomp,profile=builtin`. Rootless on isäntäkoneen Docker-asetus, ei Compose-asetus. Muissa jakeluissa noudata [Dockerin rootless-ohjetta](https://docs.docker.com/engine/security/rootless/) ja [ArchWikin ohjetta](https://wiki.archlinux.org/title/Docker).

### Käynnistys, päivitys ja sammutus

```sh
git clone --branch secure-web https://github.com/MarcoBrandt/share-watching-app.git
cd share-watching-app
docker compose -f secure-web/compose.yaml config --quiet
docker compose -f secure-web/compose.yaml up -d --build --wait
docker compose -f secure-web/compose.yaml ps
python3 secure-web/tests/smoke.py
```

Avaa selaimessa **http://127.0.0.1:8088**. Oletusarvo on synteettinen demo; API-avainta ei tarvita eikä demotila tee markkinadatan verkko-API-kutsuja.

```sh
# Normaali päivitys
git pull --ff-only
docker compose -f secure-web/compose.yaml up -d --build --wait

# Käyttöjärjestelmäpakettien ja pohjakuvien tuore build
docker compose -f secure-web/compose.yaml build --pull --no-cache
docker compose -f secure-web/compose.yaml up -d --wait

# Sammutus
docker compose -f secure-web/compose.yaml down
```

## 4. REST API ja käyttöliittymä

| Metodi ja reitti | Toiminta |
|---|---|
| GET / | Paikallinen selainkäyttöliittymä |
| GET /api/health | Palvelun tila ja datatila |
| GET /api/v1/bars?symbol=NOKIA.HE&days=120 | Päivähavainnot ja indikaattorit; 60–500 havaintoa, vaatii X-SWA-Request: 1 -otsakkeen. |

```sh
curl -H 'X-SWA-Request: 1' 'http://127.0.0.1:8088/api/v1/bars?symbol=NOKIA.HE&days=120'
```

API palauttaa OHLCV-havainnot, datalähteen, synteettisyysmerkinnän, välimuistin tilan, SMA20/EMA50/RSI14/MACD:n signaali- ja histogrammitietoineen sekä mahdollisen varoituksen. Käyttöliittymässä näkyvät seurantalista, päiväkaavio, SMA/EMA-käyrät, RSI-kaavio, MACD-arvo ja manuaaliset positiot. HTML/CSS/JavaScript ilman CDN- tai npm-runtime-riippuvuuksia.

## 5. Valinnainen EODHD-päivädata — vielä kokeellinen

Oikeaa EODHD-avainta, Bearer-tunnistusta ja tilauksen datakattavuutta ei ole varmennettu. Tarkista käyttöehdot ja tilauksen oikeudet ennen käyttöönottoa. Älä käytä oikeita sijoituspäätöksiä varten ennen datan tarkistamista.

Luo avaintiedosto Bashissa (ei Fishissä):

```bash
mkdir -p secure-web/secrets
chmod 700 secure-web/secrets
read -rsp 'EODHD key: ' key; echo
(umask 077; printf '%s' "$key" > secure-web/secrets/eodhd_key)
unset key
chmod 444 secure-web/secrets/eodhd_key
docker compose -f secure-web/compose.yaml -f secure-web/compose.live.yaml up -d --build --wait
```

0700-hakemisto rajaa avaimen näkyvyyttä isäntäkoneella. Read-only bind secretin tulee olla luettavissa kontin UID:lle. Standalone Compose secrets eivät ole salattu salaisuusholvi. Tarkista `git status` ennen commitia; älä commitoi avaimia tai salkkutietoja. Käytä samaa Compose-tiedostojen yhdistelmää sammutuksessa (ilman `-v`, jotta välimuisti säilyy).

API käyttää kiinteää `eodhd.com` HTTPS -kohdetta, ei uudelleenohjauksia, eikä avainta siirretä selaimeen tai URL:iin. Budjetti on enintään 100 yritystä liukuvassa 24 tunnissa ja vähintään 5 s yritysten välillä; SQLite-välimuistin TTL 1 h. SQL-kyselyt käyttävät parametreja. Vanhentunut data merkitään; demodataa ei palauteta oikean datan korvikkeena. Pörssikalenterin mukaisia puuttuvia päiviä ei varmenneta; split-/osinkokorjauksia ei tehdä.

## 6. Tietoturvakovennukset

| Kontrolli | Toteutus |
|---|---|
| Prosessit | UID/GID 10001, rootless daemon suositeltu ja paikallisesti varmennettu. |
| Oikeudet | `cap_drop: [ALL]`, `no-new-privileges:true`, Dockerin oletus-seccomp, ei privileged-tilaa. |
| Tiedostot | Read-only rootfs; 16 Mt tmpfs /tmp (noexec,nosuid,nodev); ei Docker-socketia tai kotihakemiston mounttausta. |
| Resurssit | 256 Mt muistia, 1 CPU ja 64 prosessin PID-raja per kontti (Compose-määritykset; rootless-resurssirajojen runtime-toteutusta ei erikseen mitattu). |
| Verkko | Worker ilman julkaistua porttia, API vain loopbackissa. |
| HTTP | Host-allowlist DNS rebindingin torjumiseksi, Origin/Sec-Fetch-Site -tarkistus, X-SWA-Request -otsake data-API:lle, CSP, DENY iframe, nosniff, no-store ja no-referrer. |
| Syötteet | Symbolien ja havaintomäärän validointi, duplicate query -esto, koko- ja aikarajat, kiinteä upstream-kohde. |
| C++ | Ei selaimesta annettavaa koodia, tuntemattomia plugineja eikä runtime-kääntäjää web-konteissa. |
| Healthcheck | Dockerfile- ja Compose-tasolla kummallekin palvelulle. |

Cross-origin-korjauksessa sallittiin vain julkisen HTML-aloitussivun ylätason selain-navigointi ilman Origin-otsaketta. Cross-site API-pyynnöt ja iframe-upotukset pysyvät estettyinä. Otsaketarkistukset eivät ole autentikointia.

## 7. Testaus ja auditointi

### Paikalliset testit

```sh
python3 -m unittest discover -s secure-web/tests -p 'test_*.py' -v
node --check secure-web/web/app.js
python3 secure-web/tests/smoke.py

cmake -S . -B /tmp/ntf-build -G Ninja -DSWA_BUILD_APP=OFF -DSWA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build /tmp/ntf-build --parallel 2
ctest --test-dir /tmp/ntf-build --output-on-failure
```

Native-testien Windowsiin sidotut .dll-polut korjattiin CMake TARGET_FILE -generaattorilausekkeilla. Kaikki testit säilytettiin. JavaScript muotoiltiin luettavammaksi, koska CodeQL jätti tiiviin lähdekoodin minifioituna pois analyysistä.

### Trivy ja Gitleaks

```sh
trivy image --severity HIGH,CRITICAL swa-web-api:local
trivy image --severity HIGH,CRITICAL swa-web-worker:local
trivy image --ignore-unfixed --severity HIGH,CRITICAL swa-web-api:local
trivy image --ignore-unfixed --severity HIGH,CRITICAL swa-web-worker:local
trivy config secure-web/
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL .
gitleaks git . --redact
```

`--ignore-unfixed` näyttää vain korjattavissa olevat löydökset. Se ei poista haavoittuvuuksia. Täydet raportit pitää säilyttää. Gitleaksin seitsemän poikkeusta ovat alkuperäisen SQLite-koodin varmennettuja vääriä positiivisia, rajattu tarkkaan committiin, tiedostoon, sääntöön ja riviin `.gitleaksignore`-tiedostossa. Koko SQLite-kirjastoa ei suljeta pois.

### Runtime-tarkastus (Fish)

```fish
for c in secure-web-api-1 secure-web-indicator-worker-1
    docker exec $c id
    docker exec $c grep -E 'CapEff|NoNewPrivs|Seccomp' /proc/1/status
end
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker inspect secure-web-api-1 secure-web-indicator-worker-1 --format '{{.Name}} ReadOnly={{.HostConfig.ReadonlyRootfs}} Privileged={{.HostConfig.Privileged}} CapDrop={{.HostConfig.CapDrop}}'
```

Odotettu: UID 10001, CapEff 0, NoNewPrivs 1, Seccomp 2, ReadOnly=true, Privileged=false, CapDrop=[ALL], vain API:n loopback-portti julkaistu.

### Varmennetut tulokset 30.11.2026

| Tarkastus | Tulos ja rajaus |
|---|---|
| Linux/Docker | Molemmat Debian 13 -kuvat kääntyivät ja kontit healthy paikallisesti CachyOS:ssa. |
| Trivy, API ennen päivitystä | 102 pakettilöydöstä: 100 HIGH, 2 CRITICAL. |
| Trivy, API ja Worker päivityksen jälkeen | Kummassakin 53 HIGH, 0 CRITICAL; ei korjattua versiota ilmoitettu HIGH-löydöksille. 13 yksilöllistä CVE:tä per kontti. |
| Trivy, korjattavissa olevat löydökset | 0 HIGH/CRITICAL kummassakin tarkastetussa kuvassa. |
| Dockerfile | 0 konfiguraatiolöydöstä HEALTHCHECK-korjauksen jälkeen. Trivy tunnisti yhden Dockerfile-tiedoston, ei koko Compose-konfiguraatiota. |
| Gitleaks | 17 committia, 0 raportoituja vuotoja seitsemän varmennetun poikkeuksen jälkeen; tarkastushetki ennen viimeisimpiä CI/README-muutoksia. |
| API-testit | 16/16 läpäisty paikallisesti, sisältää mockatun EODHD-välimuistin. |
| NTF smoke | Läpäisty paikallisesti, tarkistaa aidon C++-laskennan API:n kautta demodatalla. |
| Runtime | UID, capabilities, no-new-privileges, seccomp, read-only, privileged=false ja portit varmennettu. |
| CodeQL | C++, Python ja JavaScript: analyysiajot onnistuneet commitissa c70f91b; hälytysten sisältöä ei ole vielä arvioitu. |
| Native CI ja täysi kontti-CI | Alkuperäinen 34/39; viisi .dll-polkuvirhettä korjattu. [CI-ajo 46385810697](https://github.com/MarcoBrandt/share-watching-app/actions/runs/46385810697) läpäisi kaikki native-, API-, JavaScript-, kontti-, smoke- ja Trivy-portin tarkastukset. |
| OWASP ZAP / manuaalinen auditointi | Ei vielä valmis. |
| Oikea EODHD-yhteys | Ei vielä testattu. |

Pohjakuvan vaihto vähensi API:n pakettilöydöksiä noin 48 %. Jäljellä olevat HIGH-löydökset liittyvät mm. util-linuxiin, SQLiteen, OpenSSL QUICiin, ncursesiin ja systemd:hen. Sovellus ei tarkoituksella käytä FTS5:tä, QUICia tai systemd-homedia, mutta pelkkä käyttötavan tarkastelu ei riitä todistamaan kaikkia CVE:itä hyödyntämiskelvottomiksi.

## 8. GitHub Actions

[CI-tulokset](https://github.com/MarcoBrandt/share-watching-app/actions) · [CI-konfiguraatio](../.github/workflows/secure-web.yml)

CI suorittaa push- ja pull request -tapahtumissa native-testit, API-testit, JavaScript-syntaksitarkistuksen, konttien buildin ja smoke-testin, Trivy-skannauksen sekä CodeQL-analyysin C++:lle, Pythonille ja JavaScriptille. CodeQL-matriisin fail-fast on pois päältä, jotta yhden kielen virhe ei peruuta muita.

Trivy tallentaa kaikkien HIGH/CRITICAL-CVE:iden JSON-raportit artifactiin `trivy-findings`. Kaikki CRITICAL-löydökset sekä HIGH-löydökset, joille on ilmoitettu korjattu versio, estävät CI:n hyväksynnän. Korjaamattomia HIGH-löydöksiä ei poisteta raportista; ne edellyttävät erillistä jäännösriskin arviointia. Gitleaks ja dynaaminen web-auditointi ovat toistaiseksi paikallisia/erillisiä vaiheita. Actionit, Trivy-kuva ja pohjakuvat eivät ole vielä lukittuja hyväksyttyihin SHA-tunnisteisiin/digesteihin.

## 9. Rajaukset ja jatkokehitys

- Vain yhden luotetun paikallisen käyttäjän käyttöön. Ei autentikointia tai TLS:ää paikallisessa API:ssa. Älä julkaise LANiin tai internetiin.
- API:n edge-verkko sallii ulosmenevän liikenteen; verkkotason EODHD-allowlist ei ole toteutettu.
- Positiot selaimen salaamattomassa localStoragessa. Ei FIFO-, valuutta-, vero-, Nordnet- tai toimeksiantotoimintoja.
- Ei WebSocket/intraday-pariteettia, ei alkuperäisen Qt HistoryService -kerroksen käyttöä. NTF:n sisäinen Graph-rajapinta edellyttää regressiotestausta upstream-päivityksissä.
- Alkuperäisen desktop-sovelluksen portfolio-/SQLite-transaktiolöydöksiä ei korjata tässä MVP:ssä. Sen käyttäjän native-pluginien trust-malli on erillinen.
- Tietoturva-auditointi on kesken: selvitä CodeQL-hälytykset ja jäljellä olevat CVE:t; tee OWASP ZAP -testaus ja manuaalinen lähdekoodiarviointi. Uudelleenskannaa kuvat säännöllisesti, lukitse toimitusketjun versiot ja testaa oikea EODHD-integraatio ennen laajempaa käyttöä.

## 10. Projektin tiedostot

```text
secure-web/
  Dockerfile              # multi-stage build, API ja Worker
  compose.yaml            # kovennettu paikallinen demo
  compose.live.yaml       # valinnainen EODHD ja cache-volume
  api/server.py           # REST API, data, HTTP-suojaukset
  worker/
    CMakeLists.txt        # NTF:n käännös ilman Qt:tä
    indicators.cpp        # alkuperäisen trading_core:n adapteri
    server.py             # sisäinen laskentapalvelu
  web/                    # index.html, app.js, style.css
  tests/                  # API-regressiot ja smoke
.github/workflows/secure-web.yml
.gitleaksignore
```

Keskeiset korjaukset: [cross-origin](https://github.com/MarcoBrandt/share-watching-app/commit/183c41776c61896da08c3126469eb7cef60adf79), [Debian 13](https://github.com/MarcoBrandt/share-watching-app/commit/bec8b5fe2334c0aa0ae9eaa83e3854031875f955), [healthcheck](https://github.com/MarcoBrandt/share-watching-app/commit/a41ebfc6ceeec7ff0b54545caf1477ccca7cdd0f), [Gitleaks-poikkeukset](https://github.com/MarcoBrandt/share-watching-app/commit/5704bc55404e6d1cf8a06e4659d803129cd6b21a), [CI-korjaukset](https://github.com/MarcoBrandt/share-watching-app/commit/c70f91b5589aba77d55556311a963ecc08e6f916).
