from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class HighlightBox:
    x: int
    y: int
    width: int
    height: int
    label: str = ""
    color_rgba: tuple[float, float, float, float] = (0.0, 0.85, 0.55, 0.95)


class X11OverlayHUD:
    """Transparent, click-through GTK3/Cairo overlay window for X11."""

    def __init__(self) -> None:
        self._boxes: List[HighlightBox] = []
        self._window = None

    def set_boxes(self, boxes: List[HighlightBox]) -> None:
        self._boxes = boxes
        if self._window is not None:
            self._window.queue_draw()

    def clear(self) -> None:
        self.set_boxes([])

    def show_blocking(self, initial_boxes: Optional[List[HighlightBox]] = None) -> None:
        import cairo
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, Gtk

        if initial_boxes:
            self._boxes = initial_boxes

        win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_app_paintable(True)
        win.set_decorated(False)
        win.set_keep_above(True)
        win.set_accept_focus(False)

        screen = win.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            win.set_visual(visual)

        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geom = monitor.get_geometry()
        win.move(geom.x, geom.y)
        win.resize(geom.width, geom.height)

        def on_realize(widget: Gtk.Widget) -> None:
            gdk_win = widget.get_window()
            if gdk_win is not None:
                # Empty input shape makes the overlay 100% click-through on X11
                gdk_win.input_shape_combine_region(cairo.Region(), 0, 0)

        def on_draw(_widget: Gtk.Widget, ctx: cairo.Context) -> bool:
            ctx.set_operator(cairo.OPERATOR_SOURCE)
            ctx.set_source_rgba(0.0, 0.0, 0.0, 0.0)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)

            for box in self._boxes:
                r, g, b, a = box.color_rgba
                ctx.set_source_rgba(r, g, b, a)
                ctx.set_line_width(3.0)
                ctx.rectangle(box.x, box.y, box.width, box.height)
                ctx.stroke()

                if box.label:
                    ctx.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                    ctx.set_font_size(14.0)
                    ext = ctx.text_extents(box.label)
                    pad = 5.0
                    badge_y = max(0.0, box.y - ext.height - pad * 2)
                    ctx.set_source_rgba(r, g, b, 0.9)
                    ctx.rectangle(box.x, badge_y, ext.width + pad * 2, ext.height + pad * 2)
                    ctx.fill()

                    ctx.set_source_rgba(0.05, 0.05, 0.05, 1.0)
                    ctx.move_to(box.x + pad, badge_y + ext.height + pad * 0.7)
                    ctx.show_text(box.label)
            return False

        win.connect("realize", on_realize)
        win.connect("draw", on_draw)
        self._window = win
        win.show_all()
        Gtk.main()
