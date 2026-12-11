"""Portable permits for a whole plate or independent parts."""
from .card import validated
from .office import Office, compare_cards, manifest, preview, read_file

__all__ = ['Office', 'compare_cards', 'manifest', 'preview', 'read_file', 'validated']
