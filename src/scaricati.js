// Video e audio scaricati, in JW Library 26: eseguito una volta da jwlinux.so nella pagina dell'app.
// Il lettore di WebKitGTK apre solo indirizzi http: quelli interni (asset.localhost) passano dal server locale di
// flatpak/trasmetti.py, raggiungibile solo da questo computer. "base" e' il suo indirizzo.
(base => {
	if (globalThis.jwlScaricati)
		return;
	globalThis.jwlScaricati = true;
	const cambia = v => {
		try {
			const u = new URL(v, location.href);
			return /(^|\.)asset\.localhost$/.test(u.hostname) ? base + u.pathname.slice(1) : v;
		} catch {
			return v;
		}
	};
	const tipi = [HTMLMediaElement, HTMLSourceElement];
	for (const T of tipi) {
		const d = Object.getOwnPropertyDescriptor(T.prototype, "src");
		Object.defineProperty(T.prototype, "src", { ...d, set(v) { d.set.call(this, cambia(String(v))); } });
	}
	const scrivi = Element.prototype.setAttribute;
	Element.prototype.setAttribute = function (nome, v) {
		const src = String(nome).toLowerCase() === "src" && tipi.some(T => this instanceof T);
		return scrivi.call(this, nome, src ? cambia(String(v)) : v);
	};
})
