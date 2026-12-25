# E-mailmeldingen

Onderzoek voor issue [#19](https://github.com/DaLuSt/LexScope/issues/19), uitgevoerd op 25 december 2026. Prijzen en voorwaarden zijn van die dag. Er is niets gebouwd. Dit is geen juridisch advies.

## Conclusie

**Nu niet bouwen.** RSS en [Mijn overzicht](https://dalust.github.io/LexScope/mijn.html) geven dezelfde informatie zonder dat LexScope een e-mailadres nodig heeft. E-mail maakt de beheerder verantwoordelijk voor persoonsgegevens en vraagt doorlopend beheer. Komt er toch vraag naar, dan ligt een externe verzenddienst die een RSS-feed verstuurt (optie B) meer voor de hand dan een eigen dienst.

## Opties

| | A. Niet bouwen | B. Externe dienst leest een RSS-feed | C. Eigen dienst |
|---|---|---|---|
| Wat de bezoeker krijgt | Feed met alles of per sector, en Mijn overzicht | E-mail met alles of per sector | E-mail voor een eigen selectie |
| Extra infrastructuur | Geen | Account bij de dienst, aanmeldformulier | Server, database en verzenddienst |
| E-mailadressen | Geen | Bij de dienst | Bij LexScope en de verzenddienst |
| Kosten | Geen | Zie hieronder | Niet uitgezocht; er is altijd een server en een verzenddienst nodig |
| Beheer | Geen | Afmeldingen, klachten, verzoeken om inzage of verwijdering | Dat alles, plus beveiliging, updates en back-ups |

- **Waarom het niet op GitHub Pages kan:** dat levert alleen bestanden. Volgens de [voorwaarden](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) is het ook niet bedoeld voor gevoelige handelingen, zoals het versturen van wachtwoorden.
- **GitHub Actions als verzender** is geen oplossing. Ook dan moet de lijst met adressen ergens veilig staan en moeten mensen zich kunnen afmelden.
- **Tussenweg zonder persoonsgegevens:** een bezoeker kan een feed van LexScope zelf in een dienst zetten die RSS doorstuurt per e-mail. LexScope ziet dat adres niet.

### Wat optie B kost

| Dienst | Gratis | Betaald | Let op |
|---|---|---|---|
| [Buttondown](https://buttondown.com/pricing) | Tot 100 abonnees | RSS naar e-mail kost $ 9 per maand extra | Verwerkt gegevens in de Verenigde Staten, volgens de [verwerkersovereenkomst](https://buttondown.com/legal/data-processing-agreement) (8.1) |
| [Brevo](https://www.brevo.com/pricing/) | Tot 300 e-mails per dag | Vanaf $ 9 per maand | Niet nagegaan of een RSS-feed versturen in het gratis pakket zit |

Dit zijn voorbeelden, geen marktonderzoek of advies voor een van beide. Een Europese dienst verdient de voorkeur, want doorgifte buiten de EU vraagt extra voorwaarden. De tarieven van het Nederlandse Laposta waren niet op te halen.

## AVG-verplichtingen bij optie B en C

Een e-mailadres is een persoonsgegeven. Kies je sectoren, dan zegt dat ook iets over iemands belangstelling. De beheerder van LexScope wordt verwerkingsverantwoordelijke. De artikelen komen uit de [AVG](https://eur-lex.europa.eu/legal-content/NL/TXT/?uri=CELEX:32016R0679).

| Verplichting | Artikel | Wat het hier betekent |
|---|---|---|
| Toestemming kunnen aantonen | 7, lid 1 | Dubbele aanmelding: eerst de link in een bevestigingsmail, en het moment bewaren |
| Intrekken moet eenvoudig zijn | 7, lid 3 | Afmeldlink in elke e-mail |
| Vooraf informeren | 13 | Privacyverklaring met naam en contactgegevens van de beheerder |
| Inzage en verwijdering | 15 en 17 | Iemand moet verzoeken afhandelen |
| Afspraken met de dienst | 28 | Verwerkersovereenkomst; zie ook de [Autoriteit Persoonsgegevens](https://www.autoriteitpersoonsgegevens.nl/themas/basis-avg/avg-algemeen/verwerkersovereenkomst) |
| Register bijhouden | 30 | De uitzondering onder 250 medewerkers geldt niet als de verwerking "niet incidenteel" is. Een vaste e-mail is dat niet |
| Beveiligen, en een lek melden | 32 en 33 | Een lek zo mogelijk binnen 72 uur melden, tenzij een risico onwaarschijnlijk is |
| Doorgifte buiten de EU | 44 en verder | Alleen onder de voorwaarden van dat hoofdstuk |

Daarnaast verbiedt [artikel 11.7 van de Telecommunicatiewet](https://wetten.overheid.nl/BWBR0009950/) ongevraagde e-mail voor commerciële, ideële of charitatieve doelen zonder aantoonbare toestemming vooraf. Gelezen in de versie van 15 augustus 2026. Of een melding waar iemand zelf om vraagt daaronder valt, is niet uitgezocht. Met een dubbele aanmelding is er in elk geval toestemming.

## Wanneer dit opnieuw bekijken

- Bezoekers vragen om e-mail en zijn met RSS niet geholpen.
- Iemand wil verwerkingsverantwoordelijke zijn, met naam en contactgegevens in de privacyverklaring.
- Er is een vast budget en iemand die verzoeken afhandelt.
