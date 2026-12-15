# Dagens begrepp: innehåll

Här finns allt innehåll till appen Dagens begrepp för Mac och iPhone. Filen `begrepp.json` är originalet. Apparna hämtar den härifrån, så en ändring som har gått igenom valideringen når alla användare inom några minuter, utan att apparna behöver uppdateras.

Appens kod ligger i ett eget repo.

## Filer

| Fil | Innehåll |
| --- | --- |
| `begrepp.json` | Alla begrepp, ett per dag, i datumordning. |
| `scripts/validera.py` | Kontrollerar filen. Körs automatiskt vid varje ändring. |
| `scripts/posta_slack.py` | Schemalägger begreppen i Slack så att de postas exakt 09.30, eller postar via webhook. Körs av GitHub. |
| `scripts/test_skript.py` | Tester för de två skripten. |
| `.github/workflows/validera.yml` | Kör testerna och valideringen på GitHub, i varje pull request och vid push till main. |
| `.github/workflows/slack.yml` | Ser till att dagens begrepp postas i Slack klockan 09.30 och håller sig självt aktivt. |

## Så fungerar kalendariet

Varje begrepp har ett `datum`. Begreppet med dagens datum är dagens begrepp, för alla användare samtidigt. Kalendariet startade 2026-11-03 och har ett begrepp för varje dag, även helger. Dagens datum räknas i svensk tid, både i apparna och i valideringen.

**När kalendariet tar slut** visar apparna det senaste begreppet igen, tills ett nytt finns. Slack postar ingenting de dagarna, så att samma begrepp inte postas två gånger. Lägg därför till nya begrepp i god tid. Hur långt kalendariet räcker visar valideringen: den skriver ut det sista datumet.

Ett begrepp ser ut så här:

```json
{
  "id": "2026-q4-001",
  "datum": "2026-11-03",
  "omrade": "Varumärke och tillväxt",
  "rubrik": "Mental availability",
  "brodtext": "…",
  "exempel": "…",
  "exempel_typ": "illustrativt",
  "karnan": "…",
  "termer": ["…"],
  "las_vidare": ["…"],
  "period": "Månad 1",
  "granskad": "2026-10-17"
}
```

### Fälten

| Fält | Innehåll |
| --- | --- |
| `id` | Unikt id som aldrig ändras när begreppet väl har visats. Fortsätt den senaste serien med nästa lediga nummer. Just nu är serien `2027-q2-` följt av tre siffror. Id:t behöver inte följa datumordningen. |
| `datum` | Dagen begreppet visas, `ÅÅÅÅ-MM-DD`. |
| `omrade` | Ett av de sju områdena, stavat exakt så här: Varumärke och tillväxt, Strategi och affär, Kundinsikt och kundupplevelse, Kommunikation och presentation, Innovation och arbetsmetoder, Digitalt, data och AI, Regelverk och ansvar. Valideringen kontrollerar inte stavningen, och ett stavfel blir ett nytt område i apparna. |
| `rubrik` | Begreppets namn, kort. Hittills som mest 41 tecken. |
| `brodtext` | Förklaringen. Hittills 470–790 tecken. |
| `exempel` | Ett exempel på hur begreppet används i praktiken. Hittills 190–460 tecken. |
| `exempel_typ` | `verkligt` när exemplet handlar om ett verkligt företag eller en verklig händelse; då måste uppgifterna gå att belägga. Annars `illustrativt`, ett påhittat men realistiskt exempel. |
| `karnan` | Kärnan i en mening. |
| `termer` | Tre till fem nyckelord, oftast på engelska, som visas som Nyckelord. |
| `las_vidare` | Oftast två sökfraser, inte webbadresser. Slack gör dem till länkar till en Google-sökning. |
| `period` | Vilken del av kalendariet begreppet hör till: `Månad 1`, `Månad 2` och så vidare. En period är ungefär en månad av kalendariet, inte en kalendermånad. Fortsätt den sista perioden och börja en ny när den har ungefär 30 begrepp. |
| `granskad` | Datumet då någon senast kontrollerade begreppets fakta mot källor. Sätt inte dagens datum på ett begrepp som ingen har granskat. |

Överst i filen finns `schema_version` (alltid 4) och `innehallsversion`, ett datum som ändras vid varje publicering. Publiceras filen flera gånger samma dag läggs ett löpnummer till: `2026-11-03.2`, `2026-11-03.3` och så vidare upp till `.9`. Behövs fler publiceringar samma dag, använd morgondagens datum: `2026-11-04` är högre än `2026-11-03.9`. Apparna använder versionen för att avgöra vilken fil som är nyast.

## Regler

Valideringen stoppar en ändring om något av följande gäller:

1. Filen är inte giltig JSON eller följer inte schema 4.
2. Två begrepp har samma id eller samma datum.
3. Ett fält saknas eller är tomt. `exempel_typ` måste vara `verkligt` eller `illustrativt`.
4. Datumen har luckor eller ligger i fel ordning.
5. Ett begrepp vars datum har kommit har tagits bort eller fått nytt id eller nytt datum. Det gäller även dagens begrepp. Rättelser av texten är tillåtna.
6. Innehållet har ändrats men `innehallsversion` är densamma som förut, eller `innehallsversion` är lägre än förut. Versionen måste öka, eftersom apparna använder den för att avgöra vilken fil som är nyast: `2026-11-03` < `2026-11-03.2` < `2026-11-04`.
7. En text innehåller tankstreck som delar upp meningar (KAN:s skrivregler). Tankstreck i intervall, som 0–6, är tillåtna.
8. Två begrepp från samma område ligger på två dagar i rad. Bara par där den senare dagen ännu inte har kommit kontrolleras (räknat i svensk tid), eftersom ett par som redan har visats inte går att ändra. Byt plats med ett närliggande begrepp i samma period.

Begrepp med datum i framtiden får bytas ut eller tas bort fritt, eftersom ingen har sett dem än. Tänk då på att datumen fortfarande ska följa på varandra utan luckor och att samma område inte får hamna två dagar i rad.

## Lägga till nya begrepp

1. Lägg de nya begreppen sist i `begrepp.json`, med datum som fortsätter dagen efter det sista befintliga. Fyll i alla fält enligt tabellen under Fälten.
2. Lägg begreppen i en ordning där samma område aldrig hamnar två dagar i rad, inte heller mot det sista befintliga begreppet. Sprid gärna områdena jämnt.
3. Låt någon kontrollera fakta, särskilt i verkliga exempel och i begrepp om regelverk och AI, och sätt `granskad` till den dagen.
4. Ändra `innehallsversion` till dagens datum, eller lägg till ett löpnummer om filen redan har publicerats i dag.
5. Kör gärna valideringen själv innan du sparar (se Köra skripten själv).
6. Spara ändringen i repot, via GitHubs webbgränssnitt, GitHub Desktop eller Claude Code. Gör det gärna som en pull request.
7. Valideringen körs automatiskt. Är den grön kan ändringen gå in i `main`, och då når innehållet apparna inom några minuter.
8. Slack följer med automatiskt: kanalen får varje dags begrepp från samma fil.

Ändra alltid innehållet här först. Appen har en kopia av filen som reserv, men den läser alltid den här filen på `main`. En ändring som bara görs i appens kopia når ingen förrän nästa version av appen. När filen har publicerats här kopieras den till appen.

Rätta en text på samma sätt: ändra texten, uppdatera `innehallsversion` och spara.

## Köra skripten själv

Skripten behöver bara Python 3.9 eller senare, inga andra paket.

Validera filen:

```sh
python3 scripts/validera.py begrepp.json
```

Validera och jämför med versionen på `main`, som GitHub gör:

```sh
git fetch
python3 scripts/validera.py begrepp.json --foregaende origin/main
```

Kör testerna för skripten:

```sh
python3 -m unittest discover scripts
```

## Slack

Varje dag klockan 09.30 svensk tid, både sommar och vinter, postas dagens begrepp i Slack-kanalen. Det är begreppet med dagens datum i `begrepp.json`, samma som i apparna, så Slack och apparna visar alltid samma begrepp samma dag. En dag utan begrepp postas ingenting.

### Klockslaget

GitHub startar schemalagda körningar när det finns ledig kapacitet, inte på exakt tid. I december 2026 kom postningen därför ibland flera timmar sent, som mest 18.20. Därför postar arbetsflödet inte själv när repot har en Slack-bot. Var tredje timme lägger det i stället dagens och de närmaste sex dagarnas begrepp som **schemalagda meddelanden** i Slack, och Slack postar dem exakt 09.30 svensk tid, både sommar och vinter.

- Varje dag har exakt ett schemalagt meddelande. Är `innehallsversion` densamma som vid förra schemaläggningen läggs bara dagar utan meddelande till, till exempel den nya dagen sist i veckan, och befintliga meddelanden rörs inte. Har versionen ökat byts meddelandena ut, så att en rättelse i `begrepp.json` följer med till nästa postning. Vilken version som senast schemalagts sparas i GitHubs cache. En manuell körning byter alltid ut meddelandena.
- När ett meddelande byts ut läggs det nya in innan det gamla tas bort, så att en dag aldrig står utan.
- Ett meddelande som ska postas inom tio minuter rörs inte.
- Står GitHub still en eller flera dagar har Slack ändå begreppen för en vecka framåt.
- Två körningar arbetar aldrig samtidigt (`concurrency` i arbetsflödet), så samma dag kan inte få två meddelanden.
- Meddelanden som en bot har schemalagt syns inte i Slacks lista över schemalagda meddelanden. Vilka dagar som är schemalagda står i loggen för varje körning under fliken Actions.

**Utan Slack-bot**, till exempel innan den är inställd, postas begreppet som förut via webhooken. Arbetsflödet körs då 07.30 och 08.30 UTC, och skriptet postar bara i den körning som motsvarar 09.30 i Stockholm den dagen. GitHub kan starta körningen sent, och då kommer postningen lika sent.

### Arbetsflödet hålls aktivt

GitHub stänger av schemalagda arbetsflöden i publika repon efter 60 dagar utan aktivitet i repot. För att postningen inte ska tystna när ingen har ändrat något på ett tag har arbetsflödet ett tredje schema, den första varje månad klockan 04.00 UTC. Då kör jobbet **hall-aktivt**, som återaktiverar arbetsflödet via GitHubs API. Det är samma metod som det spridda verktyget keepalive-workflow använder för att hålla schemalagda arbetsflöden igång. GitHubs dokumentation beskriver inte uttryckligen att en återaktivering nollställer räkningen, så håll ett öga på fliken Actions de första månaderna. Jobbet behöver ingen hemlighet; det använder repots egen token med behörighet att hantera arbetsflöden.

Skulle arbetsflödet ändå ha stängts av syns det under fliken Actions. Välj **Posta i Slack** och **Enable workflow**.

Meddelandet har rubrik, område och datum, förklaringen, exemplet, Kärnan, nyckelord och läs vidare.

### Inställning, en gång

Webhook (krävs, används när ingen Slack-bot finns och vid manuell postning):

1. Skapa en inkommande webhook till kanalen i Slack (en Slack-app med Incoming Webhooks). Det kräver behörighet att lägga till appar i arbetsytan.
2. Lägg webbadressen som hemlighet i repot: Settings › Secrets and variables › Actions › New repository secret, med namnet `SLACK_WEBHOOK_URL`.
3. Stäng av det gamla flödet i Workflow Builder, så att begreppet inte postas två gånger.

Slack-bot (för postning exakt 09.30):

1. Öppna samma Slack-app på [api.slack.com/apps](https://api.slack.com/apps). Under **OAuth & Permissions › Scopes › Bot Token Scopes**, lägg till `chat:write`.
2. Välj **Reinstall to Workspace** (eller **Install to Workspace**) högst upp på samma sida och godkänn.
3. Kopiera **Bot User OAuth Token** (börjar med `xoxb-`) och lägg den som hemlighet i repot med namnet `SLACK_BOT_TOKEN`.
4. Bjud in appen till kanalen: skriv `/invite @appens namn` i kanalen.
5. Hämta kanalens id: högerklicka på kanalen, välj **Visa kanalinformation** (View channel details); id:t står längst ner och börjar med `C`. Lägg det som **variabel** (inte hemlighet) i repot: Settings › Secrets and variables › Actions › fliken Variables › New repository variable, med namnet `SLACK_KANAL`.
6. Prova: Actions › **Posta i Slack** › **Run workflow**, kryssa i "Schemalägg de närmaste dagarnas begrepp" och ta bort krysset för "Visa meddelandet i loggen utan att posta". Loggen visar vilka dagar som har schemalagts.

### Prova

Under fliken Actions, välj **Posta i Slack** och **Run workflow**. En manuell körning postar direkt, oavsett klockslag. Med rutan "Visa meddelandet i loggen utan att posta" ikryssad syns meddelandet bara i loggen. Det går också att välja en annan dag.

På egen dator:

```sh
python3 scripts/posta_slack.py --prova
python3 scripts/posta_slack.py --datum 2026-11-10 --prova
python3 scripts/posta_slack.py --schema "30 8 * * *" --prova
python3 scripts/posta_slack.py --schemalagg --prova
```

Den tredje visar vad den schemalagda körningen 08.30 UTC skulle göra i dag med webhook, och den sista vilka begrepp som skulle schemaläggas i Slack, utan att anropa Slack.

## Skyddsregel på main

Ändringar i `main` ska kräva att valideringen har gått igenom. Det ställs in en gång i GitHub:

1. Settings › Branches › Add branch ruleset (eller Add rule).
2. Gäller grenen `main`.
3. Slå på Require status checks to pass och välj kontrollen **validera**.
4. Slå gärna på Require a pull request before merging.

## Ansvar

Den som ansvarar för innehållet ser till att fakta stämmer. Begrepp om regelverk och AI faktagranskas varje halvår, och datumet för senaste granskningen står i `granskad`.
