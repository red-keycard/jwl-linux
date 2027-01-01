<p align="center">
  <img src="flatpak/io.github.red_keycard.JwlLinux.svg" width="128" alt="Icona di jwl-linux: un libro aperto su sfondo viola">
</p>

# jwl-linux: JW Library su Linux

Un'app Flatpak che **scarica JW Library da jw.org e la esegue su Linux**, con correzioni e proiezione sul secondo
schermo. Progetto **non ufficiale**.

> Non è affiliato a jw.org né approvato dai suoi editori. **JW Library non è inclusa**: la scarica il tuo computer dal
> sito ufficiale, alle sue [condizioni d'uso](https://www.jw.org/it/condizioni-uso/).

## Installazione

Servono Flatpak e un PC x86_64. Provata su KDE Plasma e su GNOME.

Il modo più semplice è la **[pagina di installazione](https://red-keycard.github.io/jwl-linux/)** (italiano e inglese). In
alternativa, a mano:

1. Scarica `jwl-linux-0.1.5.flatpak` dalla pagina [Releases](https://github.com/red-keycard/jwl-linux/releases).
2. Installalo, dalla cartella in cui l'hai scaricato:

   ```bash
   flatpak install --user ./jwl-linux-0.1.5.flatpak
   ```

   Se manca, Flatpak scarica anche l'ambiente GNOME 51 da Flathub.
3. Apri **JW Library (jwl-linux)** dal menu e premi **Scarica e installa** (circa 150 MB).

### Se hai la 0.1.1

La 0.1.1 non si aggiorna da sola. Disinstallala **senza** `--delete-data`, così note e pubblicazioni restano, poi segui
i passi qui sopra:

```bash
flatpak uninstall --user io.github.red_keycard.JwlLinux
```

Non installare la nuova sopra la vecchia: funzionerebbe, ma senza il controllo della firma sugli aggiornamenti.

## Cosa fa

- **Esegue solo JW Library**, con dati separati dalle altre app.
- **Tiene aggiornata JW Library**: controlla jw.org al massimo una volta al giorno e dopo ogni aggiornamento di
  jwl-linux. Scarica la versione nuova mentre usi l'app, mostra l'avanzamento in basso e la installa quando la riapri.
  Servono circa 1,6 GB liberi.
- **Torna indietro se serve**: se una versione nuova di JW Library si blocca due volte di fila appena aperta, rimette da
  sola quella precedente, con le note com'erano prima dell'aggiornamento.
- **Si aggiorna con le altre app Flatpak**: da Discover, da GNOME Software o con `flatpak update`. Gli aggiornamenti sono
  firmati e Flatpak rifiuta quelli con una firma diversa.
- **Accetta solo il file originale**: controlla la firma digitale di jw.org e rifiuta file modificati o incompleti.
- **Secondo schermo (sperimentale, per ora solo con JW Library 15)**: con un monitor o un proiettore in modalità
  *estesa*, video e immagini aperti nell'app vanno a tutto schermo sul secondo schermo. I comandi restano sul primo e un pulsante in alto interrompe o
  riprende la proiezione.
- **Correzioni** rispetto ad APK Starter 0.9.7:
  - chiusura improvvisa quando si lascia un testo prima che sia caricato;
  - immagini nere nel visualizzatore;
  - blocco dei testi con alcuni font web installati nel sistema;
  - chiusura all'avvio dei video con schede NVIDIA (la decodifica passa al processore);
  - richiesta "Ripristina backup" invisibile dopo un cambio di tema;
  - JW Library 26 (riscritta da zero): chiusura all'avvio, finestra bianca, testi mancanti, pagine bloccate durante il
    caricamento delle immagini, backup segnato come salvato ma mai scritto.

## Portare le tue note

Nell'app: **Studio → icona in alto a destra → Ripristina backup** (con JW Library 15: **Ricerche → icona della nuvola**).

- Il ripristino **sostituisce** le note presenti, non le unisce.
- Dopo aver scelto il file aspetta la richiesta di conferma: con backup grandi servono anche 15 secondi o più.
- Il backup comprende video e immagini delle playlist e può superare i 300 MB. Se lo trasferisci con un servizio cloud,
  controlla che la copia sia completa: un file incompleto fa chiudere l'app. Togliere i video dalle playlist lo riduce
  molto.

## Limiti

- Con **JW Library 26** la proiezione sul secondo schermo **non funziona ancora**: il nuovo lettore è diverso. I punti qui
  sotto sulla proiezione valgono per JW Library 15.
- Con JW Library 26, se annulli il salvataggio di un backup l'app dice comunque "Backup salvato": controlla il file.
- La proiezione è provata su KDE Plasma (Wayland) con due schermi virtuali, **non ancora con un proiettore vero** né su
  altri desktop. Provala sempre prima di usarla in pubblico.
- Le pagine di testo e le cartine a pagina intera non vengono proiettate; lo zoom non si vede sul secondo schermo.
- Se riduci a icona l'app, il video va in pausa, come su Android.
- Con lo schermo in modalità *duplicata* la proiezione resta spenta. Le playlist non sono state verificate.
- Dopo un cambio di tema e un ripristino l'elenco delle note può apparire vuoto: cambia sezione e torna in Ricerche
  (JW Library 15).

## Se un aggiornamento di JW Library ha difetti

Se la versione nuova si apre ma non funziona bene, entro 14 giorni puoi tornare a quella di prima:

```bash
flatpak run io.github.red_keycard.JwlLinux --precedente
```

Tornano anche le note di quel momento. Quelle scritte dopo **non compaiono**, ma restano in
`~/.var/app/io.github.red_keycard.JwlLinux/data/jwl-linux/note-scartate`. La versione tolta viene riproposta con il
prossimo aggiornamento di JW Library o di jwl-linux.

## Rimozione

```bash
flatpak uninstall --user io.github.red_keycard.JwlLinux
```

I dati restano. Con `--delete-data` elimini anche **note e pubblicazioni**: fai prima un backup.

## Com'è fatto

Il pacchetto contiene il motore di APK Starter **0.9.7**, in una versione fissata, così un suo aggiornamento non può
interrompere le correzioni. I binari sono quelli originali, tranne alcune classi Java corrette.
Il resto è in questo repository:

- `flatpak/jwl.py`: scarica, verifica, aggiorna e avvia JW Library;
- `src/jwlinux.c`: correzioni e proiezione, in un modulo caricato con `LD_PRELOAD`;
- `src/motore`: correzioni alle classi di Android Translation Layer (`atl.patch`) e lo script che le compila;
- `flatpak/costruisci.sh`: costruisce il pacchetto dal motore di APK Starter 0.9.7, che scarica se manca (serve un JDK);
- `flatpak/prepara-sito.sh`: prepara l'archivio firmato degli aggiornamenti.

I sorgenti dei componenti inclusi sono elencati in [SORGENTI.md](flatpak/SORGENTI.md).

### Alternativa: usare APK Starter originale

`./installa.sh` aggiunge correzioni e secondo schermo all'APK Starter che hai già, senza il nostro pacchetto;
`./disinstalla.sh` li toglie.
Vale solo per JW Library 15: la 26 richiede il nostro pacchetto. Un aggiornamento di APK Starter potrebbe disattivarli.

## Riconoscimenti

Questo progetto esiste grazie al lavoro di altri:

- **[APK Starter](https://github.com/Jimbambuli/apk-starter)** di **Jimbambuli** è il motore che esegue l'app Android su
  Linux. È la base di tutto. Licenza GPL-3.0-or-later.
- **[Android Translation Layer](https://gitlab.com/android_translation_layer/android_translation_layer)** di
  **Mis012**, **Julian Winkler** e altri collaboratori, su cui si basa APK Starter. Licenza GPL-3.0.

Entrambi sono progetti indipendenti e non hanno approvato questo. Per i problemi di questa app non rivolgerti a loro, ma
apri una segnalazione in questo progetto.

## Licenza

GPL-3.0-or-later, vedi [LICENSE](LICENSE).
