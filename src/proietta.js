// Proiezione di JW Library 26: eseguito da jwlinux.so nella pagina dell'app, in un ambiente separato dal suo.
// Apre una finestra vuota (la crea jwlinux.so sul secondo schermo) e vi disegna il video o l'immagine aperti.
// Risponde "" (niente di aperto), "v" (video), "i" (immagine) o "a" (audio). La finestra la chiude jwlinux.so.
// Durante la trasmissione via Wi-Fi (sessione > 0) segue il contenuto in JSON, per flatpak/trasmetti.py.
((attivo, sessione) => {
	const J = globalThis.jwl ??= {
		finestra: null, tela: null, sorgente: null, indirizzo: "", sessione: 0, mandata: "", letta: "", dati: "",

		trova() {
			const galleria = document.querySelector(".cc-mediaGallery-content");
			if (galleria) {         // l'elemento piu' vicino al centro: gli altri sono gia' pronti ai lati
				let scelto = null, minima = innerWidth / 2;
				for (const e of galleria.querySelectorAll("img.cc-mediaGallery-media-image, video")) {
					const r = e.getBoundingClientRect(), d = Math.abs(r.x + r.width / 2 - innerWidth / 2);
					if (r.width > 1 && d < minima && (e.videoWidth || (e.complete && e.naturalWidth)))
						[scelto, minima] = [e, d];
				}
				return scelto;
			}
			return [...document.querySelectorAll("video")].find(v => v.videoWidth && v.readyState >= 2 && !v.ended &&
				(!v.paused || (v.currentTime > 0 && v.clientWidth > 1))) ?? null;  // fermo e fuori pagina: lasciato
		},

		apri() {
			if (J.finestra && !J.finestra.closed)
				return true;
			J.sorgente = null;
			J.finestra = open("", "jwl-proiezione");
			if (!J.finestra)
				return false;
			const d = J.finestra.document;
			d.body.style.cssText = "margin:0;background:#000;overflow:hidden;cursor:none";
			J.tela = d.createElement("canvas");
			J.tela.style.cssText = "display:block;width:100vw;height:100vh;object-fit:contain";
			d.body.replaceChildren(J.tela);
			return true;
		},

		disegna(e) {
			const w = e.videoWidth || e.naturalWidth, h = e.videoHeight || e.naturalHeight;
			if (!w || !h)
				return;
			if (J.tela.width !== w || J.tela.height !== h)
				[J.tela.width, J.tela.height] = [w, h];
			const c = J.tela.getContext("2d");
			if (!e.videoWidth)      // immagini trasparenti
				c.clearRect(0, 0, w, h);
			c.drawImage(e, 0, 0, w, h);
		},

		segui(e) {              // un disegno per ogni fotogramma nuovo
			if (J.sorgente !== e || !J.finestra || J.finestra.closed)
				return;
			J.disegna(e);
			e.requestVideoFrameCallback(() => J.segui(e));
		},

		audio() {
			return [...document.querySelectorAll("audio")].find(a => a.currentSrc && a.readyState && !a.error &&
				(!a.paused || a.currentTime > 0)) ?? null;
		},

		// Le immagini interne (jwlimg, blob) le legge solo l'app: i dati si mandano una volta per sessione
		leggi(u) {
			if (J.letta === u)
				return;
			[J.letta, J.dati] = [u, ""];
			fetch(u).then(r => r.ok ? r.blob() : Promise.reject()).then(b => {
				const l = new FileReader();
				l.onload = () => { if (J.letta === u) J.dati = l.result; };
				l.readAsDataURL(b);
			}).catch(() => {});
		},

		racconta(e, tipo) {
			const u = e.currentSrc, o = { k: tipo, u: u.startsWith("data:") ? u.length + u.slice(0, 99) : u, n: navigator.mediaSession?.metadata?.title ?? "" };
			if (tipo !== "i")
				return JSON.stringify({ ...o, t: e.currentTime, p: e.paused && !e.ended, f: e.ended });
			o.n = e.alt || "";
			if (/^(http:\/\/jwlimg\.|blob:|data:)/.test(u) && J.mandata !== u) {
				J.leggi(u);
				if (J.dati)
					[o.b, J.mandata] = [J.dati, u];
				else
					o.x = 1;
			}
			return JSON.stringify(o);
		},

		passo(attivo, sessione) {
			if (J.sessione !== sessione)
				[J.sessione, J.mandata, J.letta, J.dati] = [sessione, "", "", ""];
			const e = J.trova(), tipo = J.proietta(e, attivo), a = tipo ? null : J.audio() ?? J.finito();
			const chi = e ?? a;
			if (!chi)
				return "";
			const k = tipo || (a.tagName === "VIDEO" ? "v" : "a");
			return (e || a.tagName === "AUDIO" ? k : "") + (sessione ? "\n" + J.racconta(chi, k) : "");
		},

		finito() {              // un video arrivato in fondo: sulla TV puo' mancare ancora qualche secondo
			return [...document.querySelectorAll("video")].find(v => v.videoWidth && v.ended) ?? null;
		},

		proietta(e, attivo) {
			if (!e)
				return "";
			if (attivo && J.apri()) {
				if (J.sorgente !== e || J.indirizzo !== e.currentSrc) {
					const nuova = J.sorgente !== e;
					J.sorgente = e;
					J.indirizzo = e.currentSrc;
					if (e.videoWidth && nuova)
						J.segui(e);
					else
						J.disegna(e);
				} else if (e.paused) {  // spostandosi in pausa non arriva nessun fotogramma
					J.disegna(e);
				}
			}
			return e.videoWidth ? "v" : "i";
		},
	};
	return J.passo(attivo, sessione);
})
