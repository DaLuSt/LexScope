#!/usr/bin/env bash
# Voer een opdracht uit waarvan de uitvoer tekst van bronnen kan bevatten.
# GitHub leest regels als `::error::` als opdracht. Dat staat hier uit tot de geheime sleutel volgt.
sleutel=$(openssl rand -hex 16) || exit 1
echo "::stop-commands::$sleutel"
"$@" 2>&1
code=$?
printf '\n::%s::\n' "$sleutel"
exit "$code"
