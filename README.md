# RFC 5545 iCalendar Validator

Umfassender Validator für iCalendar-Daten gegen den RFC 5545 Standard.
Zero-dependency Python-Implementierung mit CLI, JSON-Ausgabe und Zabbix-Integration.

## Installation

```bash
pip install -e ".[dev]"
```

## Nutzung

```bash
rfc5545-validator calendar.ics                    # Datei validieren
rfc5545-validator https://example.com/feed.ics    # URL validieren
cat calendar.ics | rfc5545-validator -            # stdin
rfc5545-validator calendar.ics --format json      # JSON-Ausgabe
rfc5545-validator calendar.ics --format zabbix    # Zabbix-Modus (0/1/2)
```

## Tests

```bash
make test                  # 298 Tests
make coverage              # mit Coverage-Report (95%)
python -m pytest -v        # verbose
```

## Zabbix-Integration

UserParameter in `/etc/zabbix/zabbix_agentd.d/ical.conf`:
```ini
UserParameter=ical.validate[*],python3 -m rfc5545_validator "$1" --format zabbix 2>/dev/null
```

## Abgedeckte RFC-5545-Bereiche

| Modul | RFC | Prüfungen |
|---|---|---|
| `content_line.py` | §3.1 | Zeilenlänge, CRLF, Folding, Syntax |
| `parameters.py` | §3.2 | Alle 18 Parameter (CUTYPE, PARTSTAT, ENCODING, VALUE, ...) |
| `value_types.py` | §3.3 | Alle 14 Typen (DATE, DATE-TIME, DURATION, RECUR, ...) |
| `rrule.py` | §3.3.10 | FREQ, UNTIL/COUNT, BYDAY, BYWEEKNO, BYSETPOS, WKST, ... |
| `components.py` | §3.4–§3.6 | VCALENDAR, VEVENT, VTODO, VJOURNAL, VFREEBUSY, VTIMEZONE, VALARM |
| `semantics.py` | §3.8 | DTSTART<DTEND, REQUEST-STATUS, RECURRENCE-ID, SEQUENCE, ... |
| `validator.py` | Cross | UID-Eindeutigkeit, TZID-Referenzen, Content-Type |
