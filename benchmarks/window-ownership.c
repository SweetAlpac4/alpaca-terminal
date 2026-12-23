#define _GNU_SOURCE
#include <dlfcn.h>
#include <EGL/egl.h>
#include <glib-object.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>

static int enabled(void) {
    return getenv("THESEUS_OWNERSHIP_TRACE") &&
        (!strcmp(program_invocation_short_name, "ghostty") ||
         !strcmp(program_invocation_short_name, "alpaca-terminal"));
}

static void record(const char *event, const char *type) {
    FILE *out = fopen(getenv("THESEUS_OWNERSHIP_TRACE"), "a");
    if (!out) return;
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    fprintf(out, "%ld %ld%09ld %s %s\n", (long)getpid(),
            (long)now.tv_sec, now.tv_nsec, event, type);
    fclose(out);
}

static void finalized(gpointer name, GObject *object) {
    (void)object;
    record("weak-notify", name);
}

static void watch(GObject *object) {
    if (!object || !enabled() || g_object_get_data(object, "theseus-watched")) return;
    const char *name = G_OBJECT_TYPE_NAME(object);
    record("create", name);
    g_object_set_data(object, "theseus-watched", GINT_TO_POINTER(1));
    g_object_weak_ref(object, finalized, (gpointer)name);
}

static void window_realized(GObject *window, gpointer unused) {
    (void)unused;
    GObject *(*surface)(GObject *) = dlsym(RTLD_DEFAULT, "gtk_native_get_surface");
    GObject *(*renderer)(GObject *) = dlsym(RTLD_DEFAULT, "gtk_native_get_renderer");
    if (surface) watch(surface(window));
    if (renderer) watch(renderer(window));
}

GObject *g_object_new_with_properties(GType type, guint count,
                                      const char *names[], const GValue values[]) {
    GObject *(*real_new)(GType, guint, const char **, const GValue *) =
        dlsym(RTLD_NEXT, "g_object_new_with_properties");
    GObject *object = real_new(type, count, names, values);
    if (!object || !enabled()) return object;
    const char *name = G_OBJECT_TYPE_NAME(object);
    if (!strcmp(name, "GhosttyWindow")) {
        watch(object);
        g_signal_connect_after(object, "realize", G_CALLBACK(window_realized), NULL);
    } else if (!strcmp(name, "GhosttySurface") || !strcmp(name, "GhosttyRenderSurface")) {
        watch(object);
    }
    return object;
}

GObject *gdk_dmabuf_texture_builder_build(GObject *builder, GDestroyNotify destroy,
                                         gpointer data, GError **error) {
    GObject *(*real_build)(GObject *, GDestroyNotify, gpointer, GError **) =
        dlsym(RTLD_NEXT, "gdk_dmabuf_texture_builder_build");
    GObject *texture = real_build(builder, destroy, data, error);
    watch(texture);
    return texture;
}

EGLContext eglCreateContext(EGLDisplay display, EGLConfig config, EGLContext share,
                            const EGLint *attributes) {
    PFNEGLCREATECONTEXTPROC real_create = dlsym(RTLD_NEXT, "eglCreateContext");
    EGLContext ctx = real_create(display, config, share, attributes);
    if (enabled() && ctx != EGL_NO_CONTEXT) record("create", "EGLContext");
    return ctx;
}

EGLBoolean eglDestroyContext(EGLDisplay display, EGLContext context) {
    PFNEGLDESTROYCONTEXTPROC real_destroy = dlsym(RTLD_NEXT, "eglDestroyContext");
    EGLBoolean result = real_destroy(display, context);
    if (enabled() && result) record("destroy", "EGLContext");
    return result;
}
