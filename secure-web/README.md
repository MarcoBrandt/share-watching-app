# SWA Secure Web 0.1 (MVP)

Paikallinen selainkäyttöliittymä alkuperäiselle Share Watching App -projektille. Pohja: [upstream](https://github.com/ChillinItsRainy/share-watching-app), commit 7e25c80cd785ca52e598d32988b86f464964fd07. Apache-2.0; alkuperäiset LICENSE, NOTICE ja THIRD_PARTY_NOTICES säilytetään. Desktop-versio on ennallaan.

## Käynnistys CachyOS / Linux

Asenna Docker Engine ja Compose V2. Käytä rootless Dockeria (isäntäkoneen asetus, ei Compose-asetus); älä lisää käyttäjää rootful docker -ryhmään vain tätä varten.

    git clone --branch secure-web https://github.com/MarcoBrandt/share-watching-app.git
    cd share-watching-app
    docker info --format '{{json .SecurityOptions}}'
    docker compose -f secure-web/compose.yaml config
    docker compose -f secure-web/compose.yaml up -d --build --wait
    python3 secure-web/tests/smoke.py

Docker info -tulosteessa tulee näkyä name=rootless. Avaa http://127.0.0.1:8088. Oletusarvo on synteettinen demo; ei API-avainta eikä markkinadatan verkko-API-kutsuja.

Sammutus: docker compose -f secure-web/compose.yaml down

## Arkkitehtuuri ja tietoturva

Kaksi erillistä konttia: Python REST API ja C++ NTF -indikaattorityöntekijä. Molemmat käyttävät UID 10001, read-only rootfs, cap_drop ALL, no-new-privileges, oletus-seccomp, noexec-tmpfs sekä CPU/RAM/PID-rajoituksia. Worker on sisäverkossa ilman julkaistua porttia tai API-avaimia. Ei host-kotihakemistoa, Docker-socketia, käyttäjän C++-kääntöä tai tuntemattomia plugineja. API-kuuntelu julkaistaan vain loopbackiin; Host- ja Origin-tarkistus, CSP ja syötevalidointi. API:n edge-verkko sallii ulosmenevän liikenteen; verkkotason EODHD-allowlist puuttuu. Ei autentikointia eikä TLS:ää. Ei LAN-/Internet-julkaisua, vain yhden luotetun paikallisen käyttäjän käyttöön. Kontit eivät ole turvallisuussertifioituja.

## REST API

- GET /api/health
- GET /api/v1/bars?symbol=NOKIA.HE&days=120 (60–500; header X-SWA-Request: 1)

JSON: päivähavainnot, lähde, synteettisyys, välimuistin tila ja SMA20/EMA50/RSI14/MACD. Kiinteä EODHD HTTPS -kohde, ei uudelleenohjauksia. API-budjetti 100 yritystä/24h ja vähintään 5 s väli; tunnin SQLite-välimuisti. Vanhentunut data merkitään, demodataa ei palauteta oikean datan korvikkeena. Pörssikalenterin mukaisia puuttuvia päiviä ei varmenneta; split-/osinkokorjauksia ei tehdä. Oikeaa EODHD-tunnistusta ei testattu.

## Valinnainen EODHD-päivädata

Luo Bashissa avaintiedosto paikallisesti:

    mkdir -p secure-web/secrets
    chmod 700 secure-web/secrets
    read -rsp 'EODHD key: ' key; echo
    (umask 077; printf '%s' "$key" > secure-web/secrets/eodhd_key)
    unset key
    chmod 444 secure-web/secrets/eodhd_key
    docker compose -f secure-web/compose.yaml -f secure-web/compose.live.yaml up -d --build --wait

0700-hakemisto suojaa avainta hostilla. Read-only bind secretin tulee olla luettavissa kontin UID:lle. Standalone Compose secrets eivät ole salattu salaisuusholvi. Tarkista git status ennen commitia, älä koskaan commitoi avaimia tai salkkutietoja. Käyttöehdot, tilaus ja Bearer-tunnistuksen toimivuus on tarkistettava. Sammuta samalla compose-tiedostojen yhdistelmällä down (ilman -v).

## Käyttöliittymä ja rajaukset

Suomenkielinen HTML/CSS/JavaScript ilman CDN-/npm-riippuvuuksia. Seurantalista, päiväkaaviot, indikaattorit ja manuaaliset positiot. Positiot ovat selaimen salaamattomassa localStorage-tallennuksessa; ei FIFO-, valuutta-, vero-, Nordnet- tai toimeksiantotoimintoja. Ei WebSocket/intraday-pariteettia. Python-datasovitin on uusi eikä käytä alkuperäistä Qt HistoryService -kerrosta. Indikaattorityöntekijä käyttää alkuperäistä trading_core-kirjastoa ja sen sisäistä Graph-rajapintaa; upstream-päivitykset vaativat regressiotestin. Alkuperäisen desktop-salkkulaskennan ja SQLite-transaktioiden löydöksiä ei korjata tässä MVP:ssä.

## Testit

    python3 -m unittest discover -s secure-web/tests -p 'test_*.py' -v
    node --check secure-web/web/app.js

Alkuperäisessä kehityspaketissa 14 API-testiä läpäistiin mockatuilla ulkoisilla palveluilla. Linux-käännöstä, Docker-käynnistystä, todellista EODHD-yhteyttä tai selainintegraatiota ei vielä varmennettu. CI:n tulee ajaa native-testit, konttien smoke-testi, Trivy ja CodeQL. Lukitse actionit ja base-imaget tarkistettuihin SHA/digesteihin ennen julkaisua. Korjaa löydökset ennen yhdistämistä mainiin.
