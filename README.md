# Research

Research papers as PDFs, each with an "easy explained" version.

| Thema | Inhalt | Research paper | Easy explained |
|---|---|---|---|
| Trisomie 21 (Down-Syndrom) | Chromosom 21, Diagnose, Gesundheit und Alltag | [PDF](papers/Trisomie_21_Research_Paper.pdf) | [PDF](papers/Trisomie_21_Einfach_Erklaert.pdf) |
| Lithium | Wasser in der Atacama und wer profitiert | [PDF](papers/Lithium_Research_Paper.pdf) | [PDF](papers/Lithium_Einfach_Erklaert.pdf) |
| Kobalt und Nickel | Kleinbergbau im Kongo und Lieferkettenzertifikate | [PDF](papers/Kobalt_Nickel_Research_Paper.pdf) | [PDF](papers/Kobalt_Nickel_Einfach_Erklaert.pdf) |
| Seltene Erden | Warum „selten“? Wie abhängig ist Europa von China? | [PDF](papers/Seltene_Erden_Research_Paper.pdf) | [PDF](papers/Seltene_Erden_Einfach_Erklaert.pdf) |
| Kupfer, Silizium und Co. | Material in Windanlagen und Solarmodulen, Abraum | [PDF](papers/Kupfer_Silizium_Research_Paper.pdf) | [PDF](papers/Kupfer_Silizium_Einfach_Erklaert.pdf) |
| Kohle und Tagebau | Dörfer, Grundwasser und Rekultivierung | [PDF](papers/Kohle_Tagebau_Research_Paper.pdf) | [PDF](papers/Kohle_Tagebau_Einfach_Erklaert.pdf) |
| Öl und Teersand | Teersand in Alberta und Deepwater Horizon | [PDF](papers/Oel_Teersand_Research_Paper.pdf) | [PDF](papers/Oel_Teersand_Einfach_Erklaert.pdf) |
| Erdgas und Fracking | Risiken für Grundwasser und Erdbeben, Verbot in Deutschland | [PDF](papers/Erdgas_Fracking_Research_Paper.pdf) | [PDF](papers/Erdgas_Fracking_Einfach_Erklaert.pdf) |
| Tiefseebergbau | Ökosysteme am Meeresboden und Abbaulizenzen | [PDF](papers/Tiefseebergbau_Research_Paper.pdf) | [PDF](papers/Tiefseebergbau_Einfach_Erklaert.pdf) |
| Batterie-Recycling | Rückgewinnungsquoten und Grenzen | [PDF](papers/Batterie_Recycling_Research_Paper.pdf) | [PDF](papers/Batterie_Recycling_Einfach_Erklaert.pdf) |
| Rohstoffgerechtigkeit | Umweltlasten, Nutzen und Lieferkettengesetz | [PDF](papers/Rohstoffgerechtigkeit_Research_Paper.pdf) | [PDF](papers/Rohstoffgerechtigkeit_Einfach_Erklaert.pdf) |
| Kleinwasserkraftwerk | Bauplan mit ESP32-Steuerung, Sicherheit, Kosten und Platine (Research paper in English) | [PDF](papers/Kleinwasserkraftwerk_Research_Paper.pdf) | [PDF](papers/Kleinwasserkraftwerk_Einfach_Erklaert.pdf) |
| Grüner Wasserstoff | Elektrolyse-Ziele, Kernnetz, Importe und Kosten | [PDF](papers/Gruener_Wasserstoff_Research_Paper.pdf) | [PDF](papers/Gruener_Wasserstoff_Einfach_Erklaert.pdf) |
| Phosphor | Abhängigkeit von Marokko und China, Recycling aus Klärschlamm | [PDF](papers/Phosphor_Research_Paper.pdf) | [PDF](papers/Phosphor_Einfach_Erklaert.pdf) |
| Sand und Kies | Warum Bausand knapp wird, Mekong-Delta und Recyclingbeton | [PDF](papers/Sand_Kies_Research_Paper.pdf) | [PDF](papers/Sand_Kies_Einfach_Erklaert.pdf) |
| Uran | Wismut-Erbe, Kasachstan und Niger, Uranfabriken nach dem Atomausstieg | [PDF](papers/Uran_Research_Paper.pdf) | [PDF](papers/Uran_Einfach_Erklaert.pdf) |

## Website

`index.html` lists the papers from `papers.json`. The "Easy explained" switch shows the simpler versions instead. The page is plain white or dark, following your system setting. "CRB" is top left, and the language menu works like plain: 20 built-in languages (`i18n.js`: interface text plus translated titles and topics of the papers) and any other language through Google Translate. The PDFs themselves are in German, except where `papers.json` says otherwise (`paperLang` / `easyLang`, e.g. `"en"`); the page then shows "in English" instead of "in German". When you add a paper, add its translated title and topic to `i18n.js` too (otherwise the German ones are shown).

## Adding a paper

1. Put the PDFs in `papers/`.
2. Add an entry to `papers.json`:

```json
{ "title": "…", "topic": "…", "paper": "papers/X.pdf", "easy": "papers/X_Easy.pdf" }
```

The HTML sources of papers made in this repo are in `papers/src/` (print to PDF with Edge or Chrome, no header/footer).

Leave out `easy` if there is no easy version yet. Add `"paperLang": "en"` (or `"easyLang"`) when a PDF is not in German.
