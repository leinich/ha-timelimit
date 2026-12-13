# Urheber- und Lizenzhinweise

ha-timelimit
Copyright (C) 2026 ha-timelimit contributors

Dieses Programm ist freie Software: Sie können es unter den Bedingungen der
GNU General Public License, Version 3, wie von der Free Software Foundation
veröffentlicht, weitergeben und/oder verändern. Es wird OHNE JEDE GEWÄHRLEISTUNG
bereitgestellt. Der vollständige Text steht in [LICENSE](LICENSE).

## TimeLimit

TimeLimit stammt von Jonas Lochmann. Dieses Projekt ist inoffiziell und steht in
keiner Verbindung zu ihm.

| Projekt | Lizenz | Verwendung hier |
|---|---|---|
| [TimeLimit-Server](https://codeberg.org/timelimit/timelimit-server), Copyright (C) 2019 - 2026 Jonas Lochmann | AGPL-3.0 | nicht enthalten; das `Dockerfile` lädt und baut den unveränderten Quellcode |
| [TimeLimit Server Admin UI](https://codeberg.org/timelimit/timelimit-server-ui), Copyright (C) 2020 - 2022 Jonas Lochmann | GPL-3.0 | nicht enthalten; das `Dockerfile` lädt und baut den unveränderten Quellcode |
| [TimeLimit für Android](https://codeberg.org/timelimit/timelimit-android), Copyright (C) 2019 - 2026 Jonas Lochmann | GPL-3.0 | `custom_components/timelimit/models.py` bildet die Berechnung von Restzeit und Status in Python nach (2026), Vorlage: `RemainingTime.kt`, `RemainingSessionDuration.kt`, `CategoryItselfHandling.kt` |

Wer ein fertig gebautes Docker-Image weitergibt, verbreitet damit auch den Server und die
Admin-Oberfläche und muss deren Lizenzen einhalten, also insbesondere die Lizenztexte
beilegen und den passenden Quellcode zugänglich machen.

## App-Symbol

`timelimit/icon.png`, `timelimit/logo.png` und die Bilder in
`custom_components/timelimit/brand/` sind aus dem Symbol der App
TimeLimit.io erstellt, Copyright (C) Jonas Lochmann, GPL-3.0, bezogen über
[F-Droid](https://f-droid.org/en/packages/io.timelimit.android.aosp.direct/).
Verkleinert und für die Logos um den Schriftzug „TimeLimit“ bzw. „TimeLimit Server“ ergänzt.
