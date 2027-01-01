# Sorgenti dei componenti inclusi

- **Motore**: APK Starter 0.9.7 di Jimbambuli, GPL-3.0. Rimossi finestra, traduzioni e metadati; in
  `api-impl.jar` (Android Translation Layer) sono aggiunte alcune classi corrette, il resto dei binari non cambia. Le
  modifiche, del 1° gennaio 2027, sono in `src/motore/atl.patch` del nostro progetto, con lo script che le compila. Sorgenti e ricetta di compilazione: https://github.com/Jimbambuli/apk-starter (tag 0.9.7).
  Comprende Android Translation Layer, ART, bionic translation, wolfSSL e Digitalis: i commit esatti sono nel file
  `share/apk-starter/build-info` del pacchetto, le licenze in `share/licenses`.
- **Avviatore, correzioni e proiezione**: https://github.com/red-keycard/jwl-linux, GPL-3.0.
- **JW Library** non è inclusa: viene scaricata da jw.org sul computer di chi la usa.
