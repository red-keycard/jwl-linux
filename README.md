# jwl-linux: JW Library su Linux

Script **non ufficiale** che fa funzionare l'app Android JW Library su Linux tramite
[APK Starter](https://github.com/Jimbambuli/apk-starter), con alcune correzioni e la proiezione sul secondo schermo.

> Questo progetto non è affiliato a jw.org né approvato dai suoi editori. **Non contiene JW Library**: l'app va
> scaricata dal sito ufficiale, alle sue condizioni d'uso.

## Cosa aggiunge

- **Secondo schermo (sperimentale)**: con un monitor o un proiettore collegato in modalità *estesa*, video e immagini aperti nell'app
  vanno a tutto schermo sul secondo schermo. I comandi restano sul primo. Il pulsante in alto interrompe o riprende la
  proiezione; chiudendo il video o l'immagine, la proiezione si chiude da sola.
- **Correzioni** (provate con APK Starter 0.9.7):
  - chiusura improvvisa quando si lascia un testo prima che sia caricato (`free(): invalid pointer`);
  - immagini nere nel visualizzatore dell'app;
  - blocco dei testi se nel sistema ci sono font web senza nome, per esempio il pacchetto `fonts-katex`;
  - chiusura all'avvio dei video con schede NVIDIA (la decodifica passa al processore).

## Installazione

Servono Flatpak e un PC x86_64.

1. Scarica l'APK di JW Library dal [sito ufficiale](https://www.jw.org/it/guida-online/jw-library/android/installazione-manuale-jw-library-android/).
2. Dalla cartella di questo progetto:

   ```bash
   ./installa.sh ~/Scaricati/JWLibrary.apk
   ```

Se JW Library è già installata in APK Starter basta `./installa.sh`: note e pubblicazioni restano al loro posto. Fai
comunque prima un backup dall'app.

## Stato della proiezione

È **sperimentale**: provata su KDE Plasma (Wayland) con due schermi virtuali e APK Starter 0.9.7, non ancora con un
proiettore vero né su altri desktop. Provala sempre prima di usarla in pubblico. Si appoggia a parti interne di APK
Starter: dopo un aggiornamento potrebbe disattivarsi. Se trovi un problema, apri una segnalazione.

## Limiti

- Le pagine di testo non vengono proiettate, e nemmeno le cartine che sono pagine intere.
- Si proietta l'immagine intera: lo zoom fatto nell'app non si vede sul secondo schermo.
- Se riduci a icona l'app, il video va in pausa, come su Android: lascia aperta la finestra.
- Le playlist non sono state verificate.
- Con lo schermo in modalità *duplicata* la proiezione resta spenta.

## Rimozione

`./disinstalla.sh` toglie le correzioni e lascia APK Starter, l'app e i tuoi dati.

## Come funziona

`src/jwlinux.c` è un piccolo modulo caricato con `LD_PRELOAD`. Non modifica l'app né APK Starter. `jwlinux.so` è la
versione già compilata; se ci sono `gcc` e `make`, l'installer la ricompila dal sorgente.

## Riconoscimenti

Questo progetto esiste grazie al lavoro di altri:

- **[APK Starter](https://github.com/Jimbambuli/apk-starter)** di **Jimbambuli** installa ed esegue l'app Android su
  Linux. È la base di tutto: qui ci sono solo correzioni e la proiezione. Licenza GPL-3.0-or-later.
- **[Android Translation Layer](https://gitlab.com/android_translation_layer/android_translation_layer)** di
  **Mis012**, **Julian Winkler** e altri collaboratori, su cui si basa APK Starter. Licenza GPL-3.0.

Entrambi sono progetti indipendenti e non hanno approvato questo. Per i problemi delle funzioni aggiunte qui non
rivolgerti a loro, ma apri una segnalazione in questo progetto.

## Licenza

GPL-3.0-or-later, vedi [LICENSE](LICENSE).
