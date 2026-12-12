# Security Policy

ha-timelimit is an unofficial hobby project. Security reports are welcome and are handled
as quickly as spare time allows.

## Supported Versions

Security fixes are provided only for the current state of the `main` branch and the latest
release. Please check that the issue still exists there before reporting it.

## Reporting a Vulnerability

**Please do not open a public issue.** Report it privately through GitHub instead:
[Report a vulnerability](https://github.com/leinich/ha-timelimit/security/advisories/new)

Helpful details include:

- the affected part (app or integration) and its version
- steps to reproduce
- the possible impact and, if known, a suggested fix

Please do not include real credentials, tokens, login codes or children's data, and redact
logs before sending them.

## What to Expect

1. Acknowledgement, usually within 7 days
2. Assessment, and feedback on whether the vulnerability is confirmed
3. A fix and a published security advisory, crediting you if you wish

Please do not disclose details until a fix is available, or until 90 days have passed
since your report, whichever comes first.

## Scope

**This project:**

- App packaging: `Dockerfile`, `run.sh`, `nginx.conf` and default settings
- The integration in `custom_components/timelimit`

**Other projects, please report there:**

- TimeLimit server, admin UI and Android app:
  [TimeLimit on Codeberg](https://codeberg.org/timelimit)
- Home Assistant: [Home Assistant security](https://www.home-assistant.io/security/)

If in doubt, feel free to report it here.

## Testing Guidelines

Please test only your own installations. Do not access other people's servers or data, and
do not run denial-of-service attacks against systems you do not own.

## Known Limitations

- While `mail_to_log` is enabled, login codes appear in the app log. Anyone who can read
  the log can reset a parent password.
- The integration stores a key derived from the parent password in Home Assistant. It is
  also included in backups and allows changes to the rules.

For advice on running the app securely, see the
[app documentation](https://github.com/leinich/ha-timelimit/blob/main/timelimit/DOCS.md#sicherheit)
(in German).
