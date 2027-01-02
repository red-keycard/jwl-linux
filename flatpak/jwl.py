#!/usr/bin/python3
"""Avvia JW Library: la scarica da jw.org la prima volta, la tiene aggiornata e applica le correzioni.

Usa il motore di APK Starter (GPL-3.0, Jimbambuli) incluso nel pacchetto in una versione fissata, con le correzioni di src/motore."""
import fcntl
import hashlib
import http.client
import json
import os
import shutil
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

sys.path.insert(0, "/app/share/apk-starter")
from apk_starter import apksig, cli, dexopt, i18n  # noqa: E402
from apk_starter.apkinfo import read_apk_info  # noqa: E402
from apk_starter.paths import Paths  # noqa: E402

sys.path.insert(0, "/app/share/jwl-linux")
import trasmetti  # noqa: E402

ID = "io.github.red_keycard.JwlLinux"
PACCHETTO = "org.jw.jwlibrary.mobile"
# certificato con cui jw.org firma JW Library: un file firmato da altri viene rifiutato
FIRMA = "7ea74c8e1e69f235d60a23f2917a4ec19a0d1cbc73ebe4670c2ce1bae1014e5d"
CATALOGO = ("https://b.jw-cdn.org/apis/pub-media/GETPUBMEDIALINKS"
            "?output=json&pub=jwlb&fileformat=APK&alllangs=0&langwritten=E&txtCMSLang=E")
HOST = (".jw-cdn.org", ".jw.org")
MASSIMO = 1 << 30
TENTATIVI = 10              # se la rete cade durante lo scaricamento in sottofondo, uno al minuto
OGNI = 24 * 3600            # un controllo degli aggiornamenti al giorno
AVVIO = 120                 # secondi: una versione nuova che si blocca prima, due volte di fila, viene tolta
CONSERVA = 14 * 24 * 3600   # per quanto resta da parte la versione precedente
NOTE = ("Userdata", "files/data/partitions")      # dove le tiene JW Library 15, e dalla 26
NON_COPIARE = {"lib", "cache", "app_webview", "app_tile", "app_temp"}      # si ricreano
COLLEGA = {"app_publications", "Android"}   # pubblicazioni e video: collegamenti agli stessi file, senza altro spazio
CONDIZIONI = "https://www.jw.org/{}/{}/"

IT = {
    "Welcome": "Benvenuto",
    "JW Library is not included in this program: it will be downloaded from jw.org, under its terms of use.":
        "JW Library non è inclusa in questo programma: verrà scaricata da jw.org, alle sue condizioni d'uso.",
    "Unofficial project, not affiliated with jw.org.": "Progetto non ufficiale, non affiliato a jw.org.",
    "Terms of use": "Condizioni d'uso",
    "Download and install": "Scarica e installa",
    "Downloading JW Library… {} of {} MB": "Scarico JW Library… {} di {} MB",
    "Checking the file…": "Controllo il file…",
    "Preparing JW Library for this computer…": "Preparo JW Library per questo computer…",
    "Updating JW Library…": "Aggiorno JW Library…",
    "It did not work: {}": "Non è riuscito: {}",
    "Try again": "Riprova",
    "Close": "Chiudi",
    "JW Library is already open.": "JW Library è già aperta.",
    "jw.org cannot be reached. Check the Internet connection.":
        "jw.org non è raggiungibile. Controlla la connessione a Internet.",
    "the downloaded file is not the one published by jw.org": "il file scaricato non è quello pubblicato da jw.org",
    "the answer from jw.org is not the expected one": "la risposta di jw.org non è quella prevista",
    "not enough free space on the disk": "spazio libero insufficiente sul disco",
    "Going back to the previous version…": "Torno alla versione precedente…",
    "The new version of JW Library does not work on this computer yet. The previous one is back, with your notes as "
    "they were before the update. It will be updated when a fix is available.":
        "La nuova versione di JW Library non funziona ancora su questo computer. È tornata quella precedente, con le "
        "note com'erano prima dell'aggiornamento. Si aggiornerà quando ci sarà una correzione.",
    "Downloading the new version of JW Library… {}%": "Scarico la nuova versione di JW Library… {}%",
    "The new version of JW Library is ready: close and reopen the app.":
        "La nuova versione di JW Library è pronta: chiudi e riapri l'app.",
    "JW Library was not updated: {}": "JW Library non è stata aggiornata: {}",
    "There is no previous version to go back to.": "Non c'è una versione precedente a cui tornare.",
}


def _(testo):
    return IT.get(testo, testo) if ITALIANO else testo


ITALIANO = any((os.environ.get(v) or "").startswith("it") for v in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"))


class Errore(Exception):
    pass


class Chiusa(Exception):
    """L'app si è chiusa durante lo scaricamento."""


FALLITA = threading.Event()     # la versione nuova si è bloccata due volte: va rimessa quella di prima
CHIUSA = threading.Event()      # la finestra di JW Library si è chiusa: il programma sta per finire


class Stato:
    """Cartella con lo scaricamento in corso, l'aggiornamento pronto e l'ultimo controllo."""

    def __init__(self, paths):
        self.dir = paths.data_home / "jwl-linux"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "stato.json"
        self.uno = threading.Lock()
        self.avviso = self.dir / "avviso"               # messaggio che jwlinux.so mostra nella finestra dell'app
        self.rimandato = ""                             # perché l'aggiornamento pronto non è stato installato
        self.pronto = self.dir / "pronto.apk"
        self.precedente = self.dir / "precedente"       # versione e dati di prima dell'ultimo aggiornamento
        self.scartate = self.dir / "note-scartate"      # note scritte con una versione poi tolta

    def leggi(self):
        try:
            d = json.loads(self.file.read_text("utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def scrivi(self, **valori):
        with self.uno:                              # scrive anche il controllo in sottofondo
            tmp = self.file.with_suffix(".tmp")
            tmp.write_text(json.dumps({**self.leggi(), **valori}), "utf-8")
            os.replace(tmp, self.file)


    def mostra(self, tipo, testo):
        """Tipo: s = scaricamento, p = pronto, e = errore. Chi chiude l'avviso non rivede lo stesso tipo."""
        tmp = self.avviso.with_suffix(".tmp")
        tmp.write_text(tipo + testo, "utf-8")
        os.replace(tmp, self.avviso)


def _controlla_url(url):
    p = urllib.request.urlparse(url)
    if p.scheme != "https" or not (p.hostname or "").endswith(HOST):
        raise Errore(_("the answer from jw.org is not the expected one"))
    return url


def _apri(url, da=0):
    r = urllib.request.Request(_controlla_url(url), headers={"User-Agent": "jwl-linux"})
    if da:
        r.add_header("Range", f"bytes={da}-")
    risposta = urllib.request.urlopen(r, timeout=30)
    _controlla_url(risposta.geturl())           # anche dopo un reindirizzamento
    return risposta


def ultima_versione():
    """(url, md5, dimensione) dell'APK che jw.org pubblica adesso."""
    with _apri(CATALOGO) as r:
        testo = r.read(1 << 20)
    try:
        f = json.loads(testo)["files"]["E"]["APK"][0]
        url, md5, dim = f["file"]["url"], f["file"]["checksum"].lower(), int(f["filesize"])
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise Errore(_("the answer from jw.org is not the expected one")) from None
    if len(md5) != 32 or not all(c in "0123456789abcdef" for c in md5) or not 0 < dim < MASSIMO:
        raise Errore(_("the answer from jw.org is not the expected one"))
    return _controlla_url(url), md5, dim


def scarica(stato, url, md5, dim, avanza=lambda fatti, tot: None):
    """Scarica in un file parziale, riprendendo da dove si era fermato; restituisce il file completo e controllato."""
    parziale = stato.dir / f"{md5}.part"
    for vecchio in stato.dir.glob("*.part"):
        if vecchio != parziale:
            vecchio.unlink(missing_ok=True)
    fatti = parziale.stat().st_size if parziale.exists() else 0
    if fatti > dim:
        parziale.unlink()
        fatti = 0
    if shutil.disk_usage(stato.dir).free < (dim - fatti) + 3 * dim:     # copia installata e codice compilato
        raise Errore(_("not enough free space on the disk"))
    while fatti < dim:
        with _apri(url, fatti) as r:
            if fatti and r.status != 206:       # il server non riprende: da capo
                fatti = 0
            inizio = fatti
            with open(parziale, "ab" if fatti else "wb") as f:
                while blocco := r.read(1 << 18):
                    fatti += len(blocco)
                    if fatti > dim:
                        break
                    f.write(blocco)
                    avanza(fatti, dim)
        if fatti > dim or fatti == inizio:
            parziale.unlink(missing_ok=True)
            raise Errore(_("the downloaded file is not the one published by jw.org"))
    with open(parziale, "rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != md5:
            parziale.unlink()
            raise Errore(_("the downloaded file is not the one published by jw.org"))
    return parziale


def verifica(apk):
    """Solo JW Library firmata da jw.org: controlla la firma di tutto il contenuto, non solo il certificato."""
    try:
        firma = apksig.verify(apk).cert_sha256
        info = read_apk_info(apk, "it" if ITALIANO else None)
    except Exception as e:
        raise Errore(_("the downloaded file is not the one published by jw.org")) from e
    if firma != FIRMA or info.package != PACCHETTO:
        raise Errore(_("the downloaded file is not the one published by jw.org"))
    return info


def installata(paths):
    """Codice di versione installato, 0 se manca."""
    try:
        if paths.apk(PACCHETTO).is_file():
            return int(json.loads(paths.meta(PACCHETTO).read_text("utf-8"))["version_code"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return 0


def installa(paths, apk):
    if int(verifica(apk).version_code) < installata(paths):
        return
    cli.install_files(paths, [apk], "it" if ITALIANO else None, os.environ, flt=dexopt.QUICK)


def dati(paths):
    return paths.data(PACCHETTO) / f"{PACCHETTO}.apk_"


def _copia(da, a):
    """Copia una cartella senza socket e code, che non si possono copiare e si ricreano."""
    def speciali(cartella, nomi):
        return [n for n in nomi if not (Path(cartella, n).is_symlink() or Path(cartella, n).is_file()
                                        or Path(cartella, n).is_dir())]
    shutil.copytree(da, a, symlinks=True, ignore=speciali,
                    copy_function=os.link if da.name in COLLEGA else shutil.copy2)


def _peso(cartella):
    return sum(f.lstat().st_size for f in cartella.rglob("*") if f.is_file() and not f.is_symlink())


def _da_copiare(paths):
    return [d for d in dati(paths).iterdir() if d.is_dir() and not d.is_symlink() and d.name not in NON_COPIARE]


def metti_da_parte(paths, stato):
    """Prima di un aggiornamento: la versione installata e i suoi dati, per poter tornare indietro."""
    if stato.precedente.exists():
        if stato.leggi().get("prova"):          # quella installata non ha ancora funzionato: vale la copia di prima
            return
        shutil.rmtree(stato.precedente)
    tmp = stato.dir / "precedente.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    cartelle = _da_copiare(paths) if dati(paths).is_dir() else []
    if shutil.disk_usage(stato.dir).free < sum(_peso(d) for d in cartelle if d.name not in COLLEGA) + 4 * paths.apk(PACCHETTO).stat().st_size:
        raise Errore(_("not enough free space on the disk"))
    (tmp / "dati").mkdir(parents=True)
    os.link(paths.apk(PACCHETTO), tmp / "app.apk")      # l'installazione sostituisce il file, non lo riscrive
    for d in cartelle:
        _copia(d, tmp / "dati" / d.name)
    os.replace(tmp, stato.precedente)


def ripristina(paths, stato):
    """Rimette versione e dati di prima. Si può interrompere: riparte da capo al prossimo avvio."""
    s = stato.leggi()
    if not s.get("ripristino"):
        shutil.rmtree(stato.scartate, ignore_errors=True)
        stato.scrivi(ripristino=True)
    stato.scartate.mkdir(exist_ok=True)
    for note in NOTE:                                   # le note scritte dopo l'aggiornamento non vanno perse
        da, a = dati(paths) / note, stato.scartate / note.replace("/", "-")
        if da.is_dir() and not a.exists():
            os.replace(da, a)
    for d in (stato.precedente / "dati").iterdir():
        shutil.rmtree(dati(paths) / d.name, ignore_errors=True)
        _copia(d, dati(paths) / d.name)
    cli.install_files(paths, [stato.precedente / "app.apk"], "it" if ITALIANO else None, os.environ,
                      flt=dexopt.QUICK)
    # "md5" resta quello della versione tolta: non viene riscaricata finché non cambia jwl-linux o il file di jw.org
    stato.scrivi(ripristino=False, prova=False, tolta_da=edizione())
    shutil.rmtree(stato.precedente)


def edizione():
    """Identifica la versione di jwl-linux in uso."""
    import configparser
    c = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        c.read("/.flatpak-info", encoding="utf-8")
        return c.get("Instance", "app-commit", fallback="")
    except configparser.Error:
        return ""


def torna_indietro(paths, stato):
    def lavoro(mostra):
        mostra(_("Going back to the previous version…"))
        ripristina(paths, stato)
    if not finestra(lavoro, titolo="JW Library"):
        return False
    avviso(_("The new version of JW Library does not work on this computer yet. The previous one is back, with "
             "your notes as they were before the update. It will be updated when a fix is available."))
    return True


def cerca_aggiornamento(paths, stato):
    """Durante l'uso: prepara la versione nuova, che si installa al prossimo avvio. Gli errori non disturbano."""
    try:
        s = stato.leggi()
        if s.get("tolta_da") and s["tolta_da"] != edizione():   # jwl-linux è cambiato: la versione tolta va riprovata
            stato.scrivi(tolta_da="", md5="", controllo=0)
        if s.get("edizione") != edizione():         # dopo un aggiornamento di jwl-linux si controlla subito
            stato.scrivi(edizione=edizione(), controllo=0)
        s = stato.leggi()
        if stato.pronto.exists():
            if stato.rimandato:
                stato.mostra("e", _("JW Library was not updated: {}").format(stato.rimandato))
            return
        if 0 <= time.time() - s.get("controllo", 0) < OGNI:
            return
        url, md5, dim = ultima_versione()
        if md5 != s.get("md5"):
            ultima = [-1]

            def continua(fatti, tot):
                if CHIUSA.is_set():             # riprende da qui al prossimo avvio
                    raise Chiusa
                if fatti * 100 // tot != ultima[0]:
                    ultima[0] = fatti * 100 // tot
                    stato.mostra("s", _("Downloading the new version of JW Library… {}%").format(ultima[0]))
            for tentativo in range(1, TENTATIVI + 1):
                try:
                    apk = scarica(stato, url, md5, dim, continua)
                    break
                except (OSError, http.client.HTTPException):
                    if tentativo == TENTATIVI:
                        raise Errore(_("jw.org cannot be reached. Check the Internet connection.")) from None
                    if CHIUSA.wait(60):
                        raise Chiusa from None
            try:
                nuova = int(verifica(apk).version_code) > installata(paths)
            except Errore:
                apk.unlink(missing_ok=True)
                raise
            if nuova:
                os.replace(apk, stato.pronto)
                stato.mostra("p", _("The new version of JW Library is ready: close and reopen the app."))
            else:
                apk.unlink()
                stato.avviso.unlink(missing_ok=True)
        stato.scrivi(controllo=time.time(), md5=md5)
    except Chiusa:
        pass
    except Exception as e:
        print(f"jwl-linux: aggiornamento non riuscito: {e!r}", file=sys.stderr)
        if isinstance(e, Errore):                   # senza rete al controllo, invece, non si disturba
            stato.mostra("e", _("JW Library was not updated: {}").format(e))


def finestra(lavoro, benvenuto=False, titolo=""):
    """Esegue lavoro(mostra) in un thread con una piccola finestra; True se è riuscito."""
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk
    esito = {"ok": False, "in_corso": False}
    app = Gtk.Application(application_id=ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def attiva(a):
        w = Gtk.ApplicationWindow(application=a, title="JW Library", default_width=460, resizable=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=28, margin_bottom=28,
                      margin_start=28, margin_end=28)
        icona = Gtk.Image(icon_name=ID, pixel_size=96)
        testa = Gtk.Label(css_classes=["title-2"], label=_("Welcome") if benvenuto else titolo)
        testo = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=46)
        barra = Gtk.ProgressBar(visible=False)
        lingua, pagina = ("it", "condizioni-uso") if ITALIANO else ("en", "terms-of-use")
        link = Gtk.LinkButton(uri=CONDIZIONI.format(lingua, pagina), label=_("Terms of use"), visible=benvenuto)
        tasto = Gtk.Button(label=_("Download and install"), halign=Gtk.Align.CENTER, visible=benvenuto,
                           css_classes=["suggested-action", "pill"])
        for x in (icona, testa, testo, barra, link, tasto):
            box.append(x)
        w.set_child(box)
        if benvenuto:
            testo.set_label(_("JW Library is not included in this program: it will be downloaded from jw.org, "
                              "under its terms of use.") + "\n\n"
                            + _("Unofficial project, not affiliated with jw.org."))

        def mostra(messaggio, frazione=None):
            def fai():
                testo.set_label(messaggio)
                barra.set_visible(True)
                barra.pulse() if frazione is None else barra.set_fraction(frazione)
                esito["pulsa"] = frazione is None
            GLib.idle_add(fai)

        def pulsa():
            if esito.get("pulsa"):
                barra.pulse()
            return True

        def esegui():
            errore = None
            try:
                lavoro(mostra)
            except Errore as e:
                errore = str(e)
            except OSError as e:                    # comprende gli errori di rete di urllib
                rete = isinstance(e, (urllib.request.URLError, TimeoutError, ConnectionError))
                errore = _("jw.org cannot be reached. Check the Internet connection.") if rete else str(e)
            except Exception as e:
                traceback.print_exc()
                errore = str(e) or repr(e)
            GLib.idle_add(finito, errore)

        def finito(errore):
            esito["in_corso"] = esito["pulsa"] = False
            if errore is None:
                esito["ok"] = True
                w.destroy()                         # senza finestre l'applicazione termina
                return
            testo.set_label(_("It did not work: {}").format(errore))
            barra.set_visible(False)
            tasto.set_label(_("Try again"))
            tasto.set_visible(True)

        def avvia(*_a):
            if esito["in_corso"]:
                return
            esito["in_corso"] = True
            tasto.set_visible(False)
            link.set_visible(False)
            threading.Thread(target=esegui, daemon=True).start()

        GLib.timeout_add(120, pulsa)
        tasto.connect("clicked", avvia)
        if not benvenuto:
            avvia()
        w.present()

    app.connect("activate", attiva)
    app.run([sys.argv[0]])
    _svuota_schermo()
    return esito["ok"]


def _svuota_schermo():
    """La chiusura della finestra deve arrivare allo schermo: poi questo processo aspetta solo che finisca l'app."""
    from gi.repository import Gdk
    if schermo := Gdk.Display.get_default():
        schermo.sync()


def avviso(messaggio):
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, Gtk
    app = Gtk.Application(application_id=ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def attiva(a):
        w = Gtk.ApplicationWindow(application=a, title="JW Library", default_width=360, resizable=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=24, margin_bottom=24,
                      margin_start=24, margin_end=24)
        box.append(Gtk.Label(label=messaggio, wrap=True))
        b = Gtk.Button(label=_("Close"), halign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_a: w.destroy())
        box.append(b)
        w.set_child(box)
        w.present()
    app.connect("activate", attiva)
    app.run([sys.argv[0]])


def prima_installazione(paths, stato):
    def lavoro(mostra):
        mostra(_("Downloading JW Library… {} of {} MB").format(0, "…"), 0)
        url, md5, dim = ultima_versione()
        ultimo = [0.0]

        def avanza(fatti, tot):
            if time.monotonic() - ultimo[0] > 0.2 or fatti == tot:
                ultimo[0] = time.monotonic()
                mostra(_("Downloading JW Library… {} of {} MB").format(fatti // 10**6, tot // 10**6), fatti / tot)
        apk = scarica(stato, url, md5, dim, avanza)
        mostra(_("Checking the file…"))
        try:
            verifica(apk)
        except Errore:
            apk.unlink(missing_ok=True)
            raise
        mostra(_("Preparing JW Library for this computer…"))
        installa(paths, apk)
        apk.unlink(missing_ok=True)
        stato.scrivi(controllo=time.time(), md5=md5)
    return finestra(lavoro, benvenuto=True)


def installa_pronto(paths, stato):
    def lavoro(mostra):
        mostra(_("Updating JW Library…"))
        prima = installata(paths)
        try:
            metti_da_parte(paths, stato)
        except (OSError, shutil.Error, Errore) as e:    # senza copia niente aggiornamento: si riprova al prossimo avvio
            print(f"jwl-linux: aggiornamento rimandato: {e!r}", file=sys.stderr)
            shutil.rmtree(stato.dir / "precedente.tmp", ignore_errors=True)
            stato.rimandato = str(e)
            return
        try:
            installa(paths, stato.pronto)
        except Exception as e:                      # resta la versione che c'è
            print(f"jwl-linux: aggiornamento non installato: {e!r}", file=sys.stderr)
        if installata(paths) != prima:
            stato.scrivi(prova=True, aggiornata=time.time())
        elif not stato.leggi().get("prova"):
            shutil.rmtree(stato.precedente, ignore_errors=True)
        stato.pronto.unlink(missing_ok=True)
    finestra(lavoro, titolo="JW Library")


def adatta_motore(blocco, stato, regia):
    """APK Starter incluso qui serve una sola app: niente voci di menu sue, finestra con il nostro identificativo,
    correzioni attive solo per JW Library."""
    comando, ambiente, esegui = cli.build_command, cli.build_env, cli.run_atl

    def in_prova(*a, **k):
        """Una versione appena aggiornata: se si blocca subito si riprova una volta, poi si torna indietro."""
        for tentativo in (1, 2):
            inizio = time.monotonic()
            rc = esegui(*a, **k)
            if time.monotonic() - inizio >= AVVIO:
                stato.scrivi(prova=False)
                return rc
            if rc in (0, 129, 130, 137, 143):       # chiusa da chi la usa o dal sistema: non dice ancora nulla
                return rc
            print(f"jwl-linux: la versione nuova si è bloccata ({rc}), tentativo {tentativo}", file=sys.stderr)
        FALLITA.set()
        cli.COMPILE_GRACE_S = 0
        return 0                                    # niente avviso di blocco: segue il ripristino

    def run_atl(*a, **k):
        try:
            if stato.leggi().get("prova") and stato.precedente.exists():
                return in_prova(*a, **k)
            return esegui(*a, **k)
        finally:
            if not FALLITA.is_set():                # segue solo l'ottimizzazione in sottofondo: si può riaprire subito
                CHIUSA.set()
                fcntl.flock(blocco, fcntl.LOCK_UN)

    def build_command(*a, **k):
        k["app_id"] = ID
        return comando(*a, **k)

    def build_env(paths, pkg, base):
        env = ambiente(paths, pkg, base)
        env["LD_PRELOAD"] = "/app/lib/jwl-linux/jwlinux.so"
        env["JWL_AVVISO"] = str(stato.avviso)
        if regia:
            env["JWL_TRASMETTI"] = regia.percorso
        env["FONTCONFIG_FILE"] = "/app/share/jwl-linux/fonts.conf"
        if os.path.exists("/proc/driver/nvidia/version"):
            env["LIBVA_DRIVER_NAME"] = "nessuno"    # la decodifica con la scheda NVIDIA chiude l'app
        return env

    cli.build_command, cli.build_env, cli.run_atl, cli.MENU_ENTRIES = build_command, build_env, run_atl, False


def main(argv):
    i18n.follow_desktop(os.environ)
    uri, indietro = [], argv == ["--precedente"]
    if indietro:                                    # a mano, se la versione nuova si apre ma ha difetti
        pass
    elif argv[:1] == ["--uri"]:
        uri = argv[1:2]
    elif len(argv) == 1 and ":" in argv[0] and not argv[0].startswith("-"):
        uri = argv
    elif argv:                                      # installare o aprire altre app non è previsto
        print("jwl-linux: questo programma esegue solo JW Library", file=sys.stderr)
        return 2
    os.environ["APK_STARTER_PROGRAM"] = "/app/bin/jwl-linux"
    paths = Paths.from_env(os.environ)
    i18n.setup(paths.prefix)
    stato = Stato(paths)
    with open(stato.dir / "aperta.lock", "w") as blocco:    # due copie insieme rovinerebbero le note
        try:
            fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            avviso(_("JW Library is already open."))
            return 0
        try:
            regia = trasmetti.Regia(paths.data_home, ITALIANO)
        except OSError as e:                        # senza trasmissione, ma l'app si apre
            print(f"jwl-linux: trasmissione non disponibile: {e!r}", file=sys.stderr)
            regia = None
        adatta_motore(blocco, stato, regia)
        s = stato.leggi()
        if (stato.precedente / "app.apk").exists():
            if s.get("ripristino") or indietro:
                if not torna_indietro(paths, stato):
                    return 1
            elif not s.get("prova") and not 0 <= time.time() - s.get("aggiornata", 0) < CONSERVA:
                shutil.rmtree(stato.precedente, ignore_errors=True)
        elif indietro:
            avviso(_("There is no previous version to go back to."))
            return 1
        if stato.pronto.exists() and installata(paths):
            installa_pronto(paths, stato)
        if not installata(paths) and not prima_installazione(paths, stato):
            return 1
        stato.avviso.unlink(missing_ok=True)
        threading.Thread(target=cerca_aggiornamento, args=(paths, stato), daemon=True).start()
        comando = [*(["--uri", uri[0]] if uri else []), PACCHETTO]
        try:
            rc = cli.main(comando, os.environ)
            if FALLITA.is_set():
                if not torna_indietro(paths, stato):
                    return 1
                FALLITA.clear()
                rc = cli.main(comando, os.environ)
            return rc
        finally:
            if regia:
                regia.chiudi()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
