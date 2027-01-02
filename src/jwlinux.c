/* SPDX-License-Identifier: GPL-3.0-or-later */
/* jwlinux.c - correzioni e secondo schermo per JW Library in APK Starter (android-translation-layer).
 *
 * Si carica con LD_PRELOAD. Non modifica ne' l'app ne' APK Starter:
 *   1. g_malloc():                       evita il crash "free(): invalid pointer" (struct data_load.uri non impostato)
 *   2. webkit_web_view_load_bytes():     il visualizzatore dell'app mostra le immagini, che WebKit rifiutava
 *   3. surface_view_widget_set_texture(): i fotogrammi dei video, da copiare sul secondo schermo
 *   4. gtk_application_window_new():     avvia il controllo del secondo schermo; video e immagini di JW Library 26 li
 *                                        disegna proietta.js, eseguito nella pagina dell'app
 *   5. activity_pages_add_dialog():      dopo un cambio di tema i riquadri (es. "Ripristina backup") tornano visibili
 *   6. webkit_web_context_register_uri_scheme(): le richieste interne dell'app (JW Library 26) si servono in parallelo,
 *                                        e i file scaricati (video, audio, immagini) si leggono da qui
 *   7. trasmissione via Wi-Fi:           pulsante e menu; la parte di rete e' in flatpak/trasmetti.py
 * Se una versione futura non ha piu' questi simboli, la funzione relativa resta semplicemente inattiva.
 *
 * GTK e' gia' nel processo: i simboli si cercano a runtime, quindi per compilare basta gcc (vedi Makefile).
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>

typedef void Obj;
typedef struct { float x, y, w, h; } Rett;

#define FUNZIONI(F) \
	F(Obj *, gtk_widget_get_first_child, Obj *) \
	F(Obj *, gtk_widget_get_next_sibling, Obj *) \
	F(Obj *, gtk_widget_get_parent, Obj *) \
	F(const char *, gtk_widget_get_name, Obj *) \
	F(int, gtk_widget_get_width, Obj *) \
	F(int, gtk_widget_get_height, Obj *) \
	F(int, gtk_widget_get_mapped, Obj *) \
	F(int, gtk_widget_compute_bounds, Obj *, Obj *, Rett *) \
	F(void, gtk_widget_set_visible, Obj *, int) \
	F(void, gtk_widget_set_halign, Obj *, int) \
	F(void, gtk_widget_set_valign, Obj *, int) \
	F(void, gtk_widget_set_margin_top, Obj *, int) \
	F(void, gtk_widget_set_margin_bottom, Obj *, int) \
	F(void, gtk_widget_set_focusable, Obj *, int) \
	F(void, gtk_widget_set_cursor_from_name, Obj *, const char *) \
	F(void, gtk_widget_add_css_class, Obj *, const char *) \
	F(void, gtk_widget_add_controller, Obj *, Obj *) \
	F(Obj *, gtk_widget_get_display, Obj *) \
	F(Obj *, gtk_native_get_surface, Obj *) \
	F(Obj *, gdk_display_get_monitors, Obj *) \
	F(Obj *, gdk_display_get_monitor_at_surface, Obj *, Obj *) \
	F(void, gdk_monitor_get_geometry, Obj *, int *) \
	F(unsigned, g_list_model_get_n_items, Obj *) \
	F(Obj *, g_list_model_get_item, Obj *, unsigned) \
	F(Obj *, gtk_window_new, void) \
	F(void, gtk_window_set_child, Obj *, Obj *) \
	F(Obj *, gtk_window_get_child, Obj *) \
	F(void, gtk_window_set_title, Obj *, const char *) \
	F(void, gtk_window_set_decorated, Obj *, int) \
	F(void, gtk_window_fullscreen_on_monitor, Obj *, Obj *) \
	F(void, gtk_window_present, Obj *) \
	F(void, gtk_window_destroy, Obj *) \
	F(int, gtk_window_is_active, Obj *) \
	F(Obj *, gtk_picture_new, void) \
	F(void, gtk_picture_set_paintable, Obj *, Obj *) \
	F(void, gtk_picture_set_content_fit, Obj *, int) \
	F(Obj *, gtk_button_new_with_label, const char *) \
	F(void, gtk_button_set_label, Obj *, const char *) \
	F(Obj *, gtk_box_new, int, int) \
	F(void, gtk_box_append, Obj *, Obj *) \
	F(void, gtk_box_remove, Obj *, Obj *) \
	F(Obj *, gtk_label_new, const char *) \
	F(void, gtk_label_set_wrap, Obj *, int) \
	F(void, gtk_label_set_max_width_chars, Obj *, int) \
	F(void, gtk_overlay_add_overlay, Obj *, Obj *) \
	F(Obj *, gtk_event_controller_key_new, void) \
	F(void, gtk_event_controller_set_propagation_phase, Obj *, int) \
	F(unsigned, gtk_application_inhibit, Obj *, Obj *, int, const char *) \
	F(void, gtk_application_uninhibit, Obj *, unsigned) \
	F(Obj *, gtk_css_provider_new, void) \
	F(void, gtk_css_provider_load_from_string, Obj *, const char *) \
	F(void, gtk_style_context_add_provider_for_display, Obj *, Obj *, unsigned) \
	F(Obj *, gdk_texture_new_from_filename, const char *, void **) \
	F(const char *, g_type_name_from_instance, Obj *) \
	F(unsigned long, g_signal_connect_data, Obj *, const char *, void *, void *, void *, int) \
	F(unsigned, g_timeout_add, unsigned, int (*)(void *), void *)

/* servono anche prima che esista la finestra */
#define FUNZIONI_BASE(F) \
	F(void *, g_object_ref, Obj *) \
	F(void, g_object_unref, Obj *) \
	F(void *, g_object_get_data, Obj *, const char *) \
	F(void, g_object_set_data_full, Obj *, const char *, void *, void *) \
	F(void, g_free, void *) \
	F(char *, g_strdup, const char *) \
	F(const char *, g_get_user_data_dir, void) \
	F(char *, g_filename_from_uri, const char *, char **, void **) \
	F(int, g_file_get_contents, const char *, char **, size_t *, void **) \
	F(void, g_clear_error, void **) \
	F(char *, g_base64_encode, const unsigned char *, size_t) \
	F(char *, g_strdup_printf, const char *, ...) \
	F(const void *, g_bytes_get_data, void *, size_t *) \
	F(void *, g_bytes_new, const void *, size_t) \
	F(void, g_bytes_unref, void *)

/* proiezione di JW Library 26: se mancano, resta quella della 15 */
#define FUNZIONI_WEB(F) \
	F(const char *, webkit_web_view_get_uri, Obj *) \
	F(unsigned long, webkit_web_view_get_type, void) \
	F(void, webkit_web_view_set_background_color, Obj *, const float *) \
	F(void, webkit_web_view_evaluate_javascript, Obj *, const char *, long, const char *, const char *, void *, \
	  void (*)(Obj *, void *, void *), void *) \
	F(Obj *, webkit_web_view_evaluate_javascript_finish, Obj *, void *, void **) \
	F(void *, webkit_navigation_action_get_request, void *) \
	F(const char *, webkit_uri_request_get_uri, void *) \
	F(char *, jsc_value_to_string, Obj *) \
	F(void, webkit_web_view_set_is_muted, Obj *, int) \
	F(Obj *, webkit_web_view_get_user_content_manager, Obj *) \
	F(void *, webkit_user_script_new_for_world, const char *, int, int, const char *, void *, void *) \
	F(void, webkit_user_script_unref, void *) \
	F(void, webkit_user_content_manager_add_script, Obj *, void *) \
	F(Obj *, g_object_new, unsigned long, const char *, ...)

#define DICHIARA(r, n, ...) static r (*p_##n)(__VA_ARGS__);
FUNZIONI(DICHIARA)
FUNZIONI_BASE(DICHIARA)
FUNZIONI_WEB(DICHIARA)
#define CERCA(r, n, ...) if (!(p_##n = dlsym(RTLD_DEFAULT, #n))) manca = #n;

static int prepara_base(void)
{
	static int stato;
	if (!stato) {
		const char *manca = NULL;
		FUNZIONI_BASE(CERCA)
		stato = manca ? -1 : 1;
	}
	return stato > 0;
}

static int prepara_gtk(void)
{
	const char *manca = NULL;
	FUNZIONI(CERCA)
	if (manca)
		fprintf(stderr, "jwlinux: secondo schermo non disponibile, manca %s\n", manca);
	return !manca && prepara_base();
}

static int prepara_web(void)
{
	static int stato;
	if (!stato) {
		const char *manca = NULL;
		FUNZIONI_WEB(CERCA)
		stato = manca ? -1 : 1;
		if (manca)
			fprintf(stderr, "jwlinux: proiezione per JW Library 26 non disponibile, manca %s\n", manca);
	}
	return stato > 0;
}

/* ---- 1. crash free(): invalid pointer ------------------------------------------------------------------ */

/* WebView.loadDataWithBaseURL() alloca struct data_load (48 byte) con g_new() e lascia "uri" non impostato; se la
 * pagina e' scartata prima del caricamento, g_free(uri) riceve un puntatore casuale. Azzerare i blocchi di quella
 * misura equivale a usare g_new0(). Per il resto e' il g_malloc() di GLib. */
void *g_malloc(size_t n)
{
	if (!n)
		return NULL;
	void *p = n == 48 ? calloc(1, n) : malloc(n);
	if (!p) {
		fprintf(stderr, "g_malloc: memoria esaurita (%zu byte)\n", n);
		abort();
	}
	return p;
}

/* ---- 2. immagini del visualizzatore -------------------------------------------------------------------- */

static const char *tipo_immagine(const unsigned char *d, size_t n)
{
	if (n > 3 && !memcmp(d, "\xff\xd8\xff", 3))
		return "image/jpeg";
	if (n > 8 && !memcmp(d, "\x89PNG\r\n\x1a\n", 8))
		return "image/png";
	if (n > 6 && !memcmp(d, "GIF8", 4))
		return "image/gif";
	if (n > 12 && !memcmp(d, "RIFF", 4) && !memcmp(d + 8, "WEBP", 4))
		return "image/webp";
	return NULL;
}

/* Il visualizzatore e' una pagina about:blank con <img src="file:///...">: WebKit non carica file locali da li' e
 * l'immagine resta nera. La si mette nella pagina stessa; il percorso serve poi per il secondo schermo. Solo per i
 * file dell'app. */
static void *pagina_con_immagine(Obj *vista, void *byte)
{
	static const char inizio[] = "<img src=\"file://";
	size_t n, dim = 0;
	const char *html = p_g_bytes_get_data(byte, &n);
	const char *tag = html && n < 65536 ? memmem(html, n, inizio, sizeof inizio - 1) : NULL;
	if (!tag)
		return NULL;
	const char *uri = tag + 10;
	const char *fine = memchr(uri, '"', html + n - uri);
	if (!fine)
		return NULL;
	void *nuova = NULL;
	char *dati = NULL, *copia = p_g_strdup_printf("%.*s", (int)(fine - uri), uri);
	char *percorso = p_g_filename_from_uri(copia, NULL, NULL);
	const char *radice = p_g_get_user_data_dir();
	size_t lr = strlen(radice);
	const char *tipo;
	if (percorso && !strncmp(percorso, radice, lr) && percorso[lr] == '/' && !strstr(percorso, "/../") &&
	    p_g_file_get_contents(percorso, &dati, &dim, NULL) && (tipo = tipo_immagine((unsigned char *)dati, dim))) {
		char *b64 = p_g_base64_encode((unsigned char *)dati, dim);
		char *testo = p_g_strdup_printf("%.*sdata:%s;base64,%s%.*s", (int)(uri - html), html, tipo, b64,
		                                (int)(html + n - fine), fine);
		nuova = p_g_bytes_new(testo, strlen(testo));
		p_g_free(testo);
		p_g_free(b64);
		p_g_object_set_data_full(vista, "jwl-immagine", p_g_strdup(percorso), (void *)p_g_free);
	}
	p_g_free(dati);
	p_g_free(percorso);
	p_g_free(copia);
	return nuova;
}

void webkit_web_view_load_bytes(Obj *vista, void *byte, const char *mime, const char *codifica, const char *base)
{
	static void (*vera)(Obj *, void *, const char *, const char *, const char *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "webkit_web_view_load_bytes");
	void *nuova = NULL;
	if (prepara_base()) {
		p_g_object_set_data_full(vista, "jwl-immagine", NULL, NULL);
		if (base && !strcmp(base, "about:blank"))
			nuova = pagina_con_immagine(vista, byte);
	}
	vera(vista, nuova ? nuova : byte, mime, codifica, base);
	if (nuova)
		p_g_bytes_unref(nuova);
}

/* ---- 3 e 4. secondo schermo ---------------------------------------------------------------------------- */

#define ATTESA_CHIUSURA 4 /* controlli senza contenuto prima di chiudere: tra un elemento e l'altro non lampeggia */

static Obj *app, *principale, *proiezione, *quadro, *schermo;
static Obj *barra, *pulsante, *trasmetti, *menu;       /* i due pulsanti in alto e il menu della trasmissione */
static Obj *pagina;              /* pagina che disegna la proiezione di JW Library 26, dentro "proiezione" */
static Obj *sorgente;            /* SurfaceViewWidget o WebKitWebView proiettato: solo confrontato, mai usato */
static char *immagine;           /* percorso dell'immagine proiettata */
static int fermata, vuoti, ridai_fuoco;
static unsigned inibizione;

static void chiudi_proiezione(void)
{
	sorgente = NULL;
	if (prepara_base())
		p_g_free(immagine);
	immagine = NULL;
	if (!proiezione)
		return;
	Obj *finestra = proiezione;
	proiezione = quadro = pagina = schermo = NULL;
	if (inibizione)
		p_gtk_application_uninhibit(app, inibizione);
	inibizione = 0;
	p_gtk_window_destroy(finestra);
}

static int chiusa_dall_utente(Obj *f, void *x)
{
	fermata = 1;
	chiudi_proiezione();
	return 1;
}

static int tasto(Obj *c, unsigned val, unsigned cod, unsigned stato, void *x)
{
	if (val != 0xff1b) /* Esc */
		return 0;
	fermata = 1;
	chiudi_proiezione();
	return 1;
}

static void premuto(Obj *b, void *x)
{
	fermata = !fermata;
	if (fermata)
		chiudi_proiezione();
}

/* uno schermo diverso da quello dell'app; NULL se ce n'e' uno solo */
static Obj *altro_schermo(void)
{
	Obj *display = p_gtk_widget_get_display(principale), *superficie = p_gtk_native_get_surface(principale);
	Obj *elenco = p_gdk_display_get_monitors(display), *trovato = NULL;
	Obj *suo = superficie ? p_gdk_display_get_monitor_at_surface(display, superficie) : NULL;
	unsigned n = p_g_list_model_get_n_items(elenco);
#ifdef PROVA /* solo per le prove: un secondo schermo finto */
	if (!access(PROVA, F_OK)) { Obj *m = p_g_list_model_get_item(elenco, 0); p_g_object_unref(m); return m; }
#endif
	if (!suo || n < 2)
		return NULL;
	int presente = 0, qui[4], la[4]; /* GdkRectangle: x, y, larghezza, altezza */
	p_gdk_monitor_get_geometry(suo, qui);
	for (unsigned i = 0; i < n; i++) {
		Obj *m = p_g_list_model_get_item(elenco, i);
		p_g_object_unref(m); /* lo tiene l'elenco */
		p_gdk_monitor_get_geometry(m, la);
		if (la[0] == qui[0] && la[1] == qui[1])
			continue; /* e' quello dell'app, o uno schermo duplicato: la proiezione coprirebbe i comandi */
		presente |= m == schermo;
		if (!trovato)
			trovato = m;
	}
	/* la proiezione in corso resta dov'e' finche' lo schermo c'e' */
	return proiezione && presente ? schermo : trovato;
}

static void apri_finestra(Obj *dove, Obj *contenuto)
{
	schermo = dove;
	proiezione = p_gtk_window_new();
	p_gtk_window_set_title(proiezione, "JW Library - Secondo schermo");
	p_gtk_window_set_decorated(proiezione, 0);
	p_gtk_window_set_child(proiezione, contenuto);
	p_gtk_widget_add_css_class(proiezione, "jwl-proiezione");
	p_gtk_widget_set_cursor_from_name(proiezione, "none");
	p_g_signal_connect_data(proiezione, "close-request", chiusa_dall_utente, NULL, NULL, 0);
	Obj *tasti = p_gtk_event_controller_key_new();
	p_gtk_event_controller_set_propagation_phase(tasti, 1 /* GTK_PHASE_CAPTURE: prima della pagina */);
	p_g_signal_connect_data(tasti, "key-pressed", tasto, NULL, NULL, 0);
	p_gtk_widget_add_controller(proiezione, tasti);
	p_gtk_window_fullscreen_on_monitor(proiezione, dove);
	p_gtk_widget_set_visible(proiezione, 1);
	/* lo schermo non si spegne mentre si proietta */
	inibizione = p_gtk_application_inhibit(app, principale, 8 /* GTK_APPLICATION_INHIBIT_IDLE */, "Proiezione");
	ridai_fuoco = 8;
}

static int apri_proiezione(Obj *dove)
{
	if (quadro && schermo == dove)
		return 1;
	chiudi_proiezione();
	Obj *nuovo = p_gtk_picture_new();
	p_gtk_picture_set_content_fit(nuovo, 1 /* GTK_CONTENT_FIT_CONTAIN */);
	apri_finestra(dove, nuovo);
	quadro = nuovo;
	return 1;
}

static int e_tipo(Obj *w, const char *tipo)
{
	return !strcmp(p_g_type_name_from_instance(w), tipo);
}

/* l'immagine al centro del visualizzatore: le vicine sono gia' pronte ai lati */
static int al_centro(Obj *vista)
{
	for (Obj *p = p_gtk_widget_get_parent(vista); p; p = p_gtk_widget_get_parent(p)) {
		if (!strstr(p_gtk_widget_get_name(p), "ViewPager"))
			continue;
		Obj *cornice = p_gtk_widget_get_parent(p); /* il WrapperWidget ha le misure della vista */
		Rett r;
		float meta = p_gtk_widget_get_width(cornice) / 2.f;
		return p_gtk_widget_compute_bounds(vista, cornice, &r) && r.x <= meta && r.x + r.w > meta;
	}
	return 1;
}

/* il video o l'immagine mostrati ora; vince l'ultimo, cioe' quello disegnato sopra */
static void cerca(Obj *w, Obj **trovato)
{
	if (!p_gtk_widget_get_mapped(w))
		return;
	if (e_tipo(w, "SurfaceViewWidget")) {
		if (p_gtk_widget_get_width(w) > 1 && p_g_object_get_data(w, "jwl-fotogramma"))
			*trovato = w;
	} else if (e_tipo(w, "WebKitWebView")) {
		if (p_g_object_get_data(w, "jwl-immagine") && al_centro(w))
			*trovato = w;
		return;
	}
	for (Obj *f = p_gtk_widget_get_first_child(w); f; f = p_gtk_widget_get_next_sibling(f))
		cerca(f, trovato);
}

static void mostra(Obj *w)
{
	const char *percorso = p_g_object_get_data(w, "jwl-immagine");
	if (!percorso) {
		if (sorgente != w)
			p_gtk_picture_set_paintable(quadro, p_g_object_get_data(w, "jwl-fotogramma"));
	} else if (sorgente != w || !immagine || strcmp(immagine, percorso)) {
		Obj *t = p_gdk_texture_new_from_filename(percorso, NULL);
		p_gtk_picture_set_paintable(quadro, t);
		if (t)
			p_g_object_unref(t);
		p_g_free(immagine);
		immagine = p_g_strdup(percorso);
	}
	sorgente = w;
}

/* ---- 7. trasmissione via Wi-Fi ----
 * flatpak/trasmetti.py cerca i dispositivi e li comanda; da qui passano i clic e cio' che e' aperto nell'app. Una riga
 * per messaggio, vedi trasmetti.py. Senza la variabile JWL_TRASMETTI (installa.sh) il pulsante non compare. */
static int presa = -1;
static char *locale;                    /* indirizzo del server locale per i file scaricati */
static int sempre, muto, sessione;      /* pulsante visibile anche senza contenuti; audio del PC spento; trasmissione */
static unsigned veglia;

static void manda(const char *comando, const char *resto)
{
	if (presa < 0)
		return;
	char *riga = p_g_strdup_printf("%s %s\n", comando, resto);
	for (size_t n = strlen(riga), i = 0; i < n;) {
		ssize_t k = send(presa, riga + i, n - i, MSG_NOSIGNAL);
		if (k <= 0) {
			close(presa);
			presa = -1;
			break;
		}
		i += k;
	}
	p_g_free(riga);
}

static void premuto_trasmetti(Obj *b, void *x)
{
	manda("apri", "");
}

static void premuta_voce(Obj *b, void *x)
{
	manda("scelta", p_g_object_get_data(b, "jwl-voce"));
}

static Obj *crea_pulsante(const char *testo, const char *classe, void *azione)
{
	Obj *b = p_gtk_button_new_with_label(testo);
	p_gtk_widget_add_css_class(b, classe);
	p_gtk_widget_set_focusable(b, 0);
	p_g_signal_connect_data(b, "clicked", azione, NULL, NULL, 0);
	return b;
}

static int crea_barra(void)
{
	Obj *figlio = p_gtk_window_get_child(principale);
	if (barra)
		return 1;
	if (!figlio || !e_tipo(figlio, "GtkOverlay"))
		return 0;
	barra = p_gtk_box_new(0 /* HORIZONTAL */, 8);
	p_gtk_widget_set_halign(barra, 3 /* CENTER */);
	p_gtk_widget_set_valign(barra, 1 /* START */);
	p_gtk_widget_set_margin_top(barra, 12);
	pulsante = crea_pulsante("", "jwl-pulsante", premuto);
	trasmetti = crea_pulsante("", "jwl-pulsante", premuto_trasmetti);
	p_gtk_box_append(barra, pulsante);
	p_gtk_box_append(barra, trasmetti);
	p_gtk_widget_set_visible(trasmetti, 0);
	p_gtk_overlay_add_overlay(figlio, barra);
	menu = p_gtk_box_new(1 /* VERTICAL */, 4);
	p_gtk_widget_add_css_class(menu, "jwl-menu");
	p_gtk_widget_set_halign(menu, 3);
	p_gtk_widget_set_valign(menu, 1);
	p_gtk_widget_set_margin_top(menu, 56);
	p_gtk_widget_set_visible(menu, 0);
	p_gtk_overlay_add_overlay(figlio, menu);
	return 1;
}

/* "id<tab>testo<tab>id<tab>testo": senza id e' solo testo */
static void riempi_menu(char *voci)
{
	if (!crea_barra())
		return;
	for (Obj *f; (f = p_gtk_widget_get_first_child(menu));)
		p_gtk_box_remove(menu, f);
	int n = 0;
	while (voci) {
		char *id = strsep(&voci, "\t"), *testo = strsep(&voci, "\t");
		if (!testo)
			break;
		Obj *w;
		if (*id) {
			w = crea_pulsante(testo, "jwl-voce", premuta_voce);
			p_g_object_set_data_full(w, "jwl-voce", p_g_strdup(id), (void *)p_g_free);
		} else {
			w = p_gtk_label_new(testo);
			p_gtk_label_set_wrap(w, 1);
			p_gtk_label_set_max_width_chars(w, 40);
			p_gtk_widget_add_css_class(w, n ? "jwl-testo" : "jwl-titolo");
		}
		p_gtk_box_append(menu, w);
		n++;
	}
	p_gtk_widget_set_visible(menu, n > 0);
}

static void ricevuta(char *riga)
{
	char *resto = riga[0] && riga[1] == '\t' ? riga + 2 : riga + strlen(riga);
	if (riga[0] == 'M') {
		riempi_menu(*resto ? resto : NULL);
	} else if (riga[0] == 'B' && crea_barra()) {
		sempre = resto[0] == '1';
		if (resto[0] && resto[1])
			p_gtk_button_set_label(trasmetti, resto + 2);
	} else if (riga[0] == 'F') {
		p_g_free(locale);
		locale = p_g_strdup(resto);
	} else if (riga[0] == 'S') {
		muto = resto[0] == '1';
	} else if (riga[0] == 'T') {
		sessione = atoi(resto);
		if (sessione && !veglia)        /* il PC manda i file: non deve sospendersi */
			veglia = p_gtk_application_inhibit(app, principale, 4 | 8 /* SUSPEND | IDLE */, "Trasmissione");
		else if (!sessione && veglia)
			p_gtk_application_uninhibit(app, veglia), veglia = 0;
	}
}

static void ascolta_trasmissione(void)
{
	static char riga[16384];
	static size_t n;
	static int provato;
	const char *percorso = getenv("JWL_TRASMETTI");
	if (presa < 0 && !provato && percorso) {
		struct sockaddr_un a = { .sun_family = AF_UNIX };
		struct timeval attesa = { 2, 0 };
		provato = 1;
		if (strlen(percorso) >= sizeof a.sun_path || !prepara_web())
			return;
		strcpy(a.sun_path, percorso);
		presa = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
		setsockopt(presa, SOL_SOCKET, SO_SNDTIMEO, &attesa, sizeof attesa);
		if (presa >= 0 && connect(presa, (struct sockaddr *)&a, sizeof a)) {
			close(presa);
			presa = -1;
		}
	}
	ssize_t k;
	while (presa >= 0 && (k = recv(presa, riga + n, sizeof riga - 1 - n, MSG_DONTWAIT)) > 0) {
		n += k;
		riga[n] = 0;
		for (char *fine; (fine = strchr(riga, '\n'));) {
			*fine++ = 0;
			ricevuta(riga);
			memmove(riga, fine, (n -= fine - riga) + 1);
		}
		if (n >= sizeof riga - 1)
			n = 0;
	}
}

static void aggiorna_pulsante(int visibile)
{
	static int era_visibile = -1, era_fermata = -1;
	if (!barra && (!visibile || !crea_barra()))
		return;
	if (visibile != era_visibile)
		p_gtk_widget_set_visible(pulsante, era_visibile = visibile);
	if (fermata != era_fermata)
		p_gtk_button_set_label(pulsante, (era_fermata = fermata) ? "Proietta sul secondo schermo" : "Interrompi proiezione");
}

/* ---- proiezione di JW Library 26 ----
 * Video e immagini sono dentro la pagina dell'app. proietta.js li cerca due volte al secondo e li disegna in una
 * seconda pagina dello stesso processo, che qui finisce sul secondo schermo: stessa risoluzione del video, niente
 * comandi, nessun ritardo tra i due schermi. */
static const char PROIETTA[] = {
#include "proietta.inc"
	, 0 };
static const char SCARICATI[] = {
#include "scaricati.inc"
	, 0 };
static char web_trovato;         /* risposta di proietta.js: 0, 'v', 'i' o 'a' (audio: solo da trasmettere) */

static Obj *crea_pagina(Obj *vista, void *azione, void *x)
{
	static const float nero[4] = { 0, 0, 0, 1 };
	void *richiesta = p_webkit_navigation_action_get_request(azione);
	const char *uri = richiesta ? p_webkit_uri_request_get_uri(richiesta) : NULL;
	Obj *dove = principale ? altro_schermo() : NULL;
	if ((uri && *uri && strcmp(uri, "about:blank")) || !dove || fermata) /* un collegamento dell'app: non e' nostro */
		return NULL;
	chiudi_proiezione();
	Obj *nuova = p_g_object_new(p_webkit_web_view_get_type(), "related-view", vista, NULL);
	p_webkit_web_view_set_background_color(nuova, nero);
	p_gtk_widget_set_focusable(nuova, 0);
	apri_finestra(dove, nuova);
	return pagina = nuova;
}

static void risposta(Obj *vista, void *esito, void *x)
{
	static int detto;
	void *errore = NULL;
	Obj *valore = p_webkit_web_view_evaluate_javascript_finish(vista, esito, &errore);
	web_trovato = 0;
	if (valore) {
		char *testo = p_jsc_value_to_string(valore);
		char *dati = testo ? strchr(testo, '\n') : NULL;
		web_trovato = testo && testo[0] != '\n' ? testo[0] : 0;
		if (sessione)
			manda("stato", dati ? dati + 1 : "{}");
		p_g_free(testo);
		p_g_object_unref(valore);
	} else if (errore) {
		if (!detto++)
			fprintf(stderr, "jwlinux: proiezione: %s\n", *(char **)((char *)errore + 8)); /* GError.message */
		p_g_clear_error(&errore);
	}
	if (principale)         /* durante una trasmissione si sente solo l'altro dispositivo */
		p_webkit_web_view_set_is_muted(vista, muto && web_trovato != 'i');
	if (web_trovato && web_trovato != 'a')
		vuoti = 0;
	else if (pagina && ++vuoti >= ATTESA_CHIUSURA)
		chiudi_proiezione();
}

/* la pagina dell'app in primo piano */
static Obj *cerca_pagina(Obj *w)
{
	if (!p_gtk_widget_get_mapped(w))
		return NULL;
	if (e_tipo(w, "WebKitWebView")) {
		const char *uri = p_webkit_web_view_get_uri(w);
		return uri && !strncmp(uri, "http://tauri.localhost/", 23) ? w : NULL;
	}
	Obj *trovata = NULL, *t;
	for (Obj *f = p_gtk_widget_get_first_child(w); f; f = p_gtk_widget_get_next_sibling(f))
		if ((t = cerca_pagina(f)))
			trovata = t;
	return trovata;
}

static void proietta_pagina(Obj *dove)
{
	static unsigned giro;
	if (giro++ % 2 || !prepara_web())
		return;
	Obj *vista = dove || pagina || presa >= 0 ? cerca_pagina(principale) : NULL;
	if (!vista) {
		web_trovato = 0;
		if (pagina)
			chiudi_proiezione();
		return;
	}
	if (!p_g_object_get_data(vista, "jwl-crea")) {
		p_g_object_set_data_full(vista, "jwl-crea", vista, NULL);
		p_g_signal_connect_data(vista, "create", crea_pagina, NULL, NULL, 0);
		/* l'ambiente "jwl", e cio' che proietta.js vi ricorda, resta vivo solo se uno script registrato lo usa */
		void *script = p_webkit_user_script_new_for_world(";", 1 /* TOP_FRAME */, 0 /* START */, "jwl", NULL, NULL);
		p_webkit_user_content_manager_add_script(p_webkit_web_view_get_user_content_manager(vista), script);
		p_webkit_user_script_unref(script);
	}
	if (pagina && dove != schermo)   /* schermo staccato o cambiato: si riapre al prossimo giro */
		chiudi_proiezione();
	char *codice = p_g_strdup_printf("%s(%d,%d)", PROIETTA, dove && !fermata, sessione);
	p_webkit_web_view_evaluate_javascript(vista, codice, -1, "jwl", NULL, NULL, risposta, NULL);
	p_g_free(codice);
	if (locale) {                    /* se la pagina si e' ricaricata serve di nuovo: lo decide lo script */
		codice = p_g_strdup_printf("%s(\"%s\")", SCARICATI, locale);
		p_webkit_web_view_evaluate_javascript(vista, codice, -1, NULL, NULL, NULL, NULL, NULL);
		p_g_free(codice);
	}
}

/* ---- avviso sull'aggiornamento di JW Library ----
 * Lo scrive flatpak/jwl.py nel file JWL_AVVISO: la prima lettera e' il tipo, il resto il testo. Un clic lo chiude. */
static Obj *avviso;
static char avviso_tipo, avviso_chiuso;

static void avviso_premuto(Obj *b, void *x)
{
	avviso_chiuso = avviso_tipo;
	p_gtk_widget_set_visible(avviso, 0);
}

static void aggiorna_avviso(void)
{
	static char ultimo[512];
	static unsigned giro;
	const char *percorso = getenv("JWL_AVVISO");
	if (!percorso || giro++ % 4) /* una volta al secondo */
		return;
	char testo[sizeof ultimo] = "";
	FILE *f = fopen(percorso, "r");
	if (f) {
		testo[fread(testo, 1, sizeof testo - 1, f)] = 0;
		fclose(f);
	}
	if (!strcmp(testo, ultimo))
		return;
	if (!avviso) {
		Obj *figlio = p_gtk_window_get_child(principale);
		if (!figlio || !e_tipo(figlio, "GtkOverlay"))
			return;
		avviso = p_gtk_button_new_with_label("");
		p_gtk_widget_add_css_class(avviso, "jwl-pulsante");
		p_gtk_widget_set_halign(avviso, 3 /* CENTER */);
		p_gtk_widget_set_valign(avviso, 2 /* END */);
		p_gtk_widget_set_margin_bottom(avviso, 76); /* sopra la barra delle sezioni di JW Library 15 */
		p_gtk_widget_set_focusable(avviso, 0);
		p_g_signal_connect_data(avviso, "clicked", avviso_premuto, NULL, NULL, 0);
		p_gtk_overlay_add_overlay(figlio, avviso);
	}
	strcpy(ultimo, testo);
	avviso_tipo = testo[0];
	if (testo[0])
		p_gtk_button_set_label(avviso, testo + 1);
	p_gtk_widget_set_visible(avviso, testo[0] && avviso_tipo != avviso_chiuso);
}

/* l'app si chiude: GTK distrugge la finestra e i suoi widget, che da qui in poi non vanno piu' usati */
static void principale_distrutta(Obj *w, void *x)
{
	principale = barra = pulsante = trasmetti = menu = avviso = NULL;
	chiudi_proiezione();
}

static int controlla(void *x)
{
	if (!principale)
		return 0;
	aggiorna_avviso();
	ascolta_trasmissione();
	Obj *dove = altro_schermo(), *trovato = NULL;
	/* la finestra nuova prende il fuoco quando compare: la tastiera deve restare ai comandi dell'app */
	if (proiezione && ridai_fuoco && ridai_fuoco--) {
		if (p_gtk_window_is_active(proiezione)) {
			p_gtk_window_present(principale);
			ridai_fuoco = 0;
		}
	}
	if (dove)
		cerca(principale, &trovato);
	if (!trovato)
		proietta_pagina(dove);
	else
		web_trovato = 0;
	aggiorna_pulsante(trovato || (dove && web_trovato && web_trovato != 'a'));
	if (barra) { /* il visualizzatore delle immagini ha i suoi comandi al centro */
		p_gtk_widget_set_visible(trasmetti, presa >= 0 && (web_trovato || sempre || p_gtk_widget_get_mapped(menu)));
		p_gtk_widget_set_halign(barra, web_trovato == 'i' ? 1 /* START */ : 3 /* CENTER */);
		p_gtk_widget_set_halign(menu, web_trovato == 'i' ? 1 : 3);
	}
	if (pagina && !trovato) {
		/* la segue proietta_pagina() */
	} else if (!dove) {
		chiudi_proiezione();
	} else if (trovato) {
		vuoti = 0;
		if (!fermata && apri_proiezione(dove))
			mostra(trovato);
	} else {
		sorgente = NULL;
		if (++vuoti >= ATTESA_CHIUSURA)
			chiudi_proiezione();
	}
	return 1;
}

/* ATL chiama questa funzione nel thread principale per ogni fotogramma e ne cede il riferimento */
void surface_view_widget_set_texture(Obj *w, Obj *fotogramma, int capovolto)
{
	static void (*vera)(Obj *, Obj *, int);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "surface_view_widget_set_texture");
	if (principale) {
		Obj *f = fotogramma && !capovolto ? p_g_object_ref(fotogramma) : NULL;
		p_g_object_set_data_full(w, "jwl-fotogramma", f, f ? (void *)p_g_object_unref : NULL);
		if (f && quadro && sorgente == w)
			p_gtk_picture_set_paintable(quadro, f);
	}
	vera(w, fotogramma, capovolto);
}

static int e_jw_library(void);

/* ---- 5. riquadri invisibili dopo un cambio di tema ------------------------------------------------------- */

/* Il cambio di tema ricrea la schermata, ma l'app apre alcuni riquadri con quella vecchia: ATL li lega alla pagina
 * distrutta e quindi non li mostra mai. Qui passano alla pagina visibile. E' la struttura PageInfo di ATL (dato
 * "atl-page" di ogni pagina, android_app_Activity.c): vale per la versione inclusa, commit 2427ad4a3c83. */
typedef struct { void *window; int floating; Obj *owner; } PaginaAtl;
static __thread Obj *riquadro_nuovo;

static void adotta_riquadro(Obj *riquadro, Obj *pagine)
{
	static Obj *(*primo)(Obj *), *(*prossimo)(Obj *), *(*genitore)(Obj *);
	static int (*visibile)(Obj *);
	if (!primo) {
		prossimo = dlsym(RTLD_DEFAULT, "gtk_widget_get_next_sibling");
		genitore = dlsym(RTLD_DEFAULT, "gtk_widget_get_parent");
		visibile = dlsym(RTLD_DEFAULT, "gtk_widget_get_child_visible");
		primo = dlsym(RTLD_DEFAULT, "gtk_widget_get_first_child");
	}
	if (!primo || !prossimo || !genitore || !visibile || !prepara_base())
		return;
	PaginaAtl *info = p_g_object_get_data(riquadro, "atl-page");
	if (!info)
		return;
	/* una pagina mai mostrata non ha ancora il dato: il suo riquadro comparira' con lei, come previsto */
	if (info->owner && (genitore(info->owner) == pagine || !p_g_object_get_data(info->owner, "atl-page")))
		return;
	Obj *attuale = NULL;
	for (Obj *w = primo(pagine); w; w = prossimo(w)) {
		PaginaAtl *i = p_g_object_get_data(w, "atl-page");
		if (i && !i->owner && visibile(w))
			attuale = w;                            /* l'ultima e' quella in primo piano */
	}
	if (attuale)
		info->owner = attuale;
}

void activity_pages_add_dialog(void *env, void *attivita, Obj *riquadro, void *finestra)
{
	static void (*vera)(void *, void *, Obj *, void *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "activity_pages_add_dialog");
	riquadro_nuovo = e_jw_library() ? riquadro : NULL;
	vera(env, attivita, riquadro, finestra);
	riquadro_nuovo = NULL;
}

/* ATL la chiama dentro activity_pages_add_dialog(), dopo aver scritto PageInfo e prima di decidere cosa mostrare */
void gtk_widget_insert_before(Obj *w, Obj *genitore, Obj *prima)
{
	static void (*vera)(Obj *, Obj *, Obj *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "gtk_widget_insert_before");
	if (riquadro_nuovo && w == riquadro_nuovo) {
		riquadro_nuovo = NULL;
		adotta_riquadro(w, genitore);
	}
	vera(w, genitore, prima);
}

/* APK Starter puo' eseguire anche altre app: il secondo schermo e' solo per JW Library */
static int e_jw_library(void)
{
	char riga[4096];
	FILE *f = fopen("/proc/self/cmdline", "r");
	if (!f)
		return 0;
	size_t n = fread(riga, 1, sizeof riga, f);
	fclose(f);
	return memmem(riga, n, "org.jw.jwlibrary", 16) != NULL;
}

Obj *gtk_application_window_new(Obj *applicazione)
{
	static Obj *(*vera)(Obj *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "gtk_application_window_new");
	Obj *finestra = vera(applicazione);
	if (!principale && e_jw_library() && dlsym(RTLD_DEFAULT, "surface_view_widget_new") && prepara_gtk()) {
		app = applicazione;
		principale = finestra;
		Obj *css = p_gtk_css_provider_new();
		p_gtk_css_provider_load_from_string(css,
		    "window.jwl-proiezione{background:#000}"
		    "button.jwl-pulsante{background:#4a6da7;color:#fff;border:none;border-radius:18px;padding:6px 18px;"
		    "font-size:15px;box-shadow:0 1px 4px rgba(0,0,0,.5)}"
		    "button.jwl-pulsante label{color:#fff}"
		    ".jwl-menu{background:#fff;border-radius:14px;padding:14px;box-shadow:0 3px 16px rgba(0,0,0,.45)}"
		    ".jwl-menu label{color:#222;font-size:15px}"
		    ".jwl-menu .jwl-titolo{font-weight:bold;font-size:17px;padding-bottom:6px}"
		    ".jwl-menu .jwl-testo{padding:3px 8px}"
		    "button.jwl-voce{background:#eef1f7;border:none;border-radius:10px;padding:9px 16px;box-shadow:none}"
		    "button.jwl-voce:hover{background:#d9e0ee}");
		p_gtk_style_context_add_provider_for_display(p_gtk_widget_get_display(finestra), css, 800);
		p_g_object_unref(css);
		p_g_signal_connect_data(finestra, "destroy", principale_distrutta, NULL, NULL, 0);
		p_g_timeout_add(250, controlla, NULL);
	}
	return finestra;
}

/* ---- richieste interne di JW Library 26 (host .localhost) ----
 * Insieme alla correzione di WebView (src/motore/atl.patch): il motore conserva la prima risposta per indirizzo, e
 * per questi host e' solo un segnaposto. Qui la ricerca della risposta conservata va a vuoto, cosi' il motore chiede
 * all'app su un thread per ogni richiesta: la pagina non si ferma e richieste uguali non si scambiano la risposta. */
static void (*intercetta_motore)(Obj *, void *);
static int salta_conservata;

static int host_interno(const char *u)
{
	static const char inizio[] = "atl-intercept://", fine[] = ".localhost";
	if (!u || strncmp(u, inizio, sizeof inizio - 1))
		return 0;
	u += sizeof inizio - 1;
	size_t n = strcspn(u, "/?#:");
	return n >= sizeof fine - 1 && !strncmp(u + n - (sizeof fine - 1), fine, sizeof fine - 1);
}

const char *webkit_uri_scheme_request_get_uri(Obj *richiesta)
{
	static const char *(*vera)(Obj *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "webkit_uri_scheme_request_get_uri");
	if (salta_conservata) {         /* la prima lettura e' la ricerca, la seconda l'indirizzo da chiedere all'app */
		salta_conservata = 0;
		return "atl-intercept:";
	}
	return vera(richiesta);
}

/* I file scaricati: JW Library li rifiuta (403) quando nel percorso c'e' una cartella nascosta, e qui c'e' sempre
 * (~/.var). Si servono direttamente, solo dalla sua cartella dei contenuti, anche a pezzi per potersi spostare. */
#define FUNZIONI_FILE(F) \
	F(char *, g_uri_unescape_string, const char *, const char *) \
	F(Obj *, g_file_new_for_path, const char *) \
	F(Obj *, g_file_read, Obj *, void *, void **) \
	F(int, g_seekable_seek, Obj *, long, int, void *, void **) \
	F(Obj *, g_memory_input_stream_new_from_data, const void *, ssize_t, void *) \
	F(ssize_t, g_input_stream_read, Obj *, void *, size_t, void *, void **) \
	F(void *, soup_message_headers_new, int) \
	F(void, soup_message_headers_append, void *, const char *, const char *) \
	F(const char *, soup_message_headers_get_one, void *, const char *) \
	F(void *, webkit_uri_scheme_request_get_http_headers, Obj *) \
	F(Obj *, webkit_uri_scheme_response_new, Obj *, long) \
	F(void, webkit_uri_scheme_response_set_status, Obj *, unsigned, const char *) \
	F(void, webkit_uri_scheme_response_set_content_type, Obj *, const char *) \
	F(void, webkit_uri_scheme_response_set_http_headers, Obj *, void *) \
	F(void, webkit_uri_scheme_request_finish_with_response, Obj *, Obj *)
FUNZIONI_FILE(DICHIARA)

static const char *tipo_file(const char *percorso)
{
	static const char *const tipi[][2] = { { ".mp4", "video/mp4" }, { ".m4v", "video/mp4" }, { ".mp3", "audio/mpeg" },
		{ ".m4a", "audio/mp4" }, { ".aac", "audio/aac" }, { ".jpg", "image/jpeg" }, { ".jpeg", "image/jpeg" },
		{ ".png", "image/png" }, { ".gif", "image/gif" }, { ".webp", "image/webp" }, { ".vtt", "text/vtt" } };
	const char *est = strrchr(percorso, '.');
	for (size_t i = 0; est && i < sizeof tipi / sizeof *tipi; i++)
		if (!strcasecmp(est, tipi[i][0]))
			return tipi[i][1];
	return NULL;
}

static int servi_file(Obj *richiesta, const char *uri)
{
	static const char inizio[] = "atl-intercept://http.asset.localhost/";
	static int stato;
	if (!uri || strncmp(uri, inizio, sizeof inizio - 1) || !prepara_base())
		return 0;
	if (!stato) {
		const char *manca = NULL;
		FUNZIONI_FILE(CERCA)
		stato = manca ? -1 : 1;
	}
	if (stato < 0)
		return 0;
	char *codice = p_g_strdup(uri + sizeof inizio - 1);
	codice[strcspn(codice, "?#")] = 0;
	char *chiesto = p_g_uri_unescape_string(codice, NULL);
	char *vero = chiesto ? realpath(chiesto, NULL) : NULL, *radice = realpath(p_g_get_user_data_dir(), NULL);
	p_g_free(codice);
	p_g_free(chiesto);
	size_t lr = radice ? strlen(radice) : 0;
	const char *tipo = vero ? tipo_file(vero) : NULL;
	struct stat st;
	Obj *flusso = NULL;
	if (tipo && lr && !strncmp(vero, radice, lr) && vero[lr] == '/' && strstr(vero + lr, "/files/data/partitions/") &&
	    !stat(vero, &st) && S_ISREG(st.st_mode)) {
		Obj *file = p_g_file_new_for_path(vero);
		flusso = p_g_file_read(file, NULL, NULL);
		p_g_object_unref(file);
	}
	free(vero);
	free(radice);
	if (!flusso)
		return 0;       /* risponde l'app */
	long totale = st.st_size, da = 0, a = totale - 1, lungo;
	char extra;
	void *chieste = p_webkit_uri_scheme_request_get_http_headers(richiesta);
	const char *intervallo = chieste ? p_soup_message_headers_get_one(chieste, "Range") : NULL;
	int campi = intervallo ? sscanf(intervallo, "bytes=%ld-%ld%c", &da, &a, &extra) : 0;
	int parte = (campi == 1 || campi == 2) && da >= 0 && da < totale && a >= da;
	if (!parte)
		da = 0, a = totale - 1;
	if (a >= totale)
		a = totale - 1;
	lungo = a - da + 1;
	if (da)
		p_g_seekable_seek(flusso, da, 1 /* G_SEEK_SET */, NULL, NULL);
	if (a < totale - 1) {   /* un pezzo con una fine: si legge in memoria, al piu' 4 MB per volta */
		if (lungo > 4 << 20)
			lungo = 4 << 20;
		char *pezzo = malloc(lungo);
		ssize_t letti = 0, k;
		while (pezzo && letti < lungo && (k = p_g_input_stream_read(flusso, pezzo + letti, lungo - letti, NULL, NULL)) > 0)
			letti += k;
		p_g_object_unref(flusso);
		flusso = p_g_memory_input_stream_new_from_data(pezzo, lungo = letti, free);
		a = da + lungo - 1;
	}
	char misura[96];
	void *testate = p_soup_message_headers_new(1 /* SOUP_MESSAGE_HEADERS_RESPONSE */);
	p_soup_message_headers_append(testate, "Accept-Ranges", "bytes");
	p_soup_message_headers_append(testate, "Access-Control-Allow-Origin", "http://tauri.localhost");
	snprintf(misura, sizeof misura, "%ld", lungo);
	p_soup_message_headers_append(testate, "Content-Length", misura);
	if (parte) {
		snprintf(misura, sizeof misura, "bytes %ld-%ld/%ld", da, a, totale);
		p_soup_message_headers_append(testate, "Content-Range", misura);
	}
	Obj *r = p_webkit_uri_scheme_response_new(flusso, lungo);
	p_webkit_uri_scheme_response_set_status(r, parte ? 206 : 200, NULL);
	p_webkit_uri_scheme_response_set_content_type(r, tipo);
	p_webkit_uri_scheme_response_set_http_headers(r, testate);
	p_webkit_uri_scheme_request_finish_with_response(richiesta, r);
	p_g_object_unref(r);
	p_g_object_unref(flusso);
	return 1;
}

static void intercetta(Obj *richiesta, void *dati)
{
	const char *uri = webkit_uri_scheme_request_get_uri(richiesta);
	if (servi_file(richiesta, uri))
		return;
	salta_conservata = host_interno(uri);
	intercetta_motore(richiesta, dati);
	salta_conservata = 0;
}

void webkit_web_context_register_uri_scheme(Obj *contesto, const char *schema, void (*f)(Obj *, void *), void *dati, void *libera)
{
	static void (*vera)(Obj *, const char *, void (*)(Obj *, void *), void *, void *);
	if (!vera)
		vera = dlsym(RTLD_NEXT, "webkit_web_context_register_uri_scheme");
	if (schema && !strcmp(schema, "atl-intercept")) {
		intercetta_motore = f;
		f = intercetta;
	}
	vera(contesto, schema, f, dati, libera);
}
