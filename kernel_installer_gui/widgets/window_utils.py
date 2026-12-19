"""
Window helpers: title bar with minimize / maximize / close for every window
and dialog, and sizing that always fits the usable screen area (excluding
panels and docks).
"""

import math

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GLib

from .. import APP_NAME

# Window buttons on the right: minimize, maximize, close
DECORATION_LAYOUT = ":minimize,maximize,close"


# ------------------------------------------------------------ window buttons
# The buttons are drawn by the app itself (not taken from the GTK theme or the
# icon theme), so they are always visible, whatever theme KDE/GNOME uses.
_BTN_CSS = b"""
button.mainuan-winbtn {
  min-width: 26px; min-height: 26px; padding: 0; margin: 0 1px;
  border-radius: 13px; border: none; box-shadow: none;
  background-image: none; background-color: transparent;
}
button.mainuan-winbtn:hover { background-color: alpha(#0cd0db, 0.25); }
button.mainuan-winbtn.close:hover { background-color: #d93a3a; }
"""
_css_installed = False

try:  # cairo drawing needs python3-gi-cairo; fall back to text glyphs
    gi.require_foreign('cairo')
    _HAVE_CAIRO = True
except Exception:
    _HAVE_CAIRO = False
_GLYPHS = {"minimize": "\u2014", "maximize": "\u25a1", "close": "\u2715"}


def _install_button_css() -> None:
    global _css_installed
    if _css_installed:
        return
    screen = Gdk.Screen.get_default()
    if screen is None:
        return
    provider = Gtk.CssProvider()
    provider.load_from_data(_BTN_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _css_installed = True


def _draw_glyph(area, cr, kind, window):
    w, h = area.get_allocated_width(), area.get_allocated_height()
    ctx = area.get_style_context()
    col = ctx.get_color(ctx.get_state())
    btn = area.get_parent()
    if kind == "close" and btn is not None and btn.get_state_flags() & Gtk.StateFlags.PRELIGHT:
        cr.set_source_rgba(1, 1, 1, 1)
    else:
        cr.set_source_rgba(col.red, col.green, col.blue, 1)
    cr.set_line_width(1.6)
    cx, cy, r = w / 2.0, h / 2.0, 5.0
    if kind == "minimize":
        cr.move_to(cx - r, cy + 3.5)
        cr.line_to(cx + r, cy + 3.5)
    elif kind == "maximize":
        if window.is_maximized():   # "restore" glyph: two overlapping squares
            cr.rectangle(cx - r + 0.5, cy - r + 3.5, 2 * r - 3, 2 * r - 3)
            cr.move_to(cx - r + 3.5, cy - r + 3.5)
            cr.line_to(cx - r + 3.5, cy - r + 0.5)
            cr.line_to(cx + r - 0.5, cy - r + 0.5)
            cr.line_to(cx + r - 0.5, cy + r - 3.5)
            cr.line_to(cx + r - 3.5, cy + r - 3.5)
        else:
            cr.rectangle(cx - r + 0.5, cy - r + 0.5, 2 * r - 1, 2 * r - 1)
    else:  # close
        cr.move_to(cx - r, cy - r)
        cr.line_to(cx + r, cy + r)
        cr.move_to(cx + r, cy - r)
        cr.line_to(cx - r, cy + r)
    cr.stroke()
    return False


def _toggle_maximize(window):
    if window.is_maximized():
        window.unmaximize()
    else:
        window.maximize()


def create_window_buttons(window: Gtk.Window) -> Gtk.Box:
    """Minimize / maximize / close buttons (left to right) for ``window``."""
    _install_button_css()
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
    tips = {"minimize": "Minimizar", "maximize": "Maximizar", "close": "Fechar"}
    try:
        from ..locale.i18n import _
        tips = {"minimize": _("Minimize"), "maximize": _("Maximize"), "close": _("Close")}
    except Exception:
        pass
    actions = {
        "minimize": lambda b: window.iconify(),
        "maximize": lambda b: _toggle_maximize(window),
        "close": lambda b: window.close(),
    }
    for kind in ("minimize", "maximize", "close"):
        btn = Gtk.Button()
        btn.set_relief(Gtk.ReliefStyle.NONE)
        btn.set_can_focus(False)
        btn.set_valign(Gtk.Align.CENTER)
        btn.set_tooltip_text(tips[kind])
        sc = btn.get_style_context()
        sc.add_class("mainuan-winbtn")
        sc.add_class(kind)
        if _HAVE_CAIRO:
            area = Gtk.DrawingArea()
            area.set_size_request(26, 26)
            area.connect("draw", _draw_glyph, kind, window)
        else:
            area = Gtk.Label(label=_GLYPHS[kind])
            area.set_size_request(26, 26)
        btn.add(area)
        btn.connect("clicked", actions[kind])
        btn.connect("state-flags-changed", lambda b, f, a=area: a.queue_draw())
        box.pack_start(btn, False, False, 0)
    # Redraw the maximize/restore glyph when the window state changes
    window.connect("window-state-event", lambda w, e: box.foreach(lambda c: c.queue_draw()))
    box.show_all()
    return box


def apply_titlebar(window: Gtk.Window, title: str = None, subtitle: str = None) -> Gtk.HeaderBar:
    """
    Give ``window`` a title bar with minimize, maximize and close buttons
    always visible in the top-right corner. Must be called before the window
    is shown. Widgets packed later with ``header.pack_end`` appear to the
    left of the window buttons.
    """
    header = Gtk.HeaderBar()
    # Theme buttons are hidden: on some themes/desktops (e.g. Kubuntu) they
    # are invisible or missing. Our own buttons are used instead.
    header.set_show_close_button(False)
    header.set_title(title or window.get_title() or APP_NAME)
    if subtitle:
        header.set_subtitle(subtitle)
    header.pack_end(create_window_buttons(window))
    window.set_titlebar(header)
    window.set_resizable(True)
    window.set_deletable(True)
    # NORMAL hint: window managers keep minimize / maximize available
    window.set_type_hint(Gdk.WindowTypeHint.NORMAL)
    header.show_all()
    return header


class MessageDialog(Gtk.MessageDialog):
    """Gtk.MessageDialog that always has a full title bar."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('use_header_bar', 0)
        super().__init__(*args, **kwargs)
        apply_titlebar(self, APP_NAME)


class AboutDialog(Gtk.AboutDialog):
    """Gtk.AboutDialog that always has a full title bar."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('use_header_bar', 0)
        super().__init__(*args, **kwargs)
        apply_titlebar(self, APP_NAME)


# ----------------------------------------------------------------- screen fit
def get_workarea(window: Gtk.Window = None) -> Gdk.Rectangle:
    """Usable area (monitor minus panels) of the monitor showing ``window``."""
    display = Gdk.Display.get_default()
    monitor = None
    try:
        if window is not None and window.get_window() is not None:
            monitor = display.get_monitor_at_window(window.get_window())
        if monitor is None:
            monitor = display.get_primary_monitor() or display.get_monitor(0)
        return monitor.get_workarea()
    except Exception:
        return None


def fit_default_size(window: Gtk.Window, pref_w: int, pref_h: int,
                     w_ratio: float = 0.92, h_ratio: float = 0.88) -> None:
    """Set a default size no larger than a share of the usable screen area."""
    wa = get_workarea()
    if wa is None:
        window.set_default_size(pref_w, pref_h)
        return
    window.set_default_size(min(pref_w, int(wa.width * w_ratio)),
                            min(pref_h, int(wa.height * h_ratio)))


def keep_inside_workarea(window: Gtk.Window) -> bool:
    """
    Shrink / move the window so it never hides behind a panel or leaves the
    screen. Safe to call repeatedly (e.g. on map and when the monitor changes).
    """
    try:
        if window.is_maximized() or window.get_window() is None:
            return False
        wa = get_workarea(window)
        if wa is None:
            return False
        w, h = window.get_size()
        dw, dh = decoration_size(window)
        nw, nh = min(w, wa.width - dw), min(h, int(wa.height * 0.96) - dh)
        if (nw, nh) != (w, h):
            window.resize(nw, nh)
        x, y = window.get_position()
        nx = max(wa.x, min(x, wa.x + wa.width - nw - dw))
        ny = max(wa.y, min(y, wa.y + wa.height - nh - dh))
        if (nx, ny) != (x, y):
            window.move(nx, ny)
    except Exception:
        pass
    return False  # for GLib.idle_add / timeout_add (run once)


def enable_auto_fit(window: Gtk.Window) -> None:
    """Re-check the window position/size when it is shown or the screen changes."""
    def schedule(*args):
        GLib.timeout_add(200, keep_inside_workarea, window)
        return False

    window.connect('map-event', schedule)
    screen = window.get_screen()
    if screen is not None:
        screen.connect('monitors-changed', schedule)
        screen.connect('size-changed', schedule)


def fit_to_content(window: Gtk.Window, scroll: Gtk.ScrolledWindow,
                   max_h_ratio: float = 0.95) -> bool:
    """
    Resize ``window`` vertically so the content of ``scroll`` (the part that
    holds the information) is shown entirely, with no empty space and nothing
    hidden. Never taller than the usable screen area: on small screens the
    content scrolls instead. The width is kept.
    """
    try:
        if window.get_window() is None or window.is_maximized():
            return False
        child = scroll.get_child()
        if child is None:
            return False
        if isinstance(child, Gtk.Viewport):
            child = child.get_child()
        sw = scroll.get_allocated_width()
        _min, nat = child.get_preferred_height_for_width(max(1, sw - 16))
        delta = nat - scroll.get_allocated_height() + 4
        w, h = window.get_size()
        new_h = h + delta
        wa = get_workarea(window)
        if wa is not None:
            dw, dh = decoration_size(window)
            new_h = min(new_h, int(wa.height * max_h_ratio) - dh)
            w = min(w, wa.width - dw)
        min_h, _n = window.get_preferred_height()
        new_h = max(new_h, min_h)
        if abs(new_h - h) > 2:
            window.resize(w, new_h)
        GLib.timeout_add(120, keep_inside_workarea, window)
    except Exception:
        pass
    return False  # run once


def enable_fit_on_open(window: Gtk.Window, scroll: Gtk.ScrolledWindow,
                       delays=(150, 1200)) -> None:
    """Fit the window height to the content of ``scroll`` when it opens."""
    def on_map(*args):
        for d in delays:
            GLib.timeout_add(d, fit_to_content, window, scroll)
        return False
    window.connect('map-event', on_map)


# ------------------------------------------------------ centred dialogs
def decoration_size(window: Gtk.Window):
    """
    Extra width/height of the visible window that get_size() does not count
    (client-side title bar and shadow). Estimated before the window is shown.
    """
    try:
        gw = window.get_window()
        if gw is not None:
            fe = gw.get_frame_extents()
            w, h = window.get_size()
            if fe.height > 0:
                return max(0, fe.width - w), max(0, fe.height - h)
    except Exception:
        pass
    return 12, 60
def is_wayland() -> bool:
    try:
        return 'wayland' in type(Gdk.Display.get_default()).__name__.lower()
    except Exception:
        return False


def safe_area(window: Gtk.Window = None):
    """
    (x, y, width, height) where a window can be placed without hiding behind
    panels. On X11 the work area already excludes panels; on Wayland GTK only
    knows the full monitor, so room is kept for a panel at the edges.
    """
    wa = get_workarea(window)
    if wa is None:
        return None
    if is_wayland():
        mx, my = int(wa.width * 0.03), int(wa.height * 0.07)  # ~panel + margin
    else:
        mx, my = int(wa.width * 0.02), int(wa.height * 0.03)
    return (wa.x + mx, wa.y + my, wa.width - 2 * mx, wa.height - 2 * my)


def center_in_screen(window: Gtk.Window) -> bool:
    """Centre ``window`` in the usable screen area (X11; on Wayland the
    compositor places dialogs, so the size is what keeps it inside)."""
    try:
        if window.get_window() is None or window.is_maximized():
            return False
        area = safe_area(window)
        if area is None:
            return False
        x, y, aw, ah = area
        dw, dh = decoration_size(window)
        w, h = window.get_size()
        w, h = min(w, aw - dw), min(h, ah - dh)
        window.resize(w, h)
        if not is_wayland():
            # position refers to the visible frame (title bar included)
            window.move(x + (aw - w - dw) // 2, y + (ah - h - dh) // 2)
    except Exception:
        pass
    return False


def setup_centered_dialog(window: Gtk.Window, pref_w: int, pref_h: int) -> None:
    """
    Initial size that always fits inside the screen margins (never behind the
    bottom panel), centred on the screen, and re-centred every time it opens.
    """
    area = safe_area()
    if area is not None:
        dw, dh = decoration_size(window)
        pref_w, pref_h = min(pref_w, area[2] - dw), min(pref_h, area[3] - dh)
    window.set_default_size(pref_w, pref_h)
    window.set_position(Gtk.WindowPosition.CENTER)
    window.connect('map-event', lambda *a: GLib.timeout_add(60, center_in_screen, window) and False)


def fit_dialog_centered(window: Gtk.Window, scroll: Gtk.ScrolledWindow) -> bool:
    """
    Adapt the dialog height to the content of ``scroll`` inside the screen
    margins and keep it centred. On Wayland the dialog only shrinks (growing
    would push its bottom edge behind the panel, as it cannot be moved).
    """
    try:
        if window.get_window() is None or window.is_maximized():
            return False
        child = scroll.get_child()
        if isinstance(child, Gtk.Viewport):
            child = child.get_child()
        _min, nat = child.get_preferred_height_for_width(max(1, scroll.get_allocated_width() - 16))
        w, h = window.get_size()
        need = h + nat - scroll.get_allocated_height() + 4
        area = safe_area(window)
        limit = (area[3] - decoration_size(window)[1]) if area is not None else need
        new_h = min(need, limit)
        if is_wayland():
            new_h = min(new_h, h)
        new_h = max(new_h, window.get_preferred_height()[0])
        if abs(new_h - h) > 2:
            window.resize(w, new_h)
        GLib.timeout_add(80, center_in_screen, window)
    except Exception:
        pass
    return False
