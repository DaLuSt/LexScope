#!/usr/bin/env bash
# Alle browsertests, in drie delen naast elkaar. Samen zijn ze elke test, want elk deel sluit de
# vorige uit. BROWSER kiest de browser: chromium (zonder keuze), firefox of webkit.
uitvoer=$(mktemp -d)
groot="ouder or omvang or meting or zoek"
pytest -m browser -k "toegankelijk" > "$uitvoer/1" 2>&1 & een=$!
pytest -m browser -k "not toegankelijk and ($groot)" > "$uitvoer/2" 2>&1 & twee=$!
pytest -m browser -k "not toegankelijk and not ($groot)" > "$uitvoer/3" 2>&1 & drie=$!
mislukt=0
for deel in $een $twee $drie; do wait "$deel" || mislukt=1; done
cat "$uitvoer"/*
exit $mislukt
