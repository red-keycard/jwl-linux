# SPDX-License-Identifier: GPL-3.0-or-later
"""Trasmette via Wi-Fi il video, l'audio o l'immagine aperti in JW Library.

Tre destinazioni, tutte nella rete locale e senza librerie esterne:
  - Chromecast e Google TV (protocollo Cast, ricerca mDNS);
  - smart TV e altri lettori DLNA (UPnP AVTransport, ricerca SSDP);
  - una pagina web, da aprire con il browser di qualsiasi TV, tablet o PC.
Il dispositivo riproduce da solo il file: qui si mandano solo i comandi, seguendo quelli dati nell'app.

jwlinux.so si collega al socket JWL_TRASMETTI e manda una riga per volta:
  apri | scelta ID | stato JSON      (JSON vuoto: nulla di aperto)
e riceve:  B<tab>sempre<tab>testo del pulsante | M<tab>id<tab>testo… (menu; id vuoto: solo testo)
           F<tab>indirizzo locale dei file scaricati (vedi src/scaricati.js)
           S<tab>0|1 (audio del PC spento) | T<tab>n (sessione da seguire, 0 = nessuna)"""
import base64
import fcntl
import html
import http.client
import json
import mimetypes
import os
import re
import secrets
import select
import socket
import ssl
import struct
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = 8765
HOST_MEDIA = (".jw-cdn.org", ".jw.org")
TIPI = {".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".mp3": "audio/mpeg", ".m4a": "audio/mp4",
        ".aac": "audio/aac", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif",
        ".webp": "image/webp"}
CERCA = 5                   # secondi di ricerca dei dispositivi, ripetuta finché il menu è aperto
SALTO = 2.5                 # secondi: oltre, la posizione nell'app è stata spostata a mano
VUOTO = 3                   # secondi senza nulla di aperto prima di fermare il dispositivo
MASSIMO_TESTO = 1 << 18     # risposte dei dispositivi
MASSIMA_RIGA = 64 << 20     # un'immagine in base64

IT = {
    "Cast": "Trasmetti",
    "Casting": "In onda",
    "Cast over Wi-Fi": "Trasmetti via Wi-Fi",
    "Looking for devices…": "Cerco i dispositivi…",
    "No TV found on this network yet.": "Nessuna TV trovata in questa rete, per ora.",
    "Web page, for any TV, tablet or PC with a browser": "Pagina web, per TV, tablet o PC con un browser",
    "Close": "Chiudi",
    "Stop casting": "Interrompi la trasmissione",
    "On air on {}": "In onda su {}",
    "Connecting to {}…": "Mi collego a {}…",
    "On the other device, open the browser at:": "Sull'altro dispositivo apri il browser all'indirizzo:",
    "The other device must be on the same network.": "L'altro dispositivo deve essere nella stessa rete.",
    "This computer is not connected to a network.": "Questo computer non è collegato a una rete.",
    "{} does not answer.": "{} non risponde.",
    "{} cannot play this content.": "{} non riesce a riprodurre questo contenuto.",
    "Casting was stopped on {}.": "La trasmissione è stata chiusa su {}.",
    "audio only": "solo audio",
    "Tap to start": "Tocca per iniziare",
    "Waiting for JW Library…": "In attesa di JW Library…",
}


class Errore(Exception):
    pass


def pulito(testo, n=60):
    """Testi che arrivano da dispositivi e pagine: una riga sola, breve."""
    return re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in str(testo))).strip()[:n]


# ---- rete ----

def indirizzi():
    """Indirizzi IPv4 delle schede di rete vere: niente Docker, macchine virtuali o VPN. Prima il Wi-Fi."""
    trovati = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for _n, nome in socket.if_nameindex():
            base = Path("/sys/class/net") / nome
            if not (base / "device").exists():
                continue
            try:
                ip = socket.inet_ntoa(fcntl.ioctl(s, 0x8915, struct.pack("256s", nome.encode()[:15]))[20:24])
            except OSError:
                continue
            trovati.append((not (base / "wireless").exists() and not nome.startswith("wl"), ip))
    return [ip for _ordine, ip in sorted(trovati)]


def mio_indirizzo(verso):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((verso, 9))
        return s.getsockname()[0]


def _nome_dns(d, i):
    parti, salti, fine = [], 0, None
    while True:
        n = d[i]
        if n & 0xC0 == 0xC0:
            fine = fine or i + 2
            i = (n & 0x3F) << 8 | d[i + 1]
            salti += 1
            if salti > 20:
                raise ValueError("nome DNS non valido")
        elif n:
            parti.append(d[i + 1:i + 1 + n].decode("utf-8", "replace"))
            i += 1 + n
        else:
            return ".".join(parti), fine or i + 1


def leggi_mdns(d):
    """Dispositivi Cast in una risposta mDNS: [(nome, ip, porta, solo audio)]."""
    domande, n = struct.unpack("!H", d[4:6])[0], sum(struct.unpack("!HHH", d[6:12]))
    i, srv, txt, ind = 12, {}, {}, {}
    for _k in range(domande):
        i = _nome_dns(d, i)[1] + 4
    for _k in range(n):
        nome, i = _nome_dns(d, i)
        tipo, _classe, _ttl, lung = struct.unpack("!HHIH", d[i:i + 10])
        i += 10
        if tipo == 33:
            srv[nome] = (struct.unpack("!H", d[i + 4:i + 6])[0], _nome_dns(d, i + 6)[0])
        elif tipo == 16:
            j, campi = i, {}
            while j < i + lung:
                chiave, _u, valore = d[j + 1:j + 1 + d[j]].decode("utf-8", "replace").partition("=")
                campi[chiave] = valore
                j += 1 + d[j]
            txt[nome] = campi
        elif tipo == 1 and lung == 4:
            ind[nome] = socket.inet_ntoa(d[i:i + 4])
        i += lung
    esito = []
    for nome, (porta, host) in srv.items():
        if nome.endswith("_googlecast._tcp.local") and host in ind:
            t = txt.get(nome, {})
            ca = t.get("ca", "")
            esito.append((pulito(t.get("fn") or t.get("md") or nome.split(".")[0]), ind[host], porta,
                          ca.isdigit() and not int(ca) & 1))
    return esito


DOMANDA = b"\0\0\0\0\0\1\0\0\0\0\0\0\x0b_googlecast\x04_tcp\x05local\0\0\x0c\x80\x01"
SSDP = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\n"
        "ST: urn:schemas-upnp-org:device:MediaRenderer:1\r\n\r\n").encode()


def cerca(trovato, fermati, durata=CERCA):
    """Chiama trovato(dispositivo) per ogni TV che risponde."""
    prese, visti = {}, set()
    for ip in indirizzi():
        for messaggio, dove in ((DOMANDA, ("224.0.0.251", 5353)), (SSDP, ("239.255.255.250", 1900))):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
                s.bind((ip, 0))
            except OSError:
                s.close()
                continue
            prese[s] = (messaggio, dove)
    inizio, prossimo = time.monotonic(), 0
    try:
        while prese and not fermati.is_set() and time.monotonic() - inizio < durata:
            if time.monotonic() >= prossimo:        # i messaggi multicast possono perdersi: si ripetono
                prossimo = time.monotonic() + 1.5
                for s, (messaggio, dove) in prese.items():
                    try:
                        s.sendto(messaggio, dove)
                    except OSError:
                        pass
            for s in select.select(list(prese), [], [], .3)[0]:
                try:
                    d, (da, _porta) = s.recvfrom(9000)
                    if prese[s][0] is DOMANDA:
                        for nome, ip, porta, audio in leggi_mdns(d):
                            if ip == da and (ip, porta) not in visti:
                                visti.add((ip, porta))
                                trovato(Cast(nome, ip, porta, audio))
                    else:
                        m = re.search(rb"(?im)^location:\s*(\S+)", d)
                        url = m and m[1].decode("ascii", "replace")
                        if url and url not in visti and urllib.parse.urlsplit(url).hostname == da:
                            visti.add(url)
                            threading.Thread(target=_descrivi, args=(url, trovato), daemon=True).start()
                except (OSError, ValueError, IndexError, struct.error):
                    continue
    finally:
        for s in prese:
            s.close()


class _SenzaRinvii(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


LOCALE = urllib.request.build_opener(urllib.request.ProxyHandler({}), _SenzaRinvii)


def _descrivi(url, trovato):
    try:
        with LOCALE.open(url, timeout=4) as r:
            radice = ET.fromstring(r.read(MASSIMO_TESTO))
        for e in radice.iter():
            e.tag = e.tag.rpartition("}")[2]
        base = radice.findtext("URLBase") or url
        for s in radice.iter("service"):
            tipo = s.findtext("serviceType") or ""
            if ":AVTransport:" not in tipo:
                continue
            controllo = urllib.parse.urljoin(base, (s.findtext("controlURL") or "").strip())
            p = urllib.parse.urlsplit(controllo)
            if p.scheme == "http" and p.hostname == urllib.parse.urlsplit(url).hostname:
                trovato(Dlna(pulito(radice.findtext(".//friendlyName") or p.hostname), p.hostname, controllo, tipo))
            return
    except (OSError, ValueError, http.client.HTTPException, ET.ParseError):
        pass


# ---- contenuti e server locale ----

class Contenuto:
    """Un file aperto nell'app: indirizzo di jw.org, file scaricato, o immagine già in memoria."""

    def __init__(self, genere, chiave, titolo="", url="", file=None, dati=None, tipo=""):
        self.genere, self.chiave, self.titolo = genere, chiave, titolo
        self.url, self.file, self.dati = url, file, dati
        est = os.path.splitext(urllib.parse.urlsplit(url).path if url else str(file or ""))[1].lower()
        self.tipo = tipo or TIPI.get(est) or mimetypes.guess_type("x" + est)[0] or {
            "v": "video/mp4", "a": "audio/mpeg", "i": "image/jpeg"}[genere]
        self.nome = secrets.token_urlsafe(12) + (est if est in TIPI else
                                                 {"image/png": ".png", "image/webp": ".webp"}.get(self.tipo, ".jpg")
                                                 if genere == "i" else est)


def contenuto(stato, radice):
    """Dal messaggio di proietta.js. Accetta solo jw.org e i file dell'app."""
    genere, url, titolo = stato.get("k"), str(stato.get("u") or ""), pulito(stato.get("n") or "JW Library", 120)
    if genere not in ("v", "a", "i") or not url:
        return None
    if stato.get("b"):
        testa, _v, dati = str(stato["b"]).partition(",")
        tipo = testa.removeprefix("data:").split(";")[0]
        return Contenuto(genere, url, titolo, dati=base64.b64decode(dati),
                         tipo=tipo if tipo in TIPI.values() else "image/jpeg")
    p = urllib.parse.urlsplit(url)
    if p.hostname in ("http.asset.localhost", "asset.localhost", "127.0.0.1"):
        file = scaricato(p.path[1:] if p.hostname != "127.0.0.1" else p.path.split("/", 3)[-1], radice)
        return file and Contenuto(genere, url, titolo, file=file)
    if p.scheme == "https" and (p.hostname or "").endswith(HOST_MEDIA):
        return Contenuto(genere, url, titolo, url=url)
    return None


def scaricato(codice, radice):
    """Il file dal suo percorso codificato, solo se è un contenuto scaricato da JW Library."""
    file = Path(urllib.parse.unquote(codice)).resolve()
    if file.is_relative_to(radice.resolve()) and "/files/data/partitions/" in str(file) \
            and file.suffix.lower() in TIPI and file.is_file():
        return file
    return None


class Server:
    """Serve i contenuti in onda, a un indirizzo casuale ciascuno, e la pagina web quando è quella la destinazione."""

    def __init__(self, testi, locale=None):
        """locale: cartella dei dati, per servire i file scaricati all'app e a nessun altro."""
        self.radice, self.segreto = locale, secrets.token_urlsafe(24)
        self.contenuti, self.pagina, self.testi, self.uno = {}, None, testi, threading.Lock()
        noi = self

        class Risposte(BaseHTTPRequestHandler):
            protocol_version, server_version, sys_version, timeout = "HTTP/1.1", "jwl-linux", "", 60

            def do_GET(self):
                noi.rispondi(self)
            do_HEAD = do_GET

            def log_message(self, *a):
                pass

        ThreadingHTTPServer.daemon_threads = True
        for porta in (*(() if locale else range(PORTA, PORTA + 10)), 0):
            try:
                self.http = ThreadingHTTPServer(("127.0.0.1" if locale else "0.0.0.0", porta), Risposte)
                break
            except OSError:
                if not porta:
                    raise
        self.http.handle_error = lambda *a: None
        self.porta = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def chiudi(self):
        self.http.shutdown()
        self.http.server_close()

    def offri(self, c):
        with self.uno:
            self.contenuti[c.nome] = c
            for vecchio in list(self.contenuti)[:-6]:       # chi sta ancora leggendo il precedente finisce
                del self.contenuti[vecchio]

    def indirizzo(self, c, verso):
        self.offri(c)
        return f"http://{mio_indirizzo(verso)}:{self.porta}/m/{c.nome}"

    def rispondi(self, h):
        try:
            # un sito aperto su un altro dispositivo non deve poter leggere qui usando un nome che punta a questo PC
            if not re.fullmatch(r"[0-9.]+(:\d+)?", h.headers.get("Host", "")):
                return self.testo(h, 403, "text/plain", "")
            via = urllib.parse.urlsplit(h.path).path
            if self.radice:
                _vuoto, cartella, segreto, codice = (via.split("/", 3) + [""] * 3)[:4]
                buono = cartella == "f" and secrets.compare_digest(segreto.encode(), self.segreto.encode())
                file = scaricato(codice, self.radice) if buono else None
                return self.media(h, Contenuto("v", "", file=file)) if file else self.testo(h, 404, "text/plain", "")
            if via.startswith("/m/"):
                c = self.contenuti.get(via[3:])
                return self.media(h, c) if c else self.testo(h, 404, "text/plain", "")
            if self.pagina and via == "/":
                return self.testo(h, 200, "text/html", self.html())
            if self.pagina and via == "/stato":
                return self.testo(h, 200, "application/json", json.dumps(self.pagina.situazione()))
            self.testo(h, 404, "text/plain", "")
        except (OSError, http.client.HTTPException, ValueError):
            h.close_connection = True

    def testo(self, h, codice, tipo, testo):
        dati = testo.encode()
        h.send_response(codice)
        h.send_header("Content-Type", tipo + "; charset=utf-8")
        h.send_header("Content-Length", str(len(dati)))
        h.send_header("Cache-Control", "no-store")
        h.send_header("X-Content-Type-Options", "nosniff")
        h.end_headers()
        if h.command != "HEAD":
            h.wfile.write(dati)

    def media(self, h, c):
        h.close_connection = True
        if c.url:
            return self.da_jw(h, c)
        totale = len(c.dati) if c.dati is not None else c.file.stat().st_size
        da, a, codice = 0, totale - 1, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", h.headers.get("Range", "").strip())
        if m and (m[1] or m[2]):
            if m[1]:
                da, a = int(m[1]), min(int(m[2] or a), a)
            else:
                da = max(0, totale - int(m[2]))
            codice = 206
            if da > a:
                h.send_response(416)
                h.send_header("Content-Range", f"bytes */{totale}")
                h.send_header("Content-Length", "0")
                return h.end_headers()
        h.send_response(codice)
        self.intestazioni(h, c, a - da + 1, f"bytes {da}-{a}/{totale}" if codice == 206 else "")
        if h.command == "HEAD":
            return
        if c.dati is not None:
            h.wfile.write(c.dati[da:a + 1])
            return
        with open(c.file, "rb") as f:
            f.seek(da)
            resta = a - da + 1
            while resta and (pezzo := f.read(min(1 << 18, resta))):
                h.wfile.write(pezzo)
                resta -= len(pezzo)

    def da_jw(self, h, c):
        """Molte TV non aprono gli indirizzi https: il file passa da qui."""
        r = urllib.request.Request(c.url, method=h.command, headers={"User-Agent": "jwl-linux"})
        if h.headers.get("Range"):
            r.add_header("Range", h.headers["Range"])
        try:
            risposta = urllib.request.urlopen(r, timeout=30)
        except urllib.error.HTTPError as e:
            return self.testo(h, e.code if e.code in (404, 416) else 502, "text/plain", "")
        with risposta:
            h.send_response(risposta.status)
            self.intestazioni(h, c, risposta.headers.get("Content-Length"), risposta.headers.get("Content-Range"))
            if h.command != "HEAD":
                while pezzo := risposta.read(1 << 16):
                    h.wfile.write(pezzo)

    def intestazioni(self, h, c, lunghezza, intervallo):
        h.send_header("Content-Type", c.tipo)
        if lunghezza is not None:
            h.send_header("Content-Length", str(lunghezza))
        if intervallo:
            h.send_header("Content-Range", intervallo)
        h.send_header("Accept-Ranges", "bytes")
        h.send_header("Access-Control-Allow-Origin", "*")       # il ricevitore Cast e' una pagina di Google
        h.send_header("transferMode.dlna.org", "Interactive" if c.genere == "i" else "Streaming")
        h.send_header("contentFeatures.dlna.org", DLNA_OPZIONI[c.genere == "i"])
        h.send_header("Connection", "close")
        h.end_headers()

    def html(self):
        t = self.testi
        return (PAGINA.replace("@TOCCA@", html.escape(t("Tap to start")))
                .replace("@ATTESA@", html.escape(t("Waiting for JW Library…"))))


# Codice semplice apposta: deve funzionare anche nei browser delle TV meno recenti.
PAGINA = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>JW Library</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
html,body{margin:0;height:100%;background:#000;color:#ccc;font-family:sans-serif;overflow:hidden}
video,img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:contain;display:none}
#t{position:absolute;left:0;right:0;top:45%;text-align:center;font-size:28px;padding:0 20px}
#b{position:absolute;left:0;top:0;width:100%;height:100%;border:0;background:#4a3a7c;color:#fff;font-size:34px}
</style></head><body><video id="v" playsinline></video><img id="i" alt=""><div id="t">@ATTESA@</div>
<button id="b" autofocus>@TOCCA@</button><script>
(function(){
var v=document.getElementById('v'),i=document.getElementById('i'),t=document.getElementById('t'),
b=document.getElementById('b'),n=-1,via=false,s=null;
function mostra(k){v.style.display=k=='v'?'block':'none';i.style.display=k=='i'?'block':'none';
 t.style.display=k=='v'||k=='i'?'none':'block';}
function segui(){
 if(!s||!via)return;
 if(s.n!==n){n=s.n;
  if(s.k=='v'||s.k=='a'){t.textContent=s.titolo;v.src=s.u;v.load();mostra(s.k)}
  else{v.pause();v.removeAttribute('src');v.load();if(s.k=='i')i.src=s.u;t.textContent='@ATTESA@';mostra(s.k)}}
 if(s.k!='v'&&s.k!='a'||!v.duration)return;
 if(s.fine)return;                       /* nell'app e' finito: qui arriva in fondo da solo */
 if(Math.abs(v.currentTime-s.t)>(s.p?0.3:1.5)&&!v.seeking)v.currentTime=s.t;
 if(s.p&&!v.paused)v.pause();
 if(!s.p&&v.paused&&!v.ended){var q=v.play();if(q&&q['catch'])q['catch'](function(){})}}
function chiedi(){var x=new XMLHttpRequest();x.open('GET','/stato',true);x.timeout=4000;
 x.onload=function(){if(x.status==200){s=JSON.parse(x.responseText);segui()}else spento();setTimeout(chiedi,600)};
 x.onerror=x.ontimeout=function(){spento();setTimeout(chiedi,2000)};x.send()}
function spento(){if(n!==-1){n=-1;v.pause();v.removeAttribute('src');v.load();t.textContent='@ATTESA@';mostra('')}}
b.onclick=function(){via=true;b.style.display='none';
 var q=v.play();if(q&&q['catch'])q['catch'](function(){});      /* permette poi l'avvio con l'audio */
 var d=document.documentElement,f=d.requestFullscreen||d.webkitRequestFullscreen;
 if(f)try{var r=f.call(d);if(r&&r['catch'])r['catch'](function(){})}catch(e){}
 segui()};
chiedi()})();
</script></body></html>"""


# ---- destinazioni ----
# Ognuna ha: carica(contenuto, secondi, in pausa), pausa(), riprendi(), sposta(secondi), svuota(), ferma()

class Web:
    solo_audio, id = False, "web"

    def __init__(self, nome):
        self.nome, self.server, self.ora = nome, None, {"n": 0, "k": "", "u": "", "titolo": "", "t": 0, "p": True}
        self.quando, self.fine = time.monotonic(), False

    def collega(self, server):
        self.server, server.pagina = server, self

    def situazione(self):
        s = dict(self.ora, fine=self.fine)
        if not s["p"]:
            s["t"] += time.monotonic() - self.quando
        return s

    def segna(self, t, p):
        self.ora.update(t=t, p=p)
        self.quando = time.monotonic()

    def carica(self, c, t, p):
        self.server.offri(c)
        self.fine = False
        self.ora = {"n": self.ora["n"] + 1, "k": c.genere, "u": c.url or "/m/" + c.nome, "titolo": c.titolo,
                    "t": t, "p": p}
        self.quando = time.monotonic()

    def svuota(self):
        self.ora = {"n": self.ora["n"] + 1, "k": "", "u": "", "titolo": "", "t": 0, "p": True}

    def pausa(self):
        self.segna(self.situazione()["t"], True)

    def riprendi(self):
        self.segna(self.ora["t"], False)

    def sposta(self, t):
        self.segna(t, self.ora["p"])

    def ferma(self):
        if self.server:
            self.server.pagina = None

    def viva(self):
        return True


DLNA_OPZIONI = ("DLNA.ORG_OP=01;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000",
                "DLNA.ORG_OP=00;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=00d00000000000000000000000000000")


class Dlna:
    solo_audio = False

    def __init__(self, nome, ip, controllo, servizio):
        self.nome, self.ip, self.controllo, self.servizio, self.id = nome, ip, controllo, servizio, "d" + controllo
        self.server = None

    def collega(self, server):
        self.server = server

    def azione(self, nome, **campi):
        corpo = ('<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
                 's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{0} xmlns:u="{1}">'
                 "<InstanceID>0</InstanceID>{2}</u:{0}></s:Body></s:Envelope>").format(
            nome, html.escape(self.servizio),
            "".join(f"<{k}>{html.escape(str(v))}</{k}>" for k, v in campi.items()))
        r = urllib.request.Request(self.controllo, corpo.encode(), {
            "Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{self.servizio}#{nome}"',
            "User-Agent": "jwl-linux"})
        with LOCALE.open(r, timeout=8) as risposta:
            return risposta.read(MASSIMO_TESTO).decode("utf-8", "replace")

    def campo(self, azione, nome):
        m = re.search(f"<{nome}[^>]*>([^<]*)</{nome}>", self.azione(azione))
        return m[1] if m else ""

    def aspetta(self, stati, secondi):
        fine = time.monotonic() + secondi
        while time.monotonic() < fine:
            if self.campo("GetTransportInfo", "CurrentTransportState") in stati:
                return True
            time.sleep(.4)
        return False

    def carica(self, c, t, p):
        try:                                        # molte TV non cambiano contenuto se non sono ferme
            self.azione("Stop")
        except OSError:
            pass
        url = self.server.indirizzo(c, self.ip)
        classe = {"v": "videoItem.movie", "a": "audioItem.musicTrack", "i": "imageItem.photo"}[c.genere]
        dati = ('<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
                'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
                '<item id="0" parentID="-1" restricted="1"><dc:title>{}</dc:title><upnp:class>object.item.{}</upnp:class>'
                '<res protocolInfo="http-get:*:{}:{}">{}</res></item></DIDL-Lite>').format(
            html.escape(c.titolo), classe, c.tipo, DLNA_OPZIONI[c.genere == "i"], html.escape(url))
        self.azione("SetAVTransportURI", CurrentURI=url, CurrentURIMetaData=dati)
        self.azione("Play", Speed=1)
        if c.genere == "i":
            return
        if t > SALTO or p:
            self.aspetta(("PLAYING", "PAUSED_PLAYBACK"), 12)
            if t > SALTO:
                self.sposta(t)
            if p:
                self.pausa()

    def pausa(self):
        self.azione("Pause")

    def riprendi(self):
        self.azione("Play", Speed=1)

    def sposta(self, t):
        t = int(t)
        self.azione("Seek", Unit="REL_TIME", Target=f"{t // 3600}:{t // 60 % 60:02}:{t % 60:02}")

    def svuota(self):
        self.azione("Stop")

    def ferma(self):
        try:
            self.azione("Stop")
        except (OSError, http.client.HTTPException):
            pass

    def viva(self):
        return True


def _varint(n):
    fuori = bytearray()
    while n > 127:
        fuori.append(n & 127 | 128)
        n >>= 7
    return bytes(fuori + bytes([n]))


def cast_scrivi(da, a, spazio, testo):
    """CastMessage in formato protobuf: sei campi, scritti a mano per non includere una libreria."""
    m = b"\x08\x00"
    for campo, valore in ((2, da), (3, a), (4, spazio)):
        valore = valore.encode()
        m += bytes([campo << 3 | 2]) + _varint(len(valore)) + valore
    testo = testo.encode()
    m += b"\x28\x00\x32" + _varint(len(testo)) + testo
    return struct.pack("!I", len(m)) + m


def cast_leggi(m):
    campi, i = {}, 0

    def varint():
        nonlocal i
        n = s = 0
        while True:
            b = m[i]
            i += 1
            n |= (b & 127) << s
            s += 7
            if b < 128:
                return n
    while i < len(m):
        chiave = varint()
        if chiave & 7 == 0:
            campi[chiave >> 3] = varint()
        elif chiave & 7 == 2:
            n = varint()
            campi[chiave >> 3] = m[i:i + n]
            i += n
        else:
            raise ValueError("messaggio Cast non valido")
    return tuple(campi.get(k, b"").decode("utf-8", "replace") for k in (2, 3, 4, 6))


class Cast:
    RICEVITORE = "CC1AD845"     # "Default Media Receiver": il lettore standard presente su ogni dispositivo Cast
    CONN, VITA, RIC, MEDIA = ("urn:x-cast:com.google.cast." + x for x in
                              ("tp.connection", "tp.heartbeat", "receiver", "media"))

    def __init__(self, nome, ip, porta, solo_audio):
        self.nome, self.ip, self.porta, self.solo_audio, self.id = nome, ip, porta, solo_audio, f"c{ip}:{porta}"
        self.server = self.presa = None
        self.n, self.attese, self.uno = 0, {}, threading.Lock()
        self.sessione = self.canale = ""
        self.media, self.chiusa = None, False

    def collega(self, server):
        self.server = server
        # I dispositivi Cast hanno un certificato proprio, non legato a un nome: il protocollo non prevede il controllo
        # usuale. Si parla solo con l'indirizzo scelto, nella rete locale, e non si manda nulla di riservato.
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
        self.presa = ctx.wrap_socket(socket.create_connection((self.ip, self.porta), timeout=6))
        self.presa.settimeout(20)
        threading.Thread(target=self.ascolta, daemon=True).start()
        threading.Thread(target=self.battito, daemon=True).start()
        self.manda("receiver-0", self.CONN, {"type": "CONNECT", "origin": {}})
        self.avvia()

    def avvia(self):
        r = self.chiedi("receiver-0", self.RIC, {"type": "LAUNCH", "appId": self.RICEVITORE}, 20)
        for a in (r.get("status") or {}).get("applications") or []:
            if a.get("appId") == self.RICEVITORE:
                self.sessione, self.canale = a["sessionId"], a["transportId"]
                self.manda(self.canale, self.CONN, {"type": "CONNECT", "origin": {}})
                return
        raise Errore("LAUNCH: " + str(r.get("type")))

    def manda(self, a, spazio, dati):
        m = cast_scrivi("sender-jwl", a, spazio, json.dumps(dati))
        with self.uno:
            self.presa.sendall(m)

    def chiedi(self, a, spazio, dati, secondi=10):
        """Manda una richiesta e aspetta la risposta con lo stesso numero."""
        self.n += 1
        n, attesa = self.n, [threading.Event(), None]
        self.attese[n] = attesa
        try:
            self.manda(a, spazio, {**dati, "requestId": n})
            fine = time.monotonic() + secondi
            while not attesa[0].wait(.2):
                if self.chiusa or time.monotonic() > fine:
                    raise Errore(dati["type"] + ": nessuna risposta")
            return attesa[1]
        finally:
            self.attese.pop(n, None)

    def _riempi(self, n):
        d = b""
        while len(d) < n:
            pezzo = self.presa.recv(n - len(d))
            if not pezzo:
                raise OSError("collegamento chiuso")
            d += pezzo
        return d

    def ascolta(self):
        try:
            while True:
                n = struct.unpack("!I", self._riempi(4))[0]
                if n > 1 << 20:
                    raise ValueError("messaggio troppo lungo")
                da, _a, spazio, testo = cast_leggi(self._riempi(n))
                if not testo:
                    continue
                d = json.loads(testo)
                if not isinstance(d, dict):
                    continue
                tipo = d.get("type")
                if tipo == "PING":
                    self.manda(da, self.VITA, {"type": "PONG"})
                elif tipo == "RECEIVER_STATUS" and self.sessione:
                    app = (d.get("status") or {}).get("applications") or []
                    if not any(a.get("sessionId") == self.sessione for a in app):
                        break                       # chiuso dal telecomando, o un'altra app ha preso il posto
                elif tipo == "CLOSE" and da == self.canale:
                    break
                elif tipo == "MEDIA_STATUS":
                    for s in d.get("status") or []:
                        self.media = s.get("mediaSessionId", self.media)
                attesa = self.attese.get(d.get("requestId"))
                if attesa:
                    attesa[1] = d
                    attesa[0].set()
        except (OSError, ValueError, KeyError, IndexError, struct.error, AttributeError):
            pass
        self.chiusa = True

    def battito(self):
        while not self.chiusa:
            time.sleep(5)
            try:
                self.manda("receiver-0", self.VITA, {"type": "PING"})
            except OSError:
                self.chiusa = True

    def carica(self, c, t, p):
        # il ricevitore apre da solo gli indirizzi di jw.org; i file del PC li prende da qui
        url = c.url or self.server.indirizzo(c, self.ip)
        r = self.chiedi(self.canale, self.MEDIA, {
            "type": "LOAD", "autoplay": not p, "currentTime": 0 if c.genere == "i" else t,
            "media": {"contentId": url, "contentType": c.tipo, "streamType": "NONE" if c.genere == "i" else "BUFFERED",
                      "metadata": {"metadataType": 0, "title": c.titolo}}}, 25)
        if r.get("type") != "MEDIA_STATUS":
            raise NonRiproducibile(str(r.get("type")))

    def comando(self, tipo, **k):
        if self.media is not None:
            self.chiedi(self.canale, self.MEDIA, {"type": tipo, "mediaSessionId": self.media, **k})

    def pausa(self):
        self.comando("PAUSE")

    def riprendi(self):
        self.comando("PLAY")

    def sposta(self, t):
        self.comando("SEEK", currentTime=t)

    def svuota(self):
        self.comando("STOP")
        self.media = None

    def ferma(self):
        if self.presa and not self.chiusa:
            try:
                self.chiedi("receiver-0", self.RIC, {"type": "STOP", "sessionId": self.sessione}, 4)
            except (OSError, Errore):
                pass
        self.chiusa = True
        if self.presa:
            self.presa.close()

    def viva(self):
        return not self.chiusa


class NonRiproducibile(Errore):
    pass


# ---- regia ----

class Regia:
    def __init__(self, radice, italiano):
        self.radice, self.testi = Path(radice), (lambda t: IT.get(t, t)) if italiano else (lambda t: t)
        self.cartella = tempfile.mkdtemp(prefix="jwl-")         # /tmp del Flatpak: privata, e percorso breve
        self.percorso = os.path.join(self.cartella, "trasmetti")
        self.ascolto = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.ascolto.bind(self.percorso)
        self.ascolto.listen(1)
        self.presa = None
        self.uno = threading.RLock()
        self.menu, self.messaggio, self.dispositivi = False, "", {}
        self.fermati = threading.Event()
        self.server = self.attivo = None
        self.numero = 0                                         # sessione in corso; cambia a ogni scelta
        self.stato, self.arrivato, self.collegata = {}, 0, False
        self.ultima_riga = {}
        self.locale = Server(self.testi, self.radice)
        threading.Thread(target=self.accetta, daemon=True).start()

    # -- con jwlinux.so --
    def accetta(self):
        while True:
            try:
                presa, _da = self.ascolto.accept()
            except OSError:
                return
            with self.uno:
                self.presa, self.ultima_riga = presa, {}
            self.manda("F", f"http://127.0.0.1:{self.locale.porta}/f/{self.locale.segreto}/")
            self.mostra()
            try:
                with presa.makefile("rb") as f:
                    while riga := f.readline(MASSIMA_RIGA):
                        try:
                            self.ricevi(riga.decode("utf-8", "replace").rstrip("\n"))
                        except Exception as e:                  # una riga sbagliata non ferma le altre
                            print(f"jwl-linux: trasmissione: {e!r}", file=sys.stderr)
            except OSError:
                pass
            self.interrompi()                                   # l'app si è chiusa
            self.chiudi_menu()

    def manda(self, *campi):
        riga = "\t".join(re.sub(r"[\t\n]", " ", str(c)) for c in campi)
        with self.uno:
            if not self.presa or self.ultima_riga.get(campi[0]) == riga:
                return
            self.ultima_riga[campi[0]] = riga
            try:
                self.presa.sendall(riga.encode() + b"\n")
            except OSError:
                self.presa = None

    def ricevi(self, riga):
        comando, _v, resto = riga.partition(" ")
        if comando == "stato":
            stato = json.loads(resto or "{}")
            if stato.get("b"):                                  # l'immagine arriva una volta sola
                self.immagine = {stato.get("u"): stato.pop("b")}
            self.arrivato, self.stato = time.monotonic(), stato
        elif comando == "apri":
            if self.menu:
                self.chiudi_menu()
            else:
                self.apri_menu()
        elif comando == "scelta":
            self.scegli(resto)

    # -- menu --
    def apri_menu(self):
        with self.uno:
            self.menu, self.fermati = True, threading.Event()
            if not self.attivo:
                self.dispositivi = {}
                threading.Thread(target=self.ricerca, args=(self.fermati,), daemon=True).start()
        self.mostra()

    def chiudi_menu(self):
        with self.uno:
            self.menu, self.messaggio = False, ""
            self.fermati.set()
        self.mostra()

    def ricerca(self, fermati):
        self.in_cerca = True
        for giro in range(12):                                  # un minuto, se il menu resta aperto
            cerca(self.trovato, fermati)
            self.in_cerca = giro < 1
            self.mostra()
            if fermati.wait(1):
                return

    in_cerca, immagine = True, {}

    def trovato(self, d):
        with self.uno:
            # lo stesso apparecchio può rispondere come Cast e come DLNA: Cast funziona meglio
            if isinstance(d, Dlna) and any(isinstance(x, Cast) and x.ip == d.ip for x in self.dispositivi.values()):
                return
            if isinstance(d, Cast):
                self.dispositivi = {k: x for k, x in self.dispositivi.items()
                                    if not (isinstance(x, Dlna) and x.ip == d.ip)}
            self.dispositivi.setdefault(d.id, d)
        self.mostra()

    def mostra(self):
        _ = self.testi
        with self.uno:
            voci = []
            if self.menu:
                voci += ["", _("Cast over Wi-Fi")]
                if self.messaggio:
                    voci += ["", self.messaggio]
                if self.attivo:
                    if isinstance(self.attivo, Web):
                        ip = indirizzi() if self.server else []
                        voci += ["", _("On the other device, open the browser at:") if ip or not self.server else
                                 _("This computer is not connected to a network.")]
                        for i in ip[:3]:
                            voci += ["", f"http://{i}:{self.server.porta}"]
                        voci += ["", _("The other device must be on the same network.")]
                    else:
                        voci += ["", _("On air on {}" if self.collegata else "Connecting to {}…").format(self.attivo.nome)]
                    voci += ["ferma", _("Stop casting")]
                else:
                    for d in sorted(self.dispositivi.values(), key=lambda d: d.nome.lower())[:8]:
                        voci += [d.id, d.nome + (f" ({_('audio only')})" if d.solo_audio else "")]
                    if not self.dispositivi:
                        voci += ["", _("Looking for devices…") if self.in_cerca else _("No TV found on this network yet.")]
                    voci += ["web", _("Web page, for any TV, tablet or PC with a browser")]
                voci += ["chiudi", _("Close")]
            self.manda("B", int(bool(self.attivo)), _("Casting") if self.attivo else _("Cast"))
            self.manda("T", self.numero if self.attivo else 0)
            self.manda("S", int(bool(self.attivo)))
            self.manda("M", *voci)

    def scegli(self, scelta):
        if scelta == "ferma":
            self.interrompi()
            self.chiudi_menu()
        elif scelta == "chiudi":
            self.chiudi_menu()
        else:
            with self.uno:
                d = Web("web") if scelta == "web" else self.dispositivi.get(scelta)
                if not d or self.attivo:
                    return
                if isinstance(d, Cast):                         # un oggetto nuovo per ogni collegamento
                    d = Cast(d.nome, d.ip, d.porta, d.solo_audio)
                self.fermati.set()
                self.numero += 1
                self.attivo, self.collegata, self.messaggio = d, False, ""
                self.stato, self.arrivato = {}, time.monotonic()
                threading.Thread(target=self.segui, args=(d, self.numero), daemon=True).start()
            self.mostra()

    # -- trasmissione --
    def interrompi(self, messaggio="", solo=None):
        with self.uno:
            if solo is not None and solo != self.numero:
                return
            d, self.attivo = self.attivo, None
            server, self.server = self.server, None
            self.messaggio = messaggio
            if d and messaggio:
                self.menu, self.dispositivi = True, {}
                self.fermati = threading.Event()
                threading.Thread(target=self.ricerca, args=(self.fermati,), daemon=True).start()
        if d:
            d.ferma()
        if server:
            server.chiudi()
        self.mostra()

    def segui(self, d, numero):
        """Porta il dispositivo dove si trova l'app: stesso contenuto, pausa e posizione."""
        _ = self.testi
        try:
            server = Server(self.testi)
            with self.uno:
                if numero != self.numero or not self.attivo:
                    server.chiudi()
                    return
                self.server = server
            d.collega(server)
            self.collegata = True
            self.menu = self.menu and isinstance(d, Web)        # la pagina web ha un indirizzo da leggere
            self.mostra()
            attuale, pausa, posizione, letto, rifiutato = None, True, 0., 0., None
            while numero == self.numero and self.attivo is d:
                time.sleep(.2)
                if not d.viva():
                    return self.interrompi(_("Casting was stopped on {}.").format(d.nome), numero)
                s, arrivato = self.stato, self.arrivato
                if not s.get("k"):
                    if attuale and not self.finito and time.monotonic() - self.pieno > VUOTO:
                        d.svuota()
                        attuale = None
                    continue
                self.pieno = time.monotonic()
                if arrivato == letto:
                    continue
                t, p, fine = float(s.get("t") or 0), bool(s.get("p")), bool(s.get("f"))
                chiave = (s["k"], s.get("u"))
                self.finito = fine
                if isinstance(d, Web):
                    d.fine = fine
                if chiave != attuale:
                    if fine or chiave == rifiutato or s.get("x"):   # x: l'immagine sta per arrivare
                        letto = arrivato
                        continue
                    c = contenuto({**s, "b": self.immagine.get(s.get("u"))}, self.radice)
                    if not c:
                        letto, rifiutato = arrivato, chiave
                        print("jwl-linux: contenuto non trasmissibile", file=sys.stderr)
                        continue
                    try:
                        d.carica(c, t, p)
                    except NonRiproducibile as e:
                        print(f"jwl-linux: {d.nome}: {e}", file=sys.stderr)
                        rifiutato, self.messaggio = chiave, _("{} cannot play this content.").format(d.nome)
                        self.menu = True
                        self.mostra()
                        continue
                    attuale, pausa, rifiutato = chiave, p, None
                    # durante il caricamento l'app è andata avanti: si riparte dalla posizione di ora, senza salti
                    letto = self.arrivato
                    posizione = float(self.stato.get("t") or t)
                    continue
                passati = arrivato - letto
                letto, atteso, posizione = arrivato, posizione + (0 if pausa else passati), t
                if s["k"] == "i" or fine:
                    continue
                if abs(t - atteso) > SALTO or (pausa and p and abs(t - atteso) > .5):
                    d.sposta(t)
                elif isinstance(d, Web):
                    d.segna(t, pausa)
                if p != pausa:
                    d.pausa() if p else d.riprendi()
                    pausa = p
        except (OSError, Errore, http.client.HTTPException, ValueError) as e:
            print(f"jwl-linux: {d.nome}: {e!r}", file=sys.stderr)
            self.interrompi(_("{} does not answer.").format(d.nome), numero)

    pieno, finito = 0., False

    def chiudi(self):
        self.chiudi_menu()
        self.interrompi()
        self.locale.chiudi()
        self.ascolto.close()
        try:
            os.unlink(self.percorso)
            os.rmdir(self.cartella)
        except OSError:
            pass
