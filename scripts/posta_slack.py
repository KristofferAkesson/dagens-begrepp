#!/usr/bin/env python3
"""Postar dagens begrepp i Slack-kanalen.

Körs av GitHub Actions (.github/workflows/slack.yml) så att begreppet postas klockan 09.30 svensk
tid, både sommar och vinter. Dagens begrepp är det med dagens datum i svensk tid, samma regel som i
apparna, så Slack och apparna visar samma begrepp samma dag. Finns inget begrepp med dagens datum
postas ingenting.

    python3 scripts/posta_slack.py --prova                 visa meddelandet utan att posta
    python3 scripts/posta_slack.py --datum 2026-11-10 --prova
    SLACK_WEBHOOK_URL=… python3 scripts/posta_slack.py     posta
    python3 scripts/posta_slack.py --schema "30 7 * * *"   som den schemalagda körningen

GitHub anger scheman i UTC och känner inte till sommartid. Arbetsflödet schemaläggs därför både
07.30 och 08.30 UTC, och med --schema postar skriptet bara när den schemalagda tiden är 09.30 i
Stockholm den dagen: 07.30 UTC på sommaren och 08.30 UTC på vintern. Så postas begreppet en gång
per dag, även de dagar klockan ställs om.

Exakt klockslag: GitHub startar schemalagda körningar när det finns ledig kapacitet, ibland flera
timmar sent. Med --schemalagg postar skriptet därför inte själv. Det lägger i stället dagens och de
närmaste dagarnas begrepp som schemalagda meddelanden i Slack, och Slack postar dem exakt 09.30.
När innehållet har ändrats byts de schemalagda meddelandena ut, så att en rättelse följer med. Med
--bara-saknade (innehållet är oförändrat sedan förra körningen) läggs bara saknade dagar till.

    SLACK_BOT_TOKEN=… SLACK_KANAL=C0123… python3 scripts/posta_slack.py --schemalagg
    python3 scripts/posta_slack.py --schemalagg --prova     visa planen utan att anropa Slack

Webbadressen till kanalen läses från miljövariabeln SLACK_WEBHOOK_URL, och för schemaläggning
bot-token och kanalens id från SLACK_BOT_TOKEN och SLACK_KANAL. I GitHub ligger de som hemligheter
och variabler i repot. Skriptet använder bara Pythons standardbibliotek.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

TIDSZON = ZoneInfo("Europe/Stockholm")
UTC = dt.timezone.utc
#: Klockslaget då begreppet postas, i svensk tid.
POSTNINGSTID = dt.time(9, 30)
#: Hur många dagar framåt som schemaläggs, i dag inräknat. Står GitHub still några dagar har Slack
#: ändå begreppen. Slack tillåter schemaläggning upp till 120 dagar framåt.
DAGAR_FRAMAT = 7
#: Ett meddelande som ska postas inom så här kort tid rörs inte, så att det inte tas bort precis
#: när Slack håller på att posta det.
MARGINAL = dt.timedelta(minutes=10)
SLACK_API = "https://slack.com/api/"
EXEMPELTYP = {"verkligt": "Verkligt exempel", "illustrativt": "Illustrativt exempel"}
MANADER = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september",
           "oktober", "november", "december"]
VECKODAGAR = ["Måndag", "Tisdag", "Onsdag", "Torsdag", "Fredag", "Lördag", "Söndag"]


def schemalagd_tid(schema: str, nu: dt.datetime) -> dt.datetime | None:
    """Tidpunkten i svensk tid då en körning med cron-schemat `schema` (i UTC) var planerad,
    samma UTC-dygn som `nu`. Utgår från schemat och inte från när körningen faktiskt startade,
    eftersom GitHub kan starta schemalagda körningar flera minuter sent. `None` om schemat inte
    är en daglig tid som "30 7 * * *"."""
    delar = schema.split()
    if len(delar) != 5 or not delar[0].isdigit() or not delar[1].isdigit() or delar[2:] != ["*", "*", "*"]:
        return None
    dygn = nu.astimezone(UTC).date()
    planerad = dt.datetime(dygn.year, dygn.month, dygn.day, int(delar[1]), int(delar[0]), tzinfo=UTC)
    return planerad.astimezone(TIDSZON)


def ska_posta(schema: str, nu: dt.datetime) -> bool:
    """`True` om den schemalagda körningen motsvarar 09.30 i Stockholm med dagens tidsskillnad mot
    UTC. Av de två scheman som arbetsflödet har stämmer det för exakt ett varje dag."""
    tid = schemalagd_tid(schema, nu)
    return tid is not None and tid.timetz().replace(tzinfo=None) == POSTNINGSTID


def dagens_begrepp(fil: dict, idag: dt.date) -> dict | None:
    """Begreppet med dagens datum, annars None. Till skillnad från apparna postas inget äldre
    begrepp en dag som saknar eget, så att samma begrepp inte postas två gånger."""
    return next((b for b in fil.get("begrepp", []) if b.get("datum") == idag.isoformat()), None)


def _escape(text: str) -> str:
    """Slack tolkar &, < och > i mrkdwn."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def sokning(fraga: str) -> str:
    """Ett förslag under Läs vidare som Slack-länk till en Google-sökning med förslaget ifyllt."""
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(fraga)
    return f"<{url}|{_escape(fraga)}>"


def meddelande(b: dict, idag: dt.date) -> dict:
    """Ett Slack-meddelande med samma delar som korten i appen."""
    datum = f"{VECKODAGAR[idag.weekday()]} {idag.day} {MANADER[idag.month - 1]}"
    block: list[dict] = [
        {"type": "header", "text": {"type": "plain_text", "text": b["rubrik"][:150]}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": f"{_escape(b['omrade'])} · {datum}"}]},
        {"type": "section", "text": {"type": "mrkdwn", "text": _escape(b["brodtext"])}},
        {"type": "section", "text": {"type": "mrkdwn",
                                     "text": f"*{EXEMPELTYP.get(b.get('exempel_typ', ''), 'Exempel')}*\n{_escape(b['exempel'])}"}},
        # Slack tar bort tomma rader sist i ett block; det osynliga tecknet håller kvar en blankrad
        # mellan Kärnan och nyckelorden.
        {"type": "section", "text": {"type": "mrkdwn",
                                     "text": f":round_pushpin: *Kärnan:* {_escape(b['karnan'])}\n\u200b"}},
    ]
    detaljer = []
    if b.get("termer"):
        detaljer.append(f"*Nyckelord:* {_escape(', '.join(b['termer']))}")
    if b.get("las_vidare"):
        detaljer.append("*Läs vidare:* " + ", ".join(sokning(fraga) for fraga in b["las_vidare"]))
    if detaljer:
        block.append({"type": "context", "elements": [{"type": "mrkdwn", "text": t} for t in detaljer]})
    # `text` visas i notiser och där block inte kan visas.
    return {"text": f"Dagens begrepp: {b['rubrik']}", "blocks": block}


def posta(webhook: str, data: dict) -> None:
    begaran = urllib.request.Request(webhook, data=json.dumps(data).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(begaran, timeout=30) as svar:
        if svar.status != 200:
            raise RuntimeError(f"Slack svarade med felkod {svar.status}.")


def postningstid(dag: dt.date) -> dt.datetime:
    """09.30 svensk tid den dagen, med rätt tidsskillnad mot UTC även när klockan ställs om."""
    return dt.datetime.combine(dag, POSTNINGSTID, tzinfo=TIDSZON)


def plan(fil: dict, nu: dt.datetime, dagar: int = DAGAR_FRAMAT) -> list[tuple[dt.datetime, dict]]:
    """Begreppen som ska ligga schemalagda i Slack: (postningstid, begrepp) för i dag och de närmaste
    dagarna. Dagar utan begrepp hoppas över, liksom en postningstid som redan har passerat eller
    ligger inom MARGINAL."""
    idag = nu.astimezone(TIDSZON).date()
    planerade = []
    for steg in range(dagar):
        dag = idag + dt.timedelta(days=steg)
        tid = postningstid(dag)
        b = dagens_begrepp(fil, dag)
        if b is not None and tid > nu + MARGINAL:
            planerade.append((tid, b))
    return planerade


class SlackFel(RuntimeError):
    pass


def slack_anrop(token: str):
    """En funktion som anropar Slacks Web API med bot-token och returnerar svaret, eller kastar
    SlackFel. Testerna ersätter den med en låtsas-Slack."""
    def anropa(metod: str, data: dict) -> dict:
        begaran = urllib.request.Request(
            SLACK_API + metod, data=json.dumps(data).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json; charset=utf-8", "Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(begaran, timeout=30) as svar:
            svaret = json.loads(svar.read().decode("utf-8"))
        if not svaret.get("ok"):
            raise SlackFel(f"Slack svarade {svaret.get('error', 'okänt fel')} på {metod}.")
        return svaret
    return anropa


def schemalagda(anropa, kanal: str, fran: dt.datetime, till: dt.datetime) -> list[dict]:
    """Meddelanden som appen redan har schemalagt i kanalen mellan två tidpunkter."""
    meddelanden, cursor = [], None
    while True:
        data = {"channel": kanal, "oldest": str(int(fran.timestamp())), "latest": str(int(till.timestamp())),
                "limit": 100}
        if cursor:
            data["cursor"] = cursor
        svar = anropa("chat.scheduledMessages.list", data)
        meddelanden += svar.get("scheduled_messages", [])
        cursor = (svar.get("response_metadata") or {}).get("next_cursor")
        if not cursor:
            return meddelanden


def schemalagg(fil: dict, nu: dt.datetime, anropa, kanal: str, bara_saknade: bool = False) -> list[str]:
    """Lägger planens begrepp som schemalagda meddelanden i Slack, så att varje dag har exakt ett.

    Med `bara_saknade` (innehållet är oförändrat sedan förra körningen) läggs bara dagar utan
    meddelande till, och befintliga meddelanden rörs inte. Annars byts dagens meddelanden ut så att
    texten alltid är den senaste. Det nya meddelandet läggs in före det gamla tas bort, så att en dag
    aldrig står utan. Finns flera meddelanden för samma tid blir bara det nya kvar. Returnerar en rad
    per dag, för loggen."""
    planerade = plan(fil, nu)
    if not planerade:
        return []
    befintliga: dict[int, list[str]] = {}
    for m in schemalagda(anropa, kanal, planerade[0][0] - dt.timedelta(minutes=1),
                         planerade[-1][0] + dt.timedelta(minutes=1)):
        befintliga.setdefault(int(m.get("post_at", 0)), []).append(m["id"])

    rader = []
    for tid, b in planerade:
        post_at = int(tid.timestamp())
        gamla = befintliga.get(post_at, [])
        rad = f"{tid:%Y-%m-%d %H.%M}: {b['id']} ({b['rubrik']})"
        if bara_saknade and len(gamla) == 1:
            rader.append(f"{rad}, oförändrad")
            continue
        data = meddelande(b, tid.date())
        anropa("chat.scheduleMessage", {"channel": kanal, "post_at": post_at,
                                        "text": data["text"], "blocks": data["blocks"]})
        for mid in gamla:
            anropa("chat.deleteScheduledMessage", {"channel": kanal, "scheduled_message_id": mid})
        rader.append(f"{rad}, {'ersatt' if gamla else 'ny'}")
    return rader


def main(argv: list[str] | None = None, nu: dt.datetime | None = None, anropa=None) -> int:
    """`nu` är klockan i UTC och `anropa` en låtsas-Slack, båda för tester."""
    parser = argparse.ArgumentParser(description="Postar dagens begrepp i Slack.")
    parser.add_argument("--fil", default="begrepp.json")
    parser.add_argument("--datum", metavar="ÅÅÅÅ-MM-DD", help="annan dag än i dag, för att prova")
    parser.add_argument("--prova", action="store_true", help="skriv ut meddelandet i stället för att posta")
    parser.add_argument("--schema", metavar="CRON",
                        help="schemat som startade körningen (github.event.schedule); postar bara om det är 09.30 svensk tid")
    parser.add_argument("--bara-saknade", action="store_true",
                        help="med --schemalagg: innehållet är oförändrat, lägg bara till dagar som saknar meddelande")
    parser.add_argument("--schemalagg", action="store_true",
                        help=f"lägg dagens och de närmaste {DAGAR_FRAMAT} dagarnas begrepp som schemalagda meddelanden i Slack")
    args = parser.parse_args(argv)

    nu = nu or dt.datetime.now(UTC)
    if args.schemalagg:
        with open(args.fil, encoding="utf-8") as f:
            fil = json.load(f)
        if args.prova:
            planerade = plan(fil, nu)
            print(f"Skulle schemalägga {len(planerade)} begrepp:")
            for tid, b in planerade:
                print(f"  {tid:%Y-%m-%d %H.%M}: {b['id']} ({b['rubrik']})")
            return 0
        kanal = os.environ.get("SLACK_KANAL", "").strip()
        token = os.environ.get("SLACK_BOT_TOKEN", "").strip()
        if not kanal or not (token or anropa):
            print("FEL: SLACK_BOT_TOKEN och SLACK_KANAL behövs för att schemalägga.")
            return 1
        try:
            rader = schemalagg(fil, nu, anropa or slack_anrop(token), kanal, bara_saknade=args.bara_saknade)
        except SlackFel as fel:
            print(f"FEL: {fel}")
            return 1
        lage = "bara saknade dagar, innehållet är oförändrat" if args.bara_saknade else "alla dagar, innehållet kan ha ändrats"
        print(f"Schemaläggning i Slack ({lage}):" if rader else "Inget att schemalägga.")
        for rad in rader:
            print(f"  {rad}")
        return 0
    if args.schema:
        if not ska_posta(args.schema, nu):
            tid = schemalagd_tid(args.schema, nu)
            klockslag = tid.strftime("%H.%M") if tid else "okänd tid"
            print(f"Schemat \"{args.schema}\" motsvarar {klockslag} svensk tid i dag, inte 09.30. Inget postas.")
            return 0
        idag = schemalagd_tid(args.schema, nu).date()
    else:
        idag = nu.astimezone(TIDSZON).date()
    if args.datum:
        idag = dt.date.fromisoformat(args.datum)
    with open(args.fil, encoding="utf-8") as f:
        fil = json.load(f)

    b = dagens_begrepp(fil, idag)
    if b is None:
        print(f"Inget begrepp har datumet {idag}. Inget postas.")
        return 0

    data = meddelande(b, idag)
    if args.prova:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    webhook = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if not webhook:
        print("FEL: SLACK_WEBHOOK_URL saknas. Lägg den som hemlighet i repot.")
        return 1
    posta(webhook, data)
    print(f"Postade {b['id']} ({b['rubrik']}) för {idag}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
