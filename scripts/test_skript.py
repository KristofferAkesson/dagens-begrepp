"""Tester för validera.py och posta_slack.py. Körs med:

    python3 -m unittest discover scripts
"""

import copy
import datetime as dt
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))

import posta_slack  # noqa: E402
from validera import validera  # noqa: E402

IDAG = dt.date(2026, 11, 5)


# Testbegreppen växlar område, så att inget område förekommer två dagar i rad.
OMRADEN = ["Strategi och affär", "Varumärke och tillväxt", "Digitalt, data och AI"]


def begrepp(nr: int, datum: str) -> dict:
    return {"id": f"2026-q4-{nr:03d}", "datum": datum, "omrade": OMRADEN[(nr - 1) % len(OMRADEN)],
            "rubrik": f"Rubrik {nr}",
            "brodtext": "Brödtext.", "exempel": "Exempel.", "exempel_typ": "illustrativt", "karnan": "Kärnan.",
            "termer": ["term"], "las_vidare": ["sökord"], "period": "Månad 1", "granskad": "2026-10-17"}


def fil(antal: int = 5, start: dt.date = dt.date(2026, 11, 3)) -> dict:
    return {"app": "Dagens begrepp", "schema_version": 4, "innehallsversion": "2026-11-03",
            "begrepp": [begrepp(i + 1, (start + dt.timedelta(days=i)).isoformat()) for i in range(antal)]}


class ValideraTests(unittest.TestCase):
    def assertFel(self, data, text, foregaende=None):
        fel = validera(data, foregaende, IDAG)
        self.assertTrue(any(text in f for f in fel), f"Väntade fel med {text!r}, fick {fel}")

    def test_giltig_fil_godkanns(self):
        self.assertEqual(validera(fil(), None, IDAG), [])

    def test_medfoljande_fil_godkanns(self):
        import json
        sokvag = os.path.join(os.path.dirname(__file__), "..", "begrepp.json")
        with open(sokvag, encoding="utf-8") as f:
            # Dagens datum, som på GitHub: par som redan har visats räknas inte.
            self.assertEqual(validera(json.load(f), None), [])

    def test_fel_schemaversion(self):
        data = fil()
        data["schema_version"] = 3
        self.assertFel(data, "schema_version ska vara 4")

    def test_saknad_innehallsversion(self):
        data = fil()
        del data["innehallsversion"]
        self.assertFel(data, "innehallsversion")

    def test_innehallsversion_med_lopnummer(self):
        for version in ["2026-11-03.2", "2026-11-03.9"]:
            data = fil()
            data["innehallsversion"] = version
            self.assertEqual(validera(data, None, IDAG), [], version)
        for version in ["2026-11-03.1", "2026-11-03.10", "2026-11-03b", "3 november"]:
            data = fil()
            data["innehallsversion"] = version
            self.assertFel(data, "innehallsversion ska vara")

    def test_samma_id(self):
        data = fil()
        data["begrepp"][2]["id"] = data["begrepp"][0]["id"]
        self.assertFel(data, "samma id som begrepp 1")

    def test_samma_datum(self):
        data = fil()
        data["begrepp"][1]["datum"] = data["begrepp"][0]["datum"]
        self.assertFel(data, "samma datum som begrepp 1")

    def test_tomt_och_saknat_falt(self):
        data = fil()
        data["begrepp"][0]["karnan"] = "  "
        del data["begrepp"][1]["rubrik"]
        data["begrepp"][2]["termer"] = []
        self.assertFel(data, "\"karnan\" saknas eller är tomt")
        self.assertFel(data, "\"rubrik\" saknas eller är tomt")
        self.assertFel(data, "\"termer\" ska vara en lista")

    def test_okand_exempeltyp(self):
        data = fil()
        data["begrepp"][0]["exempel_typ"] = "påhittat"
        self.assertFel(data, "exempel_typ ska vara verkligt eller illustrativt")

    def test_ogiltigt_datum(self):
        data = fil()
        data["begrepp"][0]["datum"] = "2026-02-30"
        self.assertFel(data, "inte ett giltigt datum")

    def test_lucka_i_datum(self):
        data = fil()
        data["begrepp"][3]["datum"] = "2026-11-08"
        data["begrepp"][4]["datum"] = "2026-11-09"
        self.assertFel(data, "lucka i kalendariet, 2026-11-06 saknar begrepp")

    def test_fel_ordning(self):
        data = fil()
        data["begrepp"][1], data["begrepp"][2] = data["begrepp"][2], data["begrepp"][1]
        self.assertFel(data, "fel ordning")

    def test_tankstreck(self):
        for text in ["Det är viktigt – men svårt.", "Det är viktigt — men svårt.", "Det är viktigt - men svårt.",
                     "Ett ord–ord."]:
            data = fil()
            data["begrepp"][0]["brodtext"] = text
            self.assertFel(data, "tankstreck i \"brodtext\"")

    def test_intervall_och_bindestreck_ar_tillatna(self):
        data = fil()
        data["begrepp"][0]["brodtext"] = "Svar 0–6 och 9–10 i B2B-försäljning."
        self.assertEqual(validera(data, None, IDAG), [])

    # Jämförelse med föregående version

    def test_visat_begrepp_far_inte_tas_bort(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        del ny["begrepp"][1]
        for b, d in zip(ny["begrepp"][1:], ["2026-11-04", "2026-11-05", "2026-11-06"]):
            b["datum"] = d
        ny["innehallsversion"] = "2026-11-04"
        self.assertFel(ny, "2026-q4-002 (2026-11-04) har redan visats och får inte tas bort", gammal)

    def test_visat_begrepp_far_inte_byta_id(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][0]["id"] = "2026-q4-999"
        ny["innehallsversion"] = "2026-11-04"
        self.assertFel(ny, "2026-q4-001 (2026-11-03) har redan visats", gammal)

    def test_visat_begrepp_far_inte_byta_datum(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][0]["id"], ny["begrepp"][1]["id"] = ny["begrepp"][1]["id"], ny["begrepp"][0]["id"]
        ny["innehallsversion"] = "2026-11-04"
        self.assertFel(ny, "får inte byta datum", gammal)

    def test_dagens_begrepp_raknas_som_visat(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][2]["id"] = "2026-q4-ny"  # 2026-11-05 är idag
        ny["innehallsversion"] = "2026-11-04"
        self.assertFel(ny, "2026-q4-003", gammal)

    def test_textrattelse_i_visat_begrepp_ar_tillaten(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][0]["brodtext"] = "Rättad brödtext."
        ny["innehallsversion"] = "2026-11-04"
        self.assertEqual(validera(ny, gammal, IDAG), [])

    def test_framtida_begrepp_far_bytas_ut_och_tas_bort(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][3]["id"] = "2026-q4-ersattare"
        del ny["begrepp"][4]
        ny["innehallsversion"] = "2026-11-04"
        self.assertEqual(validera(ny, gammal, IDAG), [])

    def test_nya_begrepp_sist_ar_tillatna(self):
        gammal = fil()
        ny = fil(antal=7)
        ny["innehallsversion"] = "2026-11-04"
        self.assertEqual(validera(ny, gammal, IDAG), [])

    # MARK: Område två dagar i rad

    def test_samma_omrade_tva_framtida_dagar_i_rad_ar_fel(self):
        data = fil(5)  # 3–7 november, IDAG = 5 november
        data["begrepp"][4]["omrade"] = data["begrepp"][3]["omrade"]  # 6 och 7 november
        self.assertFel(data, "har samma område som dagen före")

    def test_samma_omrade_med_dagens_och_morgondagens_ar_fel(self):
        data = fil(5)
        data["begrepp"][3]["omrade"] = data["begrepp"][2]["omrade"]  # 5 (i dag) och 6 november
        self.assertFel(data, "2026-q4-004 (2026-11-06) har samma område")

    def test_samma_omrade_som_redan_visats_godkanns(self):
        data = fil(5)
        data["begrepp"][1]["omrade"] = data["begrepp"][0]["omrade"]  # 3 och 4 november, redan visade
        self.assertEqual(validera(data, None, IDAG), [])

    # MARK: Innehallsversion ökar

    def test_innehallsversion_far_inte_minska(self):
        gammal = fil()
        gammal["innehallsversion"] = "2026-11-05"
        ny = copy.deepcopy(gammal)
        ny["begrepp"][4]["brodtext"] = "Ny text."
        ny["innehallsversion"] = "2026-11-04"
        self.assertFel(ny, "är lägre än den föregående", gammal)

    def test_lopnummer_raknas_i_ordning(self):
        gammal = fil()
        gammal["innehallsversion"] = "2026-11-05.3"
        for version, ok in [("2026-11-05.2", False), ("2026-11-05", False), ("2026-11-05.4", True),
                            ("2026-11-06", True)]:
            ny = copy.deepcopy(gammal)
            ny["begrepp"][4]["brodtext"] = f"Text för {version}."
            ny["innehallsversion"] = version
            fel = validera(ny, gammal, IDAG)
            self.assertEqual(any("är lägre än" in f for f in fel), not ok, f"{version}: {fel}")

    def test_versionsnyckel(self):
        from validera import versionsnyckel
        self.assertLess(versionsnyckel("2026-11-03"), versionsnyckel("2026-11-03.2"))
        self.assertLess(versionsnyckel("2026-11-03.9"), versionsnyckel("2026-11-04"))

    def test_andrat_innehall_kraver_ny_innehallsversion(self):
        gammal = fil()
        ny = copy.deepcopy(gammal)
        ny["begrepp"][4]["rubrik"] = "Ny rubrik"
        self.assertFel(ny, "innehallsversion är oförändrad", gammal)

    def test_oforandrad_fil_ar_godkand(self):
        self.assertEqual(validera(fil(), fil(), IDAG), [])


def skriv_fil(mapp: str, data: dict) -> str:
    """Skriver en begrepp.json i en tillfällig mapp och returnerar sökvägen."""
    import json
    sokvag = os.path.join(mapp, "begrepp.json")
    with open(sokvag, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return sokvag


class PostaSlackTests(unittest.TestCase):
    def test_dagens_begrepp_efter_datum(self):
        data = fil(5)
        self.assertEqual(posta_slack.dagens_begrepp(data, dt.date(2026, 11, 5))["id"], "2026-q4-003")

    def test_inget_begrepp_en_dag_utan_datum(self):
        self.assertIsNone(posta_slack.dagens_begrepp(fil(5), dt.date(2026, 11, 20)))
        self.assertIsNone(posta_slack.dagens_begrepp(fil(5), dt.date(2026, 11, 2)))

    def test_meddelandet_har_kortens_delar(self):
        b = begrepp(1, "2026-11-03")
        b["brodtext"] = "Pris & värde <i> fokus."
        data = posta_slack.meddelande(b, dt.date(2026, 11, 3))
        text = json_text(data)
        self.assertEqual(data["text"], "Dagens begrepp: Rubrik 1")
        self.assertEqual(data["blocks"][0]["text"]["text"], "Rubrik 1")
        self.assertIn("Strategi och affär · Tisdag 3 november", text)
        self.assertIn("Pris &amp; värde &lt;i&gt; fokus.", text)
        self.assertIn("*Illustrativt exempel*", text)
        karnan = next(b["text"]["text"] for b in data["blocks"] if "Kärnan" in b.get("text", {}).get("text", ""))
        self.assertEqual(karnan, ":round_pushpin: *Kärnan:* Kärnan.\n\u200b")
        self.assertIn("*Nyckelord:* term", text)
        self.assertIn("*Läs vidare:* <https://www.google.com/search?q=s%C3%B6kord|sökord>", text)

    def test_las_vidare_blir_google_sokningar(self):
        self.assertEqual(posta_slack.sokning("Byron Sharp How Brands Grow"),
                         "<https://www.google.com/search?q=Byron+Sharp+How+Brands+Grow|Byron Sharp How Brands Grow>")
        # Tecken som Slack tolkar escapas i texten och kodas i adressen.
        self.assertEqual(posta_slack.sokning("A&B <test>"),
                         "<https://www.google.com/search?q=A%26B+%3Ctest%3E|A&amp;B &lt;test&gt;>")

    def test_prova_postar_inte(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(3))
            utdata = io.StringIO()
            with contextlib.redirect_stdout(utdata):
                kod = posta_slack.main(["--fil", sokvag, "--datum", "2026-11-04", "--prova"])
            self.assertEqual(kod, 0)
            self.assertIn("Rubrik 2", utdata.getvalue())

    def test_utan_webhook_ar_det_ett_fel(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(3))
            gammal = os.environ.pop("SLACK_WEBHOOK_URL", None)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(posta_slack.main(["--fil", sokvag, "--datum", "2026-11-04"]), 1)
            finally:
                if gammal is not None:
                    os.environ["SLACK_WEBHOOK_URL"] = gammal


class PostningstidTests(unittest.TestCase):
    """Två scheman i UTC, "30 7 * * *" och "30 8 * * *", men postning bara 09.30 svensk tid."""
    SOMMAR = "30 7 * * *"
    VINTER = "30 8 * * *"

    @staticmethod
    def klockan(datum: str, timme: int = 6, minut: int = 0) -> dt.datetime:
        return dt.datetime.fromisoformat(datum).replace(hour=timme, minute=minut, tzinfo=dt.timezone.utc)

    def test_sommartid_postar_0730_utc(self):
        nu = self.klockan("2027-07-01")
        self.assertTrue(posta_slack.ska_posta(self.SOMMAR, nu))
        self.assertFalse(posta_slack.ska_posta(self.VINTER, nu))
        self.assertEqual(posta_slack.schemalagd_tid(self.SOMMAR, nu).strftime("%H.%M"), "09.30")

    def test_vintertid_postar_0830_utc(self):
        nu = self.klockan("2027-01-15")
        self.assertFalse(posta_slack.ska_posta(self.SOMMAR, nu))
        self.assertTrue(posta_slack.ska_posta(self.VINTER, nu))
        self.assertEqual(posta_slack.schemalagd_tid(self.VINTER, nu).strftime("%H.%M"), "09.30")

    def test_dagen_sommartiden_borjar(self):
        # 28 mars 2027 ställs klockan fram klockan 02.00 svensk tid (01.00 UTC).
        self.assertTrue(posta_slack.ska_posta(self.VINTER, self.klockan("2027-03-27")))
        self.assertTrue(posta_slack.ska_posta(self.SOMMAR, self.klockan("2027-03-28")))
        self.assertFalse(posta_slack.ska_posta(self.VINTER, self.klockan("2027-03-28")))

    def test_dagen_sommartiden_slutar(self):
        # 25 oktober 2026 ställs klockan tillbaka klockan 03.00 svensk tid (01.00 UTC).
        self.assertTrue(posta_slack.ska_posta(self.SOMMAR, self.klockan("2026-10-24")))
        self.assertTrue(posta_slack.ska_posta(self.VINTER, self.klockan("2026-10-25")))
        self.assertFalse(posta_slack.ska_posta(self.SOMMAR, self.klockan("2026-10-25")))

    def test_exakt_en_postning_varje_dag_i_tva_ar(self):
        dag = dt.date(2026, 11, 5)
        while dag < dt.date(2028, 11, 5):
            nu = self.klockan(dag.isoformat())
            antal = sum(posta_slack.ska_posta(schema, nu) for schema in (self.SOMMAR, self.VINTER))
            self.assertEqual(antal, 1, f"{dag}: {antal} postningar")
            dag += dt.timedelta(days=1)

    def test_sen_korning_raknas_fran_schemat(self):
        # GitHub startade sommarkörningen en dryg timme sent; den ska ändå posta, en gång.
        sen = self.klockan("2027-07-01", timme=8, minut=40)
        self.assertTrue(posta_slack.ska_posta(self.SOMMAR, sen))
        self.assertFalse(posta_slack.ska_posta(self.VINTER, sen))

    def test_andra_scheman_postar_inte(self):
        nu = self.klockan("2027-07-01")
        for schema in ["0 4 1 * *", "30 7 * * 1-5", "", "trasigt"]:
            self.assertFalse(posta_slack.ska_posta(schema, nu), schema)

    def test_fel_schema_postar_inget_och_ar_inget_fel(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(5))
            gammal = os.environ.pop("SLACK_WEBHOOK_URL", None)
            utdata = io.StringIO()
            try:
                with contextlib.redirect_stdout(utdata):
                    kod = posta_slack.main(["--fil", sokvag, "--schema", self.SOMMAR],
                                           nu=self.klockan("2026-11-05", timme=7, minut=31))
            finally:
                if gammal is not None:
                    os.environ["SLACK_WEBHOOK_URL"] = gammal
            self.assertEqual(kod, 0)
            self.assertIn("motsvarar 08.30 svensk tid i dag, inte 09.30", utdata.getvalue())

    def test_ratt_schema_valjer_dagens_begrepp_i_svensk_tid(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(5))
            utdata = io.StringIO()
            with contextlib.redirect_stdout(utdata):
                kod = posta_slack.main(["--fil", sokvag, "--schema", self.VINTER, "--prova"],
                                       nu=self.klockan("2026-11-05", timme=8, minut=32))
            self.assertEqual(kod, 0)
            self.assertIn("Rubrik 3", utdata.getvalue())  # 5 november är det tredje begreppet

    def test_manuell_korning_utan_schema_postar_som_forut(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(5))
            utdata = io.StringIO()
            with contextlib.redirect_stdout(utdata):
                kod = posta_slack.main(["--fil", sokvag, "--prova"], nu=self.klockan("2026-11-04", timme=14))
            self.assertEqual(kod, 0)
            self.assertIn("Rubrik 2", utdata.getvalue())


class LatsasSlack:
    """Slacks schemalagda meddelanden i minnet, med samma tre metoder som skriptet anropar."""

    def __init__(self):
        self.meddelanden: dict[str, dict] = {}
        self.anrop: list[str] = []
        self._nasta = 0

    def __call__(self, metod: str, data: dict) -> dict:
        self.anrop.append(metod)
        if metod == "chat.scheduledMessages.list":
            fran, till = int(data["oldest"]), int(data["latest"])
            return {"ok": True, "scheduled_messages": [m for m in self.meddelanden.values()
                                                       if fran <= m["post_at"] <= till]}
        if metod == "chat.deleteScheduledMessage":
            del self.meddelanden[data["scheduled_message_id"]]
            return {"ok": True}
        if metod == "chat.scheduleMessage":
            self._nasta += 1
            mid = f"Q{self._nasta}"
            self.meddelanden[mid] = {"id": mid, "channel_id": data["channel"], "post_at": data["post_at"],
                                     "text": data["text"]}
            return {"ok": True, "scheduled_message_id": mid}
        raise AssertionError(metod)

    def tider(self) -> list[str]:
        return sorted(dt.datetime.fromtimestamp(m["post_at"], posta_slack.TIDSZON).strftime("%Y-%m-%d %H.%M")
                      for m in self.meddelanden.values())

    def texter(self) -> list[str]:
        return [m["text"] for m in sorted(self.meddelanden.values(), key=lambda m: m["post_at"])]


class SchemalaggTests(unittest.TestCase):
    """Med Slack-bot postar Slack själv exakt 09.30, oavsett när GitHub startar körningen."""

    @staticmethod
    def klockan(datum: str, timme: int, minut: int = 0) -> dt.datetime:
        return dt.datetime.fromisoformat(datum).replace(hour=timme, minute=minut, tzinfo=dt.timezone.utc)

    def test_postningstiden_ar_0930_svensk_tid_aret_runt(self):
        self.assertEqual(posta_slack.postningstid(dt.date(2027, 1, 15)).astimezone(dt.timezone.utc).hour, 8)
        self.assertEqual(posta_slack.postningstid(dt.date(2027, 7, 1)).astimezone(dt.timezone.utc).hour, 7)
        # Dagen sommartiden börjar respektive slutar.
        self.assertEqual(posta_slack.postningstid(dt.date(2027, 3, 28)).astimezone(dt.timezone.utc).hour, 7)
        self.assertEqual(posta_slack.postningstid(dt.date(2026, 10, 25)).astimezone(dt.timezone.utc).hour, 8)

    def test_schemalagger_i_dag_och_sex_dagar_till(self):
        slack = LatsasSlack()
        rader = posta_slack.schemalagg(fil(20), self.klockan("2026-11-05", 4), slack, "C1")
        self.assertEqual(len(rader), 7)
        self.assertEqual(slack.tider(), [f"2026-11-{d:02d} 09.30" for d in range(5, 12)])
        self.assertEqual(slack.texter()[0], "Dagens begrepp: Rubrik 3")  # 5 november

    def test_en_sen_korning_hoppar_over_dagens_tid_men_fyller_pa_framat(self):
        # GitHub startade 18.20 svensk tid: dagens begrepp är redan postat av Slack.
        slack = LatsasSlack()
        posta_slack.schemalagg(fil(60), self.klockan("2026-12-05", 17, 20), slack, "C1")
        self.assertEqual(slack.tider()[0], "2026-12-06 09.30")
        self.assertEqual(len(slack.tider()), 6)

    def test_rors_inte_strax_fore_postning(self):
        slack = LatsasSlack()
        posta_slack.schemalagg(fil(20), self.klockan("2026-11-05", 4), slack, "C1")
        dagens = next(m["id"] for m in slack.meddelanden.values() if m["text"].endswith("Rubrik 3"))
        # 09.25 svensk tid (08.25 UTC): dagens meddelande ligger kvar orört.
        posta_slack.schemalagg(fil(20), self.klockan("2026-11-05", 8, 25), slack, "C1")
        self.assertIn(dagens, slack.meddelanden)
        self.assertEqual(slack.tider().count("2026-11-05 09.30"), 1)

    def test_upprepade_korningar_ger_ett_meddelande_per_dag(self):
        slack = LatsasSlack()
        for timme in (0, 3, 6):
            posta_slack.schemalagg(fil(20), self.klockan("2026-11-05", timme, 17), slack, "C1")
        self.assertEqual(len(slack.tider()), 7)
        self.assertEqual(len(set(slack.tider())), 7)

    def test_en_rattelse_byter_ut_det_schemalagda_meddelandet(self):
        slack = LatsasSlack()
        data = fil(20)
        posta_slack.schemalagg(data, self.klockan("2026-11-05", 4), slack, "C1")
        data["begrepp"][3]["rubrik"] = "Rättad rubrik"  # 6 november
        posta_slack.schemalagg(data, self.klockan("2026-11-05", 7), slack, "C1")
        self.assertIn("Dagens begrepp: Rättad rubrik", slack.texter())
        self.assertNotIn("Dagens begrepp: Rubrik 4", slack.texter())

    def test_oforandrat_innehall_ror_inte_befintliga_men_fyller_pa(self):
        slack = LatsasSlack()
        posta_slack.schemalagg(fil(20), self.klockan("2026-11-05", 4), slack, "C1")
        fore = dict(slack.meddelanden)
        slack.anrop.clear()
        # Nästa dag: en ny dag har kommit in sist i veckan, resten är oförändrat.
        rader = posta_slack.schemalagg(fil(20), self.klockan("2026-11-06", 4), slack, "C1", bara_saknade=True)
        self.assertEqual(slack.anrop.count("chat.scheduleMessage"), 1)
        self.assertEqual(slack.anrop.count("chat.deleteScheduledMessage"), 0)
        for mid, m in fore.items():
            if m["post_at"] >= int(posta_slack.postningstid(dt.date(2026, 11, 6)).timestamp()):
                self.assertIn(mid, slack.meddelanden)
        self.assertEqual(sum(r.endswith("oförändrad") for r in rader), 6)
        self.assertTrue(rader[-1].endswith(", ny"))

    def test_nytt_meddelande_laggs_in_fore_det_gamla_tas_bort(self):
        slack = LatsasSlack()
        posta_slack.schemalagg(fil(3), self.klockan("2026-11-05", 4), slack, "C1")  # bara 5 november
        slack.anrop.clear()
        posta_slack.schemalagg(fil(3), self.klockan("2026-11-05", 5), slack, "C1")
        self.assertEqual(slack.anrop, ["chat.scheduledMessages.list", "chat.scheduleMessage",
                                       "chat.deleteScheduledMessage"])

    def test_dubbletter_stadas_bort(self):
        slack = LatsasSlack()
        tid = int(posta_slack.postningstid(dt.date(2026, 11, 5)).timestamp())
        for _ in range(2):
            slack("chat.scheduleMessage", {"channel": "C1", "post_at": tid, "text": "gammal"})
        for bara_saknade in (True, False):
            rader = posta_slack.schemalagg(fil(3), self.klockan("2026-11-05", 4), slack, "C1",
                                           bara_saknade=bara_saknade)
            self.assertEqual(slack.tider(), ["2026-11-05 09.30"])
            self.assertTrue(rader[0].endswith("ersatt"), rader)

    def test_dagar_utan_begrepp_schemalaggs_inte(self):
        slack = LatsasSlack()
        rader = posta_slack.schemalagg(fil(3), self.klockan("2026-11-04", 4), slack, "C1")  # 3–5 nov
        self.assertEqual(slack.tider(), ["2026-11-04 09.30", "2026-11-05 09.30"])
        self.assertEqual(len(rader), 2)

    def test_main_utan_token_ar_ett_fel_och_prova_anropar_inte_slack(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(20))
            sparade = {k: os.environ.pop(k, None) for k in ("SLACK_BOT_TOKEN", "SLACK_KANAL")}
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(posta_slack.main(["--fil", sokvag, "--schemalagg"],
                                                      nu=self.klockan("2026-11-05", 4)), 1)
                utdata = io.StringIO()
                with contextlib.redirect_stdout(utdata):
                    kod = posta_slack.main(["--fil", sokvag, "--schemalagg", "--prova"],
                                           nu=self.klockan("2026-11-05", 4))
            finally:
                for k, v in sparade.items():
                    if v is not None:
                        os.environ[k] = v
            self.assertEqual(kod, 0)
            self.assertIn("Skulle schemalägga 7 begrepp", utdata.getvalue())
            self.assertIn("2026-11-05 09.30: 2026-q4-003", utdata.getvalue())

    def test_main_schemalagger_med_kanal_och_slack(self):
        import contextlib
        import io
        slack = LatsasSlack()
        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(20))
            gammal = os.environ.get("SLACK_KANAL")
            os.environ["SLACK_KANAL"] = "C1"
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    kod = posta_slack.main(["--fil", sokvag, "--schemalagg"], nu=self.klockan("2026-11-05", 4),
                                           anropa=slack)
            finally:
                if gammal is None:
                    os.environ.pop("SLACK_KANAL")
                else:
                    os.environ["SLACK_KANAL"] = gammal
        self.assertEqual(kod, 0)
        self.assertEqual(len(slack.tider()), 7)

    def test_slackfel_ger_felkod(self):
        import contextlib
        import io

        def trasig(metod, data):
            raise posta_slack.SlackFel("Slack svarade not_in_channel på chat.scheduleMessage.")

        with tempfile.TemporaryDirectory() as mapp:
            sokvag = skriv_fil(mapp, fil(20))
            os.environ["SLACK_KANAL"] = "C1"
            utdata = io.StringIO()
            try:
                with contextlib.redirect_stdout(utdata):
                    kod = posta_slack.main(["--fil", sokvag, "--schemalagg"], nu=self.klockan("2026-11-05", 4),
                                           anropa=trasig)
            finally:
                os.environ.pop("SLACK_KANAL")
        self.assertEqual(kod, 1)
        self.assertIn("not_in_channel", utdata.getvalue())


def json_text(data: dict) -> str:
    import json
    return json.dumps(data, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
