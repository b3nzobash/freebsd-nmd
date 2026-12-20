/* libnmstub: libnm symbols missing from networkmanager-shim, for plasma-nm on FreeBSD.
 * VPN/WireGuard file import & NMConnection-based add are unsupported (fail with GError);
 * everything else in plasma-nm talks to org.freedesktop.NetworkManager over D-Bus. */
#include <glib.h>
#define UNSUP(e) g_set_error_literal((GError **)(e), g_quark_from_static_string("nm-fbsd"), 1, \
                                     "Not supported on FreeBSD (no libnm)")
void *nm_vpn_plugin_info_list_load(void) { return NULL; }
void *nm_vpn_plugin_info_list_find_by_service(void *l, const char *s) { (void)l; (void)s; return NULL; }
void *nm_vpn_plugin_info_load_editor_plugin(void *p, GError **e) { (void)p; UNSUP(e); return NULL; }
void *nm_vpn_editor_plugin_import(void *p, const char *f, GError **e) { (void)p; (void)f; UNSUP(e); return NULL; }
gboolean nm_vpn_editor_plugin_export(void *p, const char *f, void *c, GError **e) { (void)p; (void)f; (void)c; UNSUP(e); return FALSE; }
void *nm_conn_wireguard_import(const char *f, GError **e) { (void)f; UNSUP(e); return NULL; }
void *nm_client_new(void *c, GError **e) { (void)c; (void)e; return NULL; }
const GPtrArray *nm_client_get_connections(void *c) { static GPtrArray *empty; (void)c; if (!empty) empty = g_ptr_array_new(); return empty; }
void nm_client_add_connection2(void *c, void *s, int f, void *a, gboolean i, void *cn, void *cb, void *u)
{ (void)c; (void)s; (void)f; (void)a; (void)i; (void)cn; (void)cb; (void)u; }
void *nm_client_add_connection2_finish(void *c, void *r, void **o, GError **e) { (void)c; (void)r; (void)o; UNSUP(e); return NULL; }
const char *nm_connection_get_id(void *c) { (void)c; return ""; }
void *nm_connection_to_dbus(void *c, int f) { (void)c; (void)f; return NULL; }
