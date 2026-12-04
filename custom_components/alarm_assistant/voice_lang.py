"""Sentences and replies for voice commands without an AI.

Sentences use the Home Assistant sentence template syntax:
(a|b) is a choice, [a] is optional and {slot} matches any words.
Within a language the first matching sentence wins, so the order of the
actions below matters.
"""

from __future__ import annotations

ALARM_ACTIONS = ("stop", "snooze", "next", "list", "delete_all", "delete", "set")
# Registered while timers are on. They take precedence over the built-in
# timer sentences of Home Assistant.
TIMER_ACTIONS = ("timer_cancel", "timer_status", "timer_set")
# A plain "stop" while an alarm or timer rings. Only registered while
# something rings, otherwise "stop" stays with Home Assistant (media).
RING_STOP = "ring_stop"

SENTENCES: dict[str, dict[str, list[str]]] = {
    "en": {
        "ring_stop": [
            "(stop|stop it|enough|quiet|be quiet|silence|shut up|turn it off|off|dismiss|cancel|ok stop|okay stop)",
        ],
        "timer_cancel": [
            "(cancel|stop|delete|remove|end|clear|turn off) [the|my|that] timer",
            "(cancel|stop|delete|remove|end|clear|turn off) [all] [of] [the|my] timers",
            "(cancel|stop|delete|remove|end|turn off) [the|my] {name} timer",
        ],
        "timer_status": [
            "how (much time|long) is left [on] [the|my] (timer|timers)",
            "how (much time|long) (does|do) [the|my] (timer|timers) have left",
            "how long (until|till) [the|my] timer (is done|goes off|ends|rings)",
            "(what's|what is|check) [the|my] timer [status]",
            "time left [on] [the|my] (timer|timers)",
            "how (much time|long) is left on [the|my] {name} timer",
        ],
        "timer_set": [
            "(set|start|create|make|add) [me] [a|an|the] [new] timer (for|of|on) {duration}",
            "(set|start|create|make|add) [me] (a|an) {duration} timer",
            "(set|start|create|make|add) [me] [a|an|the] [new] {name} timer (for|of|on) {duration}",
            "timer (for|of) {duration}",
        ],
        "stop": [
            "(stop|dismiss|silence|end|turn off|shut off) [the|my|that] alarm[s]",
            "alarm (off|stop)",
            "(i am|i'm|im) (up|awake)",
        ],
        "snooze": [
            "snooze [the|my] [alarm]",
            "snooze [the|my] [alarm] (for|by) {minutes}",
            "{minutes} more minutes",
        ],
        "next": [
            "(when|what time) (is|does) [my|the] next alarm [set for|go off|ring|going off]",
            "(when|what time) (is|does) my alarm [set for|go off|ring|going off]",
            "what is my next alarm",
            "when will my [next] alarm (go off|ring)",
        ],
        "list": [
            "(what|which) alarms (are|do i have|have i got) [set]",
            "(list|show|tell me) [me] [all] [of] [my|the] alarms",
            "(do i have|are there|have i got) [any] alarms [set]",
        ],
        "delete_all": [
            "(delete|remove|cancel|clear) all [of] [my|the] alarms",
            "(delete|remove|cancel|clear) [my|the] alarms",
        ],
        "delete": [
            "(delete|remove|cancel) [my|the] alarm",
            "(delete|remove|cancel) [my|the] alarm {query}",
            "(delete|remove|cancel) [my|the] {query} alarm",
        ],
        "set": [
            "(set|create|make|add|schedule) [me] [an|a|my|the] [new] alarm [clock] {when}",
            "wake me [up] {when}",
            "alarm (for|at) {when}",
        ],
    },
    "de": {
        "ring_stop": [
            "(stopp|stop|halt|aus|ruhe|hör auf|schluss|genug|aufhören|abbrechen|ausschalten|mach aus|sei still|still|es reicht|okay stopp|ok stopp)",
        ],
        "timer_cancel": [
            "(stopp|stop|stoppe|beende|lösch|lösche|entfern|entferne|brich|breche) [den|meinen|die|meine|alle] [meine] Timer [ab]",
            "Timer (abbrechen|stoppen|löschen|beenden|aus|ausschalten)",
            "(schalt|schalte|mach|mache) [den] Timer aus",
            "(stopp|stop|stoppe|beende|lösch|lösche|brich) [den|meinen] {name} Timer [ab]",
        ],
        "timer_status": [
            "wie (lange|viel Zeit) (läuft|dauert|hat) [der|mein] Timer noch",
            "wie viel Zeit (ist|bleibt) [noch] (auf dem|beim|im) Timer",
            "wie lange noch",
            "wie (lange|viel Zeit) (läuft|dauert|hat) [der|mein] {name} Timer noch",
        ],
        "timer_set": [
            "(stell|stelle|setz|setze|start|starte|mach|mache|erstell|erstelle) [mir] [bitte] [einen|den|ein|eine] [neuen] Timer (auf|für|über|von) {duration}",
            "(stell|stelle|setz|setze|start|starte|mach|mache|erstell|erstelle) [mir] [bitte] [einen|ein] {duration} Timer",
            "(stell|stelle|setz|setze|start|starte|mach|mache|erstell|erstelle) [mir] [bitte] [einen|den|ein|eine] {name} Timer (auf|für|über|von) {duration}",
            "Timer (auf|für|über) {duration}",
        ],
        "stop": [
            "(stopp|stop|stoppe|beende) [den] (Wecker|Alarm)",
            "(Wecker|Alarm) (aus|stopp|stop|beenden|ausschalten|ausmachen)",
            "(schalt|schalte|mach|mache) [den] (Wecker|Alarm) aus",
            "ich bin (wach|auf)",
        ],
        "snooze": [
            "(schlummern|schlummer|snooze)",
            "(Wecker|Alarm) (schlummern|snoozen)",
            "(schlummern|schlummer|snooze) [für] {minutes}",
            "noch {minutes} Minuten",
            "lass mich [noch] {minutes} Minuten schlafen",
        ],
        "next": [
            "wann (klingelt|geht) [mein|der] (nächster|nächste) Wecker [los]",
            "wann (klingelt|geht) (mein|der) Wecker [los]",
            "(wann|was) ist mein nächster Wecker",
            "(für|auf) wann ist [mein] [nächster] Wecker gestellt",
        ],
        "list": [
            "welche Wecker (sind|habe ich|hab ich) [gestellt|aktiv]",
            "(zeig|zeige|nenn|nenne|liste) [mir] [alle] [meine] Wecker [auf]",
            "(habe|hab) ich [einen|irgendwelche|welche] Wecker [gestellt]",
            "was für Wecker (sind|habe ich|hab ich) [gestellt]",
        ],
        "delete_all": [
            "(lösch|lösche|entfern|entferne) alle [meine] Wecker",
        ],
        "delete": [
            "(lösch|lösche|entfern|entferne) [den|meinen] Wecker",
            "(lösch|lösche|entfern|entferne) [den|meinen] Wecker {query}",
            "(lösch|lösche|entfern|entferne) [den|meinen] {query} Wecker",
        ],
        "set": [
            "(stell|stelle|setz|setze|erstell|erstelle|mach|mache) [mir] [bitte] [einen|den|meinen] [neuen] (Wecker|Alarm) {when}",
            "(weck|wecke) mich [bitte] {when}",
            "(Wecker|Alarm) (für|auf|um) {when}",
            "ich (will|möchte|muss) {when} (aufstehen|geweckt werden)",
        ],
    },
    "es": {
        "ring_stop": [
            "(para|parar|detente|detener|basta|silencio|apaga|apágalo|apagalo|stop|cállate|callate|ya está|ya esta|vale ya)",
        ],
        "timer_cancel": [
            "(cancela|para|detén|deten|detener|borra|elimina|quita|apaga) [el|mi] temporizador",
            "(cancela|para|detén|deten|borra|elimina|quita|apaga) [todos] [los|mis] temporizadores",
            "(cancela|para|detén|deten|borra|elimina|quita|apaga) [el|mi] temporizador (de|del) {name}",
        ],
        "timer_status": [
            "(cuánto|cuanto) [tiempo] (queda|le queda|falta|le falta) [al|en el|del|para el] [temporizador|temporizadores]",
        ],
        "timer_set": [
            "(pon|ponme|programa|prográmame|programame|crea|créame|creame|activa|inicia|empieza|configura) [un] [nuevo] temporizador (de|para|por|a) {duration}",
            "temporizador (de|para|por) {duration}",
        ],
        "stop": [
            "(para|apaga|detén|deten|detener|parar|apagar|silencia|quita) [la] alarma",
            "ya estoy (despierto|despierta)",
        ],
        "snooze": [
            "(pospón|pospon|posponer|aplaza) [la] [alarma]",
            "(pospón|pospon|posponer|aplaza) [la] [alarma] [por|durante] {minutes}",
            "{minutes} minutos más",
        ],
        "next": [
            "(a qué hora|a que hora|cuándo|cuando) suena [mi|la] (próxima|proxima|siguiente) alarma",
            "(a qué hora|a que hora|cuándo|cuando) suena mi alarma",
            "(cuál|cual) es mi (próxima|proxima|siguiente) alarma",
        ],
        "list": [
            "(qué|que|cuáles|cuales) alarmas (tengo|hay) [puestas|programadas|activas]",
            "(dime|muéstrame|muestrame|enumera) [todas] [mis|las] alarmas",
            "tengo [alguna] (alarma|alarmas) [puesta|puestas|programada|programadas]",
        ],
        "delete_all": [
            "(borra|elimina|quita|cancela) todas [mis|las] alarmas",
        ],
        "delete": [
            "(borra|elimina|cancela) [la|mi] alarma",
            "(borra|elimina|quita|cancela) [la|mi] alarma {query}",
        ],
        "set": [
            "(pon|ponme|programa|prográmame|programame|crea|créame|creame|configura|activa|añade) [una] [nueva] alarma {when}",
            "(despiértame|despiertame) {when}",
            "(quiero|necesito) (despertarme|levantarme) {when}",
            "alarma (para|a) {when}",
        ],
    },
    "fr": {
        "ring_stop": [
            "(stop|arrête|arrete|arrêtez|arretez|ça suffit|ca suffit|silence|tais toi|tais-toi|coupe|éteins|eteins|chut)",
        ],
        "timer_cancel": [
            "(annule|annulez|arrête|arrete|arrêtez|arretez|stop|stoppe|supprime|supprimez|coupe|éteins|eteins) (le minuteur|mon minuteur|le timer|mon timer|les minuteurs|mes minuteurs|tous les minuteurs|les timers|mes timers)",
        ],
        "timer_status": [
            "combien de temps (reste t il|reste-t-il|il reste|reste) [sur|au|pour] [le|mon] (minuteur|timer)",
            "(où|ou) en est (le|mon) (minuteur|timer)",
        ],
        "timer_set": [
            "(mets|mettez|lance|lancez|démarre|demarre|démarrez|demarrez|règle|regle|réglez|reglez|programme|programmez|crée|cree|créez|creez) [moi|-moi] [un] [nouveau] (minuteur|timer) (de|pour|sur) {duration}",
            "(mets-moi|lance-moi|règle-moi|regle-moi) [un] (minuteur|timer) (de|pour|sur) {duration}",
            "(minuteur|timer) (de|pour) {duration}",
        ],
        "stop": [
            "(arrête|arrete|arrêtez|arretez|stop|stoppe|coupe|coupez|éteins|eteins) (l'alarme|le réveil|le reveil|la sonnerie|mon réveil|mon reveil|mon alarme)",
            "(alarme|réveil|reveil) (stop|off)",
            "je suis (réveillé|reveille|réveillée|reveillee|debout)",
        ],
        "snooze": [
            "(répète|repete|répéter|repeter|reporte|reportez|rappelle|snooze) [l'alarme|le réveil|le reveil]",
            "(répète|repete|reporte|reportez|rappelle) [l'alarme|le réveil|le reveil] (dans|de|pour) {minutes}",
            "encore {minutes} minutes",
        ],
        "next": [
            "(quand|à quelle heure|a quelle heure) sonne (ma prochaine alarme|mon prochain réveil|mon prochain reveil|mon alarme|mon réveil|mon reveil)",
            "(quelle est|c'est quand) ma prochaine alarme",
        ],
        "list": [
            "quelles alarmes (ai je|ai-je|j'ai) [programmées|programmees|réglées|reglees]",
            "(liste|montre moi|montre-moi|donne moi|donne-moi|dis moi|dis-moi) [toutes] [mes|les] alarmes",
            "(est ce que j'ai|est-ce que j'ai|ai je|ai-je) [des] alarmes",
        ],
        "delete_all": [
            "(supprime|supprimez|efface|effacez|annule|annulez|enlève|enleve) toutes [mes|les] alarmes",
        ],
        "delete": [
            "(supprime|supprimez|efface|effacez|annule|annulez) (l'alarme|mon alarme|le réveil|le reveil|mon réveil|mon reveil)",
            "(supprime|supprimez|efface|effacez|annule|annulez) (l'alarme|mon alarme|le réveil|le reveil|mon réveil|mon reveil) {query}",
        ],
        "set": [
            "(mets|mettez|règle|regle|réglez|reglez|programme|programmez|crée|cree|créez|creez|ajoute|ajoutez) [moi|-moi] (une alarme|un réveil|un reveil|l'alarme|le réveil|le reveil|mon réveil|mon reveil) {when}",
            "(réveille|reveille|réveillez|reveillez) moi {when}",
            "(réveille-moi|reveille-moi|réveillez-moi|reveillez-moi) {when}",
            "alarme (à|a|pour) {when}",
        ],
    },
    "it": {
        "ring_stop": [
            "(stop|ferma|fermati|basta|silenzio|spegni|zitto|zitta|smettila|ok basta)",
        ],
        "timer_cancel": [
            "(cancella|ferma|stoppa|stop|elimina|annulla|togli|spegni|disattiva) [il|i] [mio|miei] timer",
            "(cancella|ferma|stoppa|elimina|annulla|togli|spegni) tutti i [miei] timer",
        ],
        "timer_status": [
            "quanto (tempo manca|manca|resta|tempo resta) [al|sul|del|nel] [mio] timer",
            "quanto manca",
        ],
        "timer_set": [
            "(imposta|metti|avvia|crea|programma|aggiungi|impostami|mettimi|fai partire) [un] [nuovo] timer (di|per|da) {duration}",
            "timer (di|per|da) {duration}",
        ],
        "stop": [
            "(ferma|spegni|stop|stoppa|disattiva|basta) [la] sveglia",
            "sveglia (stop|off)",
            "sono (sveglio|sveglia)",
        ],
        "snooze": [
            "(posticipa|rimanda|ritarda|snooze) [la] [sveglia]",
            "(posticipa|rimanda|ritarda) [la] [sveglia] (di|per|tra) {minutes}",
            "altri {minutes} minuti",
        ],
        "next": [
            "(quando|a che ora) suona [la] [mia] prossima sveglia",
            "(quando|a che ora) suona la [mia] sveglia",
            "(qual è|qual e|quale è) la [mia] prossima sveglia",
        ],
        "list": [
            "(quali|che) sveglie (ho|ci sono) [impostate|attive]",
            "(elenca|mostrami|dimmi) [tutte] [le] [mie] sveglie",
            "ho [delle|qualche] sveglie [impostate]",
        ],
        "delete_all": [
            "(cancella|elimina|rimuovi|togli) tutte [le] [mie] sveglie",
        ],
        "delete": [
            "(cancella|elimina|rimuovi) [la] [mia] sveglia",
            "(cancella|elimina|rimuovi|togli) [la] [mia] sveglia {query}",
        ],
        "set": [
            "(imposta|metti|crea|programma|aggiungi|impostami|mettimi) [una] [nuova] sveglia {when}",
            "(svegliami|sveglia mi) {when}",
            "sveglia (per|alle|alla) {when}",
        ],
    },
}

TEXTS: dict[str, dict] = {
    "en": dict(
        your_alarm="Your alarm",
        named_alarm="The alarm {name}",
        set="{alarm} rings {when} {at}.",
        no_speaker=" No speaker is set up for it yet, so choose a default speaker in the settings.",
        bad_time="Sorry, I didn't get the time. Say for example: set an alarm for 7:30.",
        invalid_time="{text} is not a valid time.",
        single_day="I can set an alarm for the next time or for days that repeat. Say for example: set an alarm every {day} at 7.",
        list_none="You have no alarms set.",
        list_one="You have one alarm: {items}.",
        list_many="You have {count} alarms: {items}.",
        next="Your next alarm rings {when} {at}.",
        next_named="Your next alarm, {name}, rings {when} {at}.",
        deleted_one="Alarm {at} deleted.",
        deleted_named="Alarm {name} deleted.",
        deleted_many="Deleted {count} alarms.",
        deleted_single="Deleted 1 alarm.",
        not_found="I couldn't find an alarm for \"{query}\". {list}",
        which="{list} Which one should I delete? Say for example: delete the alarm {at}.",
        stopped="Alarm stopped.",
        stopped_many="Stopped {count} alarms.",
        not_ringing="No alarm is ringing.",
        snoozed="Okay, I'll ring again in {minutes} minutes.",
        bad_minutes="Sorry, I didn't get how many minutes.",
        not_loaded="The alarm assistant is not ready yet.",
        error="Sorry, something went wrong with the alarm.",
        default_name="Alarm",
        all_words=["all", "all of them", "everything", "every alarm"],
        days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        every="every {days}",
        every_day="every day",
        weekdays="on weekdays",
        weekends="on weekends",
        today="today",
        tomorrow="tomorrow",
        on_day="on {day}",
        joiner="and",
        time_preps=["for", "at"],
        timer_default_name="Timer",
        timer_set="Timer for {duration} started.",
        timer_set_named="{name} timer for {duration} started.",
        bad_duration="Sorry, I didn't get how long. Say for example: set a timer for 5 minutes.",
        timer_none="No timer is running.",
        timer_cancelled="Timer cancelled.",
        timers_cancelled="Cancelled {count} timers.",
        timer_not_found="I couldn't find a {name} timer.",
        timer_left="{left} left.",
        timer_left_named="The {name} timer has {left} left.",
        timers_left="{count} timers are running: {items}.",
        timer_stopped="Timer stopped.",
        units=(("1 hour", "{n} hours"), ("1 minute", "{n} minutes"), ("1 second", "{n} seconds")),
        name_fillers=["me", "a", "an", "the", "my", "new"],
    ),
    "de": dict(
        your_alarm="Dein Wecker",
        named_alarm="Der Wecker {name}",
        set="{alarm} klingelt {when} {at}.",
        no_speaker=" Dafür ist noch kein Lautsprecher eingerichtet. Wähle in den Einstellungen einen Standard-Lautsprecher.",
        bad_time="Ich habe die Uhrzeit nicht verstanden. Sag zum Beispiel: stell einen Wecker für halb acht.",
        invalid_time="{text} ist keine gültige Uhrzeit.",
        single_day="Ich kann einen Wecker für das nächste Mal oder für feste Wochentage stellen. Sag zum Beispiel: stell einen Wecker jeden {day} um 7 Uhr.",
        list_none="Du hast keine Wecker gestellt.",
        list_one="Du hast einen Wecker: {items}.",
        list_many="Du hast {count} Wecker: {items}.",
        next="Dein nächster Wecker klingelt {when} {at}.",
        next_named="Dein nächster Wecker, {name}, klingelt {when} {at}.",
        deleted_one="Wecker {at} gelöscht.",
        deleted_named="Wecker {name} gelöscht.",
        deleted_many="{count} Wecker gelöscht.",
        deleted_single="1 Wecker gelöscht.",
        not_found="Ich habe keinen Wecker für „{query}“ gefunden. {list}",
        which="{list} Welchen soll ich löschen? Sag zum Beispiel: lösche den Wecker {at}.",
        stopped="Wecker gestoppt.",
        stopped_many="{count} Wecker gestoppt.",
        not_ringing="Gerade klingelt kein Wecker.",
        snoozed="Okay, ich klingle in {minutes} Minuten wieder.",
        bad_minutes="Ich habe nicht verstanden, wie viele Minuten.",
        not_loaded="Der Wecker-Assistent ist noch nicht bereit.",
        error="Beim Wecker ist leider etwas schiefgelaufen.",
        default_name="Wecker",
        all_words=["alle", "alles"],
        days=["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
        every="jeden {days}",
        every_day="jeden Tag",
        weekdays="an Werktagen",
        weekends="am Wochenende",
        today="heute",
        tomorrow="morgen",
        on_day="am {day}",
        joiner="und",
        time_preps=["für", "um", "auf"],
        timer_default_name="Timer",
        timer_set="Timer für {duration} gestartet.",
        timer_set_named="Timer {name} für {duration} gestartet.",
        bad_duration="Ich habe nicht verstanden, wie lange. Sag zum Beispiel: stell einen Timer auf 5 Minuten.",
        timer_none="Gerade läuft kein Timer.",
        timer_cancelled="Timer abgebrochen.",
        timers_cancelled="{count} Timer abgebrochen.",
        timer_not_found="Ich habe keinen Timer {name} gefunden.",
        timer_left="Noch {left}.",
        timer_left_named="Der Timer {name} läuft noch {left}.",
        timers_left="Es laufen {count} Timer: {items}.",
        timer_stopped="Timer gestoppt.",
        units=(("eine Stunde", "{n} Stunden"), ("eine Minute", "{n} Minuten"), ("eine Sekunde", "{n} Sekunden")),
        name_fillers=["mir", "bitte", "einen", "ein", "eine", "den", "neuen", "meinen"],
    ),
    "es": dict(
        your_alarm="Tu alarma",
        named_alarm="La alarma {name}",
        set="{alarm} sonará {when} {at}.",
        no_speaker=" Todavía no hay ningún altavoz para ella. Elige un altavoz predeterminado en los ajustes.",
        bad_time="No entendí la hora. Di por ejemplo: pon una alarma a las 7 y media.",
        invalid_time="{text} no es una hora válida.",
        single_day="Puedo poner una alarma para la próxima vez o para días que se repiten. Di por ejemplo: pon una alarma todos los {day} a las 7.",
        list_none="No tienes alarmas puestas.",
        list_one="Tienes una alarma: {items}.",
        list_many="Tienes {count} alarmas: {items}.",
        next="Tu próxima alarma sonará {when} {at}.",
        next_named="Tu próxima alarma, {name}, sonará {when} {at}.",
        deleted_one="Alarma {at} eliminada.",
        deleted_named="Alarma {name} eliminada.",
        deleted_many="{count} alarmas eliminadas.",
        deleted_single="1 alarma eliminada.",
        not_found="No encontré ninguna alarma para «{query}». {list}",
        which="{list} ¿Cuál borro? Di por ejemplo: borra la alarma {at}.",
        stopped="Alarma detenida.",
        stopped_many="{count} alarmas detenidas.",
        not_ringing="No está sonando ninguna alarma.",
        snoozed="Vale, vuelvo a sonar en {minutes} minutos.",
        bad_minutes="No entendí cuántos minutos.",
        not_loaded="El asistente de alarmas aún no está listo.",
        error="Lo siento, algo salió mal con la alarma.",
        default_name="Alarma",
        all_words=["todas", "todo", "todas ellas"],
        days=["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
        every="los {days}",
        every_day="todos los días",
        weekdays="de lunes a viernes",
        weekends="los fines de semana",
        today="hoy",
        tomorrow="mañana",
        on_day="el {day}",
        joiner="y",
        time_preps=["para las", "para la", "a las", "a la", "para"],
        timer_default_name="Temporizador",
        timer_set="Temporizador de {duration} en marcha.",
        timer_set_named="Temporizador {name} de {duration} en marcha.",
        bad_duration="No entendí cuánto tiempo. Di por ejemplo: pon un temporizador de 5 minutos.",
        timer_none="No hay ningún temporizador en marcha.",
        timer_cancelled="Temporizador cancelado.",
        timers_cancelled="{count} temporizadores cancelados.",
        timer_not_found="No encontré ningún temporizador {name}.",
        timer_left="Tiempo restante: {left}.",
        timer_left_named="Temporizador {name}, tiempo restante: {left}.",
        timers_left="Hay {count} temporizadores: {items}.",
        timer_stopped="Temporizador detenido.",
        units=(("una hora", "{n} horas"), ("un minuto", "{n} minutos"), ("un segundo", "{n} segundos")),
        name_fillers=["un", "el", "mi", "nuevo"],
    ),
    "fr": dict(
        your_alarm="Votre alarme",
        named_alarm="L'alarme {name}",
        set="{alarm} sonnera {when} {at}.",
        no_speaker=" Aucun haut-parleur n'est encore prévu. Choisissez un haut-parleur par défaut dans les paramètres.",
        bad_time="Je n'ai pas compris l'heure. Dites par exemple : mets une alarme à 7 h 30.",
        invalid_time="{text} n'est pas une heure valide.",
        single_day="Je peux régler une alarme pour la prochaine fois ou pour des jours qui se répètent. Dites par exemple : mets une alarme chaque {day} à 7 h.",
        list_none="Vous n'avez aucune alarme.",
        list_one="Vous avez une alarme : {items}.",
        list_many="Vous avez {count} alarmes : {items}.",
        next="Votre prochaine alarme sonnera {when} {at}.",
        next_named="Votre prochaine alarme, {name}, sonnera {when} {at}.",
        deleted_one="Alarme {at} supprimée.",
        deleted_named="Alarme {name} supprimée.",
        deleted_many="{count} alarmes supprimées.",
        deleted_single="1 alarme supprimée.",
        not_found="Je n'ai trouvé aucune alarme pour « {query} ». {list}",
        which="{list} Laquelle dois-je supprimer ? Dites par exemple : supprime l'alarme {at}.",
        stopped="Alarme arrêtée.",
        stopped_many="{count} alarmes arrêtées.",
        not_ringing="Aucune alarme ne sonne.",
        snoozed="D'accord, je sonne à nouveau dans {minutes} minutes.",
        bad_minutes="Je n'ai pas compris combien de minutes.",
        not_loaded="L'assistant d'alarmes n'est pas encore prêt.",
        error="Désolé, un problème est survenu avec l'alarme.",
        default_name="Alarme",
        all_words=["toutes", "tous", "tout"],
        days=["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
        every="chaque {days}",
        every_day="tous les jours",
        weekdays="en semaine",
        weekends="le week-end",
        today="aujourd'hui",
        tomorrow="demain",
        on_day="{day}",
        joiner="et",
        time_preps=["à", "a", "pour"],
        timer_default_name="Minuteur",
        timer_set="Minuteur de {duration} lancé.",
        timer_set_named="Minuteur {name} de {duration} lancé.",
        bad_duration="Je n'ai pas compris la durée. Dites par exemple : mets un minuteur de 5 minutes.",
        timer_none="Aucun minuteur n'est en cours.",
        timer_cancelled="Minuteur annulé.",
        timers_cancelled="{count} minuteurs annulés.",
        timer_not_found="Je n'ai trouvé aucun minuteur {name}.",
        timer_left="Il reste {left}.",
        timer_left_named="Il reste {left} sur le minuteur {name}.",
        timers_left="{count} minuteurs sont en cours : {items}.",
        timer_stopped="Minuteur arrêté.",
        units=(("une heure", "{n} heures"), ("une minute", "{n} minutes"), ("une seconde", "{n} secondes")),
        name_fillers=["un", "le", "mon", "nouveau", "moi"],
    ),
    "it": dict(
        your_alarm="La tua sveglia",
        named_alarm="La sveglia {name}",
        set="{alarm} suonerà {when} {at}.",
        no_speaker=" Non c'è ancora un altoparlante. Scegli un altoparlante predefinito nelle impostazioni.",
        bad_time="Non ho capito l'ora. Di' ad esempio: imposta una sveglia alle 7 e mezza.",
        invalid_time="{text} non è un orario valido.",
        single_day="Posso impostare una sveglia per la prossima volta o per giorni che si ripetono. Di' ad esempio: imposta una sveglia ogni {day} alle 7.",
        list_none="Non hai sveglie impostate.",
        list_one="Hai una sveglia: {items}.",
        list_many="Hai {count} sveglie: {items}.",
        next="La tua prossima sveglia suonerà {when} {at}.",
        next_named="La tua prossima sveglia, {name}, suonerà {when} {at}.",
        deleted_one="Sveglia {at} eliminata.",
        deleted_named="Sveglia {name} eliminata.",
        deleted_many="{count} sveglie eliminate.",
        deleted_single="1 sveglia eliminata.",
        not_found="Non ho trovato nessuna sveglia per «{query}». {list}",
        which="{list} Quale devo eliminare? Di' ad esempio: cancella la sveglia {at}.",
        stopped="Sveglia fermata.",
        stopped_many="{count} sveglie fermate.",
        not_ringing="Non sta suonando nessuna sveglia.",
        snoozed="Va bene, suono di nuovo tra {minutes} minuti.",
        bad_minutes="Non ho capito quanti minuti.",
        not_loaded="L'assistente sveglie non è ancora pronto.",
        error="Mi dispiace, qualcosa è andato storto con la sveglia.",
        default_name="Sveglia",
        all_words=["tutte", "tutto", "tutte quante"],
        days=["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"],
        every="ogni {days}",
        every_day="ogni giorno",
        weekdays="nei giorni feriali",
        weekends="nel fine settimana",
        today="oggi",
        tomorrow="domani",
        on_day="{day}",
        joiner="e",
        time_preps=["per le", "alle", "per"],
        timer_default_name="Timer",
        timer_set="Timer di {duration} avviato.",
        timer_set_named="Timer {name} di {duration} avviato.",
        bad_duration="Non ho capito la durata. Di' ad esempio: imposta un timer di 5 minuti.",
        timer_none="Non c'è nessun timer attivo.",
        timer_cancelled="Timer annullato.",
        timers_cancelled="{count} timer annullati.",
        timer_not_found="Non ho trovato nessun timer {name}.",
        timer_left="Tempo rimanente: {left}.",
        timer_left_named="Timer {name}, tempo rimanente: {left}.",
        timers_left="Ci sono {count} timer: {items}.",
        timer_stopped="Timer fermato.",
        units=(("un'ora", "{n} ore"), ("un minuto", "{n} minuti"), ("un secondo", "{n} secondi")),
        name_fillers=["un", "il", "mio", "nuovo"],
    ),
}


def clock(lang: str, hour: int, minute: int) -> str:
    """Say a time of day the way text to speech reads it well.

    "15 Uhr 28" instead of "15:28 Uhr", "las 7 y 30", "7 h 5", "7 e 30".
    """
    if lang == "en":
        suffix = "AM" if hour < 12 else "PM"
        h12 = hour % 12 or 12
        return f"{h12}:{minute:02d} {suffix}" if minute else f"{h12} {suffix}"
    if lang == "de":
        return f"{hour} Uhr {minute}" if minute else f"{hour} Uhr"
    if lang == "fr":
        return f"{hour} h {minute}" if minute else f"{hour} h"
    # es and it: "7 y 30", "7 e 30"
    joiner = "y" if lang == "es" else "e"
    return f"{hour} {joiner} {minute}" if minute else f"{hour}"


def at_time(lang: str, hour: int, minute: int) -> str:
    """Say a time of day with its preposition: "at 7:30 AM", "um 15 Uhr 28"."""
    time = clock(lang, hour, minute)
    if lang == "en":
        return f"at {time}"
    if lang == "de":
        return f"um {time}"
    if lang == "es":
        return f"{'a la' if hour == 1 else 'a las'} {time}"
    if lang == "fr":
        return f"à {time}"
    # it
    return f"all'{time}" if hour == 1 else f"alle {time}"


def say_duration(lang: str, seconds: int) -> str:
    """Say a timer duration: "5 minutes", "eine Stunde und 30 Minuten"."""
    text = TEXTS[lang]
    hours, rest = divmod(max(seconds, 0), 3600)
    minutes, secs = divmod(rest, 60)
    if hours or minutes >= 10:
        # Seconds do not matter for long timers
        secs = 0
    parts = []
    for value, (one, many) in zip((hours, minutes, secs), text["units"], strict=True):
        if value:
            parts.append(one if value == 1 else many.format(n=value))
    if not parts:
        parts.append(text["units"][2][1].format(n=0))
    if len(parts) == 1:
        return parts[0]
    return f"{', '.join(parts[:-1])} {text['joiner']} {parts[-1]}"
