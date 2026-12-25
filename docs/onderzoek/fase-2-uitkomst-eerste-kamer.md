# Uitkomst in de Eerste Kamer als de brief niet te lezen is

Onderzoek voor issue [#45](https://github.com/DaLuSt/LexScope/issues/45), uitgevoerd op 25 december 2026 met echte aanvragen. Aantallen zijn momentopnames.

## Conclusie

**De Handelingen van de Eerste Kamer zijn bruikbaar en gekoppeld.** Van de 26 brieven zonder tekstlaag geven ze bij 24 de uitkomst: 22 aangenomen en 2 verworpen (36704 en 36855). Bij de andere 2 staat de uitkomst er in vrije bewoordingen, en die neemt LexScope niet over. De koppeling loopt via het dossiernummer en een vaste zin, niet via een titel of tekstherkenning.

De Handelingen verschijnen later dan de brief: de helft na zeven weken, negen van de tien binnen negen weken, en een enkele keer pas na zeven maanden. Tot die tijd blijft de status neutraal.

## Onderzochte bronnen

| Bron | Uitkomst? | Waarom |
|---|---|---|
| Tweede Kamer: dossier en zaak | Nee | `Afgedaan` is `true` bij aangenomen én verworpen voorstellen, `Afgesloten` overal `false`. Er is geen besluit van de Eerste Kamer |
| Tweede Kamer: latere stukken | Nee | Bij 36704 en 36855 is de brief het laatste stuk. Het dossier heeft geen andere zaak of ander stuk van na 1 april 2026 |
| Kamerstukken van de Eerste Kamer | Nee | Bij deze dossiers alleen moties, brieven en bijlagen |
| **Handelingen van de Eerste Kamer** | **Ja** | Elke stemming en elke groep hamerstukken is een eigen stuk, met dossiernummer en vaste zin |
| Staatsblad | Alleen aangenomen | Bewijst aanneming, maar het ontbreken ervan bewijst geen verwerping. LexScope gebruikt dit al |

## Hoe de Handelingen het zeggen

De zoekdienst van de officiële publicaties heeft een soort (`Stemmingen` of `Hamerstukken`) en een of meer `behandeldDossier`. Dat veld is ruimer dan nodig: 36327 staat bij een stuk over 36786, en 36881 bij de stemming over 36512. De XML van het stuk is preciezer. Daar staat het onderwerp met een link zoals `dossier/36704`.

De uitkomst is een eigen alinea. Deze vormen kwamen voor:

- Ik constateer dat dit wetsvoorstel met 31 stemmen voor en 44 stemmen tegen is verworpen.
- Ik constateer dat dit wetsvoorstel met algemene stemmen is aanvaard.
- Ik constateer dat de leden van de fracties van … voor dit wetsvoorstel hebben gestemd en de leden van de fracties van … ertegen, zodat het is aanvaard.
- Dit wetsvoorstel wordt zonder beraadslaging en zonder stemming aanvaard. (Of: Deze wetsvoorstellen worden …)

LexScope neemt de uitkomst alleen over als de hele alinea zo'n zin is, er precies één staat, en de link in het onderwerp naar het dossier wijst. Gaat een zin over één wetsvoorstel, dan moet het onderwerp ook één dossier noemen.

## Per brief

"Staatsblad" is het nummer dat LexScope los hiervan al aan het voorstel had gekoppeld.

| Dossier | Vergadering | Handelingen | Uitkomst | Staatsblad |
|---|---|---|---|---|
| 35968 | 2026-05-12 | [h-ek-20252026-28-5](https://zoek.officielebekendmakingen.nl/h-ek-20252026-28-5.html) | aangenomen | stb-2026-149 |
| 36264 | 2026-06-09 | [h-ek-20252026-32-5](https://zoek.officielebekendmakingen.nl/h-ek-20252026-32-5.html) | aangenomen | stb-2026-154 |
| 36327 | 2026-02-24 | [h-ek-20252026-18-7](https://zoek.officielebekendmakingen.nl/h-ek-20252026-18-7.html) | aangenomen | stb-2026-56 |
| 36512 | 2026-06-23 | [h-ek-20252026-35-13](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-13.html) | aangenomen | stb-2026-156 |
| 36530 | 2026-05-12 | [h-ek-20252026-28-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-28-6.html) | aangenomen | stb-2026-120 |
| 36621 | 2026-06-23 | [h-ek-20252026-35-4](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-4.html) | aangenomen | stb-2026-175 |
| 36636 | 2026-02-24 | [h-ek-20252026-18-8](https://zoek.officielebekendmakingen.nl/h-ek-20252026-18-8.html) | aangenomen | stb-2026-57 |
| 36647 | 2026-02-03 | [h-ek-20252026-16-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-16-3.html) | aangenomen | stb-2026-39 |
| 36670 | 2026-06-23 | [h-ek-20252026-35-5](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-5.html) | aangenomen | stb-2026-177 |
| 36671 | 2026-02-24 | [h-ek-20252026-18-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-18-6.html) | geen vaste zin | stb-2026-59 |
| 36684 | 2026-05-12 | [h-ek-20252026-28-7](https://zoek.officielebekendmakingen.nl/h-ek-20252026-28-7.html) | aangenomen | stb-2026-133 |
| 36703 | 2026-04-21 | [h-ek-20252026-27-7](https://zoek.officielebekendmakingen.nl/h-ek-20252026-27-7.html) | aangenomen | stb-2026-105 |
| 36704 | 2026-04-21 | [h-ek-20252026-27-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-27-6.html) | verworpen | geen |
| 36755 | 2026-02-10 | [h-ek-20252026-17-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-17-6.html) | aangenomen | stb-2026-36 |
| 36784 | 2026-02-24 | [h-ek-20252026-18-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-18-6.html) | geen vaste zin | stb-2026-49 |
| 36792 | 2026-02-03 | [h-ek-20252026-16-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-16-3.html) | aangenomen | stb-2026-27 |
| 36797 | 2026-04-21 | [h-ek-20252026-27-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-27-3.html) | aangenomen | stb-2026-104 |
| 36838 | 2026-04-21 | [h-ek-20252026-27-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-27-3.html) | aangenomen | stb-2026-112 |
| 36846 | 2026-06-30 | [h-ek-20252026-37-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-37-6.html) | aangenomen | geen |
| 36855 | 2026-04-21 | [h-ek-20252026-27-5](https://zoek.officielebekendmakingen.nl/h-ek-20252026-27-5.html) | verworpen | geen |
| 36857 | 2026-06-30 | [h-ek-20252026-37-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-37-6.html) | aangenomen | stb-2026-194 |
| 36859 | 2026-02-24 | [h-ek-20252026-18-11](https://zoek.officielebekendmakingen.nl/h-ek-20252026-18-11.html) | aangenomen | stb-2026-47 |
| 36881 | 2026-06-23 | [h-ek-20252026-35-12](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-12.html) | aangenomen | stb-2026-155 |
| 36882 | 2026-06-23 | [h-ek-20252026-35-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-3.html) | aangenomen | stb-2026-170 |
| 36900 | 2026-06-23 | [h-ek-20252026-35-3](https://zoek.officielebekendmakingen.nl/h-ek-20252026-35-3.html) | aangenomen | stb-2026-224 |
| 36911 | 2026-06-30 | [h-ek-20252026-37-6](https://zoek.officielebekendmakingen.nl/h-ek-20252026-37-6.html) | aangenomen | stb-2026-184 |

## Controle

- **Tegen brieven die wel leesbaar zijn.** Van 36 zulke voorstellen, in 20 stukken, is de uitkomst uit de Handelingen vergeleken met die uit de brief. Bij 31 was die gelijk, waaronder verworpen voorstel 35646. Bij 5 stond er geen vaste zin en kwam er geen uitkomst. Geen enkele week af. De 20 stukken zijn gekozen op variatie, niet willekeurig.
- **Tegen het Staatsblad.** 21 van de 22 aangenomen voorstellen zijn ook gepubliceerd. Alleen 36846 nog niet. De 2 verworpen voorstellen zijn dat niet.
- **Met het oog.** In de beelden van de brieven over 36704, 36846 en 36855 staat dezelfde uitkomst.
- Voor de overige 39 leesbare brieven met een stuk in de Handelingen is niet vergeleken. Voor 23 was er nog geen stuk: 22 zijn van na 3 november, de laatste vergadering die op 25 december beschikbaar was. Bij 36489, van 2 juni, is niet duidelijk waarom.

## Kosten en grenzen

- Eén zoekvraag per run zolang er een voorstel zonder uitkomst is. Elk stuk wordt één keer opgehaald; bij de eerste run zijn dat er 22.
- De stukken bevatten namen van sprekers en bij een hoofdelijke stemming van alle leden. LexScope bewaart alleen nummer, datum, adres en uitkomst.
- Alle onderzochte stukken hebben de status `Onopgemaakt`. Een latere verbetering van een al gelezen stuk wordt niet gezien.
- Verandert de Eerste Kamer haar formulering, dan komt er geen uitkomst en blijft de status neutraal.
