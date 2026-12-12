#!/usr/bin/env python3
"""Native X11 Window & XTest Pointer/Click/Wheel Helper (libX11.so.6 + libXtst.so.6).

Explicit ctypes argtypes/restype are mandatory on 64-bit Linux so Display*
pointers are never truncated to 32-bit c_int.
"""

import ctypes
import json
import os
import sys
import time


class XWindowAttributes(ctypes.Structure):
  _fields_ = [
      ("x", ctypes.c_int),
      ("y", ctypes.c_int),
      ("width", ctypes.c_int),
      ("height", ctypes.c_int),
      ("border_width", ctypes.c_int),
      ("depth", ctypes.c_int),
      ("visual", ctypes.c_void_p),
      ("root", ctypes.c_ulong),
      ("c_class", ctypes.c_int),
      ("bit_gravity", ctypes.c_int),
      ("win_gravity", ctypes.c_int),
      ("backing_store", ctypes.c_int),
      ("backing_planes", ctypes.c_ulong),
      ("backing_pixel", ctypes.c_ulong),
      ("save_under", ctypes.c_int),
      ("colormap", ctypes.c_ulong),
      ("map_installed", ctypes.c_int),
      ("map_state", ctypes.c_int),
      ("all_event_masks", ctypes.c_long),
      ("your_event_mask", ctypes.c_long),
      ("do_not_propagate_mask", ctypes.c_long),
      ("override_redirect", ctypes.c_int),
      ("screen", ctypes.c_void_p),
  ]


def _load_x11():
  x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
  xtst = ctypes.cdll.LoadLibrary("libXtst.so.6")

  x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
  x11.XOpenDisplay.restype = ctypes.c_void_p

  x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
  x11.XCloseDisplay.restype = ctypes.c_int

  x11.XDefaultScreen.argtypes = [ctypes.c_void_p]
  x11.XDefaultScreen.restype = ctypes.c_int

  x11.XDisplayWidth.argtypes = [ctypes.c_void_p, ctypes.c_int]
  x11.XDisplayWidth.restype = ctypes.c_int

  x11.XDisplayHeight.argtypes = [ctypes.c_void_p, ctypes.c_int]
  x11.XDisplayHeight.restype = ctypes.c_int

  x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
  x11.XDefaultRootWindow.restype = ctypes.c_ulong

  x11.XQueryTree.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.POINTER(ctypes.c_ulong),
      ctypes.POINTER(ctypes.c_ulong),
      ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
      ctypes.POINTER(ctypes.c_uint),
  ]
  x11.XQueryTree.restype = ctypes.c_int

  x11.XGetWindowAttributes.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.POINTER(XWindowAttributes),
  ]
  x11.XGetWindowAttributes.restype = ctypes.c_int

  x11.XFetchName.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.POINTER(ctypes.c_char_p),
  ]
  x11.XFetchName.restype = ctypes.c_int

  x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
  x11.XInternAtom.restype = ctypes.c_ulong

  x11.XGetWindowProperty.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.c_ulong,
      ctypes.c_long,
      ctypes.c_long,
      ctypes.c_int,
      ctypes.c_ulong,
      ctypes.POINTER(ctypes.c_ulong),
      ctypes.POINTER(ctypes.c_int),
      ctypes.POINTER(ctypes.c_ulong),
      ctypes.POINTER(ctypes.c_ulong),
      ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte)),
  ]
  x11.XGetWindowProperty.restype = ctypes.c_int

  x11.XRaiseWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
  x11.XRaiseWindow.restype = ctypes.c_int

  x11.XSetInputFocus.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.c_int,
      ctypes.c_ulong,
  ]
  x11.XSetInputFocus.restype = ctypes.c_int

  x11.XWarpPointer.argtypes = [
      ctypes.c_void_p,
      ctypes.c_ulong,
      ctypes.c_ulong,
      ctypes.c_int,
      ctypes.c_int,
      ctypes.c_uint,
      ctypes.c_uint,
      ctypes.c_int,
      ctypes.c_int,
  ]
  x11.XWarpPointer.restype = ctypes.c_int

  x11.XFlush.argtypes = [ctypes.c_void_p]
  x11.XFlush.restype = ctypes.c_int

  x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
  x11.XSync.restype = ctypes.c_int

  x11.XFree.argtypes = [ctypes.c_void_p]
  x11.XFree.restype = ctypes.c_int

  xtst.XTestFakeMotionEvent.argtypes = [
      ctypes.c_void_p,
      ctypes.c_int,
      ctypes.c_int,
      ctypes.c_int,
      ctypes.c_ulong,
  ]
  xtst.XTestFakeMotionEvent.restype = ctypes.c_int

  xtst.XTestFakeButtonEvent.argtypes = [
      ctypes.c_void_p,
      ctypes.c_uint,
      ctypes.c_int,
      ctypes.c_ulong,
  ]
  xtst.XTestFakeButtonEvent.restype = ctypes.c_int

  return x11, xtst


def _get_wm_name(x11, dpy, wid):
  net_wm_name = x11.XInternAtom(dpy, b"_NET_WM_NAME", 0)
  utf8_string = x11.XInternAtom(dpy, b"UTF8_STRING", 0)
  actual_type = ctypes.c_ulong()
  actual_format = ctypes.c_int()
  nitems = ctypes.c_ulong()
  bytes_after = ctypes.c_ulong()
  prop = ctypes.POINTER(ctypes.c_ubyte)()

  for atom_req in (net_wm_name, x11.XInternAtom(dpy, b"WM_NAME", 0)):
    res = x11.XGetWindowProperty(
        dpy,
        wid,
        atom_req,
        0,
        1024,
        0,
        0,  # AnyPropertyType
        ctypes.byref(actual_type),
        ctypes.byref(actual_format),
        ctypes.byref(nitems),
        ctypes.byref(bytes_after),
        ctypes.byref(prop),
    )
    if res == 0 and prop and nitems.value > 0:
      raw = bytes(prop[: nitems.value])
      x11.XFree(prop)
      txt = raw.decode("utf-8", errors="ignore").strip("\x00").strip()
      if txt:
        return txt
    elif prop:
      x11.XFree(prop)

  name_ptr = ctypes.c_char_p()
  if x11.XFetchName(dpy, wid, ctypes.byref(name_ptr)) != 0 and name_ptr.value:
    txt = name_ptr.value.decode("utf-8", errors="ignore").strip()
    x11.XFree(name_ptr)
    if txt:
      return txt

  # Also check direct child windows in case Chrome sets _NET_WM_NAME on an inner frame
  root_ret = ctypes.c_ulong()
  parent_ret = ctypes.c_ulong()
  children_ptr = ctypes.POINTER(ctypes.c_ulong)()
  nchildren = ctypes.c_uint()
  if (
      x11.XQueryTree(
          dpy,
          wid,
          ctypes.byref(root_ret),
          ctypes.byref(parent_ret),
          ctypes.byref(children_ptr),
          ctypes.byref(nchildren),
      )
      != 0
      and nchildren.value > 0
  ):
    child_ids = [children_ptr[i] for i in range(nchildren.value)]
    x11.XFree(children_ptr)
    for cid in child_ids:
      if x11.XFetchName(dpy, cid, ctypes.byref(name_ptr)) != 0 and name_ptr.value:
        txt = name_ptr.value.decode("utf-8", errors="ignore").strip()
        x11.XFree(name_ptr)
        if txt:
          return txt
  return ""


def _query_visible_tree(x11, dpy, min_w=200, min_h=200):
  root = x11.XDefaultRootWindow(dpy)
  root_ret = ctypes.c_ulong()
  parent_ret = ctypes.c_ulong()
  children_ptr = ctypes.POINTER(ctypes.c_ulong)()
  nchildren = ctypes.c_uint()
  if (
      x11.XQueryTree(
          dpy,
          root,
          ctypes.byref(root_ret),
          ctypes.byref(parent_ret),
          ctypes.byref(children_ptr),
          ctypes.byref(nchildren),
      )
      == 0
  ):
    return []

  count = nchildren.value
  wids = [children_ptr[i] for i in range(count)] if count > 0 else []
  if children_ptr:
    x11.XFree(children_ptr)

  visible = []
  attr = XWindowAttributes()
  for wid in wids:
    if x11.XGetWindowAttributes(dpy, wid, ctypes.byref(attr)) != 0:
      # IsViewable == 2
      if attr.map_state == 2 and attr.width >= min_w and attr.height >= min_h:
        visible.append({
            "xid": hex(wid),
            "xidInt": int(wid),
            "x": int(attr.x),
            "y": int(attr.y),
            "width": int(attr.width),
            "height": int(attr.height),
            "title": _get_wm_name(x11, dpy, wid),
        })
  return visible


def _parse_xid(raw):
  s = str(raw).strip()
  return int(s, 16) if s.lower().startswith("0x") else int(s, 10)


def main():
  display_name = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DISPLAY", ":99")
  cmd = sys.argv[2] if len(sys.argv) > 2 else "stream"

  x11, xtst = _load_x11()
  dpy = x11.XOpenDisplay(display_name.encode("utf-8"))
  if not dpy:
    sys.stderr.write(f"Failed to open X11 display {display_name}\n")
    sys.exit(2)

  try:
    screen_num = x11.XDefaultScreen(dpy)
    screen_w = x11.XDisplayWidth(dpy, screen_num)
    screen_h = x11.XDisplayHeight(dpy, screen_num)

    if cmd == "screen_size":
      print(json.dumps({"display": display_name, "width": screen_w, "height": screen_h}))
      return

    if cmd == "query_tree":
      min_w = int(sys.argv[3]) if len(sys.argv) > 3 else 200
      min_h = int(sys.argv[4]) if len(sys.argv) > 4 else 200
      print(json.dumps(_query_visible_tree(x11, dpy, min_w, min_h)))
      return

    if cmd == "wm_name":
      wid = _parse_xid(sys.argv[3])
      print(json.dumps({"xid": hex(wid), "title": _get_wm_name(x11, dpy, wid)}))
      return

    if cmd == "raise":
      wid = _parse_xid(sys.argv[3])
      x11.XRaiseWindow(dpy, wid)
      # RevertToParent = 2, CurrentTime = 0
      x11.XSetInputFocus(dpy, wid, 2, 0)
      x11.XFlush(dpy)
      x11.XSync(dpy, 0)
      print(json.dumps({"ok": True, "xid": hex(wid), "action": "raise_and_focus"}))
      return

    if cmd == "focus":
      wid = _parse_xid(sys.argv[3])
      x11.XSetInputFocus(dpy, wid, 2, 0)
      x11.XFlush(dpy)
      x11.XSync(dpy, 0)
      print(json.dumps({"ok": True, "xid": hex(wid), "action": "focus"}))
      return

    # Persistent stdin stream mode
    def clamp_xy(rx, ry):
      cx = max(0, min(screen_w - 1, int(round(float(rx)))))
      cy = max(0, min(screen_h - 1, int(round(float(ry)))))
      return cx, cy

    for raw_line in sys.stdin:
      line = raw_line.strip()
      if not line:
        continue
      parts = line.split()
      op = parts[0].lower()

      if op == "ping":
        sys.stdout.write("PONG\n")
        sys.stdout.flush()
      elif op == "move" and len(parts) >= 3:
        cx, cy = clamp_xy(parts[1], parts[2])
        xtst.XTestFakeMotionEvent(dpy, -1, cx, cy, 0)
        x11.XFlush(dpy)
      elif op == "click" and len(parts) >= 3:
        cx, cy = clamp_xy(parts[1], parts[2])
        btn = int(parts[3]) if len(parts) >= 4 else 1
        xtst.XTestFakeMotionEvent(dpy, -1, cx, cy, 0)
        x11.XFlush(dpy)
        time.sleep(0.012)
        xtst.XTestFakeButtonEvent(dpy, btn, 1, 0)
        x11.XFlush(dpy)
        time.sleep(0.018)
        xtst.XTestFakeButtonEvent(dpy, btn, 0, 0)
        x11.XFlush(dpy)
        if len(parts) >= 5 and parts[4] == "ack":
          sys.stdout.write(f"ACK click {cx} {cy}\n")
          sys.stdout.flush()
      elif op == "wheel" and len(parts) >= 4:
        cx, cy = clamp_xy(parts[1], parts[2])
        btn = int(parts[3])  # 4 = up, 5 = down
        clicks = max(1, int(parts[4])) if len(parts) >= 5 else 3
        xtst.XTestFakeMotionEvent(dpy, -1, cx, cy, 0)
        x11.XFlush(dpy)
        for _ in range(clicks):
          xtst.XTestFakeButtonEvent(dpy, btn, 1, 0)
          x11.XFlush(dpy)
          time.sleep(0.008)
          xtst.XTestFakeButtonEvent(dpy, btn, 0, 0)
          x11.XFlush(dpy)
          time.sleep(0.015)
        if len(parts) >= 6 and parts[5] == "ack":
          sys.stdout.write(f"ACK wheel {cx} {cy} {btn} {clicks}\n")
          sys.stdout.flush()
      elif op == "raise" and len(parts) >= 2:
        wid = _parse_xid(parts[1])
        x11.XRaiseWindow(dpy, wid)
        x11.XSetInputFocus(dpy, wid, 2, 0)
        x11.XFlush(dpy)
        x11.XSync(dpy, 0)
      elif len(parts) == 2:
        # Backwards-compatible "<x> <y>" motion line
        try:
          cx, cy = clamp_xy(parts[0], parts[1])
          xtst.XTestFakeMotionEvent(dpy, -1, cx, cy, 0)
          x11.XFlush(dpy)
        except ValueError:
          pass
  finally:
    x11.XCloseDisplay(dpy)


if __name__ == "__main__":
  main()
