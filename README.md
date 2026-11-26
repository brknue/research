# Research

Research papers as PDFs, each with an "easy explained" version.

| Topic | Research paper | Easy explained |
|---|---|---|
| Seltene Erden (rare earth elements) | [PDF](papers/Seltene_Erden_Research_Paper.pdf) | [PDF](papers/Seltene_Erden_Einfach_Erklaert.pdf) |

## Website

`index.html` lists the papers from `papers.json`. The "Easy explained" switch shows the simpler versions instead. The page is plain white or dark, following your system setting.

## Adding a paper

1. Put the PDFs in `papers/`.
2. Add an entry to `papers.json`:

```json
{ "title": "…", "topic": "…", "paper": "papers/X.pdf", "easy": "papers/X_Easy.pdf" }
```

Leave out `easy` if there is no easy version yet.
