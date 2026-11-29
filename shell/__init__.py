"""The app shell: pywebview window, push bridge, and product pages under interface/dist (T-31, ADR-0006)."""

__all__ = ["Pusher", "resource_dir", "interface_dist"]

from .paths import interface_dist, resource_dir
from .pusher import Pusher
