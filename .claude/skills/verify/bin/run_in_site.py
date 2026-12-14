"""Run a Python file inside the frappe container with a site connected. Used by `crm_env.py script`.

    python run_in_site.py <site> <file.py> [args ...]

The file runs as __main__ with sys.argv = [file, args...] and `frappe` connected as Administrator. Nothing is written
unless the file calls frappe.db.commit(). PYTHONPATH (set by crm_env.py) makes `import nirmaan_crm` load the served
checkout's code.
"""

import runpy
import sys

import frappe

site, path, *rest = sys.argv[1:]
frappe.init(site=site, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
sys.argv = [path, *rest]
try:
    runpy.run_path(path, run_name="__main__")
finally:
    frappe.destroy()
