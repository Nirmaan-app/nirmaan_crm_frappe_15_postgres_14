"""UI helpers for the CRM's forms: shadcn dialogs + react-hook-form inputs + react-select comboboxes.
Fields are found by their VISIBLE LABEL, so the tests survive markup changes in the merge."""
import re

FAB = "button[aria-label='Open menu']"


def settle(page, ms=1200):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def goto(ctx, page, route):
    page.goto(ctx.env.app_url(ctx.fmt(route)))
    settle(page)


def dialog(page):
    d = page.get_by_role("dialog").last
    d.wait_for(state="visible", timeout=8000)
    return d


def open_fab(page, option):
    page.locator(FAB).last.click(force=True)
    page.wait_for_timeout(500)
    page.get_by_text(option, exact=True).locator("visible=true").last.click()
    return dialog(page)


def _field(d, label):
    lab = d.locator("label").filter(has_text=re.compile(r"^\s*" + re.escape(label) + r"\s*\*?\s*$")).first
    return lab.locator("xpath=ancestor::div[.//input or .//textarea or .//select][1]")


def fill(d, label, value):
    box = _field(d, label)
    box.locator("input:not([role=combobox]):not([type=checkbox]):not([type=file]), textarea").first.fill(str(value))


def choose(d, label, option, typed=None):
    """react-select: type to filter, then click the matching option (exact text first)."""
    box = _field(d, label)
    if not box.locator("input[role=combobox]").count() and box.locator("select").count():
        box.locator("select").first.select_option(label=option)
        return
    inp = box.locator("input[role=combobox]").first
    inp.click(force=True)
    inp.fill(typed if typed is not None else option)
    page = d.page
    page.wait_for_timeout(900)
    opts = page.locator("[id*='-option-']")
    exact = opts.filter(has_text=re.compile("^" + re.escape(option) + "$"))
    (exact.first if exact.count() else opts.filter(has_text=option).first).click()
    page.wait_for_timeout(300)


def select_native(d, label, option):
    _field(d, label).locator("select").first.select_option(label=option)


def check(d, label):
    _field(d, label).locator("input[type=checkbox], button[role=checkbox]").first.click()


def click(d, name):
    d.get_by_role("button", name=name, exact=True).last.click()


def toast(page, pattern, timeout=8000):
    """Text of the first toast matching pattern, or None."""
    loc = page.get_by_text(re.compile(pattern, re.I)).locator("visible=true").first
    try:
        loc.wait_for(state="visible", timeout=timeout)
        return loc.inner_text().strip()
    except Exception:
        return None


def dialog_closed(page, timeout=8000):
    try:
        page.get_by_role("dialog").last.wait_for(state="hidden", timeout=timeout)
        return True
    except Exception:
        return False


def options(d, label, typed=""):
    """react-select: the option texts offered after typing `typed` (closes the menu without choosing)."""
    box = _field(d, label)
    inp = box.locator("input[role=combobox]").first
    inp.click(force=True)
    if typed:
        inp.fill(typed)
    page = d.page
    page.wait_for_timeout(900)
    out = [t.strip() for t in page.locator("[id*='-option-']").all_inner_texts()]
    # close the menu by clicking the dialog title (Escape would close the whole dialog)
    d.get_by_role("heading").first.click()
    page.wait_for_timeout(300)
    return out
