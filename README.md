# jwl-linux: JW Library su Linux

**Correzioni e proiezione sul secondo schermo** per usare l'app Android JW Library su Linux con
[APK Starter](https://github.com/Jimbambuli/apk-starter). Progetto **non ufficiale**.

## Cosa scarichi da qui

**Non è una versione modificata di APK Starter e non contiene JW Library.** È un componente aggiuntivo: un installer e
un piccolo modulo che si affianca ai programmi originali, senza cambiarli.

| Cosa | Da dove arriva | Modificato? |
|---|---|---|
| **APK Starter**, il programma che esegue le app Android | dal repository del suo autore; se manca, lo installa `installa.sh` | No |
| **JW Library**, l'app | da jw.org: scarichi tu l'APK | No |
| **Correzioni e secondo schermo** | da questo progetto | - |

APK Starter continua quindi ad aggiornarsi dal suo autore con `flatpak update`, e puoi togliere le nostre aggiunte in
qualsiasi momento.

> Questo progetto non è affiliato a jw.org né approvato dai suoi editori. L'app va scaricata dal sito ufficiale, alle
> sue condizioni d'uso.

## Cosa aggiunge

- **Secondo schermo (sperimentale)**: con un monitor o un proiettore collegato in modalità *estesa*, video e
  immagini aperti nell'app vanno a tutto schermo sul secondo schermo. I comandi restano sul primo. Il pulsante in alto interrompe o riprende la
  proiezione; chiudendo il video o l'immagine, la proiezione si chiude da sola.
- **Correzioni** (provate con APK Starter 0.9.7):
  - chiusura improvvisa quando si lascia un testo prima che sia caricato (`free(): invalid pointer`);
  - immagini nere nel visualizzatore dell'app;
  - blocco dei testi se nel sistema ci sono font web senza nome, per esempio il pacchetto `fonts-katex`;
  - chiusura all'avvio dei video con schede NVIDIA (la decodifica passa al processore).

## Installazione

Servono Flatpak e un PC x86_64.

Scarica prima questo progetto:

```bash
git clone https://github.com/red-keycard/jwl-linux.git
cd jwl-linux
```

### Hai già JW Library in APK Starter

Fai un backup dall'app, chiudila ed esegui:

```bash
./installa.sh
```

Aggiunge solo le correzioni e il secondo schermo: note e pubblicazioni restano al loro posto.

### Parti da zero

1. Scarica l'APK di JW Library dal [sito ufficiale](https://www.jw.org/it/guida-online/jw-library/android/installazione-manuale-jw-library-android/).
2. Esegui l'installer indicando il file. Installa anche APK Starter, se manca:

   ```bash
   ./installa.sh ~/Scaricati/JWLibrary.apk
   ```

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

`./disinstalla.sh` toglie le correzioni e il secondo schermo, e lascia APK Starter, l'app e i tuoi dati.

## Come funziona

`src/jwlinux.c` è un piccolo modulo caricato con `LD_PRELOAD`. Non modifica l'app né APK Starter. `jwlinux.so` è la
versione già compilata; se ci sono `gcc` e `make`, l'installer la ricompila dal sorgente.

Le correzioni valgono per tutte le app aperte con APK Starter; il secondo schermo si attiva solo con JW Library.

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
