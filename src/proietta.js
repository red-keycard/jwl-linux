// Proiezione di JW Library 26: eseguito da jwlinux.so nella pagina dell'app, in un ambiente separato dal suo.
// Apre una finestra vuota (la crea jwlinux.so sul secondo schermo) e vi disegna il video o l'immagine aperti.
// Risponde "" (niente da proiettare), "v" (video) o "i" (immagine). La finestra la chiude jwlinux.so.
(attivo => {
	const J = globalThis.jwl ??= {
		finestra: null, tela: null, sorgente: null, indirizzo: "",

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

		passo(attivo) {
			const e = J.trova();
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
	return J.passo(attivo);
})
