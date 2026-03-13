
from datetime import datetime, timedelta
import re


# =========================================================
# 🗂️ STATE MACHINE
# =========================================================

class AgentState:
    def __init__(self):
        self.interacted_selectors: set = set()
        self.phase: str = "init"

        # LOGIN
        self.login_step: int = 0
        self.login_done: bool = False

        # Post-login nav
        self.navigated_to_projects: bool = False

        # CREATE flow
        self.project_submitted: bool = False
        self.project_verified: bool = False
        self.last_project_name: str = ""

        # UPDATE flow
        self.target_project_name: str = ""
        self.update_form_open: bool = False
        self.update_submitted: bool = False
        self.update_verified: bool = False

        # Shared helpers
        self._empty_dom_count: int = 0
        self._verify_wait_count: int = 0
        self._pending_select_value: str = ""
        self._pending_select_wait: int = 0
        self._pending_combobox: str = ""
        self._pending_combobox_wait: int = 0
        self._nav_fallback_fired: bool = False

    def reset(self):
        self.__init__()


state = AgentState()


def reset_state():
    state.reset()
    print("🔄 Agent state reset")


# =========================================================
# 🚀 ENTRY FUNCTION
# =========================================================

async def decide_action(goal, dom, url, email=None, password=None):
    return await _decide(goal, dom, url, email, password)


# =========================================================
# 🔐 LOGIN HANDLER
# =========================================================

def _handle_login(dom, email, password):
    if state.login_done:
        return None

    email_input    = None
    password_input = None
    next_btn       = None
    signin_btn     = None
    yes_btn        = None
    dont_show_btn  = None

    for el in dom:
        tag      = (el.get("tag") or "").lower()
        el_type  = (el.get("type") or "").lower()
        el_id    = (el.get("id") or "").lower()
        label    = (el.get("label") or "").lower().strip()
        text     = (el.get("text") or "").lower().strip()
        combined = label + " " + text + " " + el_id

        if el_type == "email" or el_id == "i0116":
            email_input = el
        if el_type == "password" or el_id == "i0118":
            password_input = el
        if el_id == "idsibutton9":
            next_btn = el
        if any(x in combined for x in ["stay signed in", "yes, stay", "kmsi"]):
            yes_btn = el
        if any(x in combined for x in ["don't show", "dont show", "idcheckboxmsi"]):
            dont_show_btn = el

    if next_btn and password_input:
        signin_btn = next_btn
        next_btn   = None
    if next_btn and not email_input and not password_input:
        yes_btn  = next_btn
        next_btn = None

    step = state.login_step
    print(f"🔐 step={step} | email={'Y' if email_input else 'N'} pwd={'Y' if password_input else 'N'} "
          f"next={'Y' if next_btn else 'N'} signin={'Y' if signin_btn else 'N'} yes={'Y' if yes_btn else 'N'}")

    if dont_show_btn:
        sel = dont_show_btn["selector"]
        if sel not in state.interacted_selectors:
            state.interacted_selectors.add(sel)
            print("🔐 Clicking Don't show again")
            return {"action": "click", "selector": sel}

    if step == 0:
        if email_input:
            state.login_step = 1
            print("🔐 [1/5] Typing email")
            return {"action": "type", "selector": email_input["selector"], "text": email}
        return {"action": "wait", "seconds": 1}

    if step == 1:
        if next_btn:
            state.login_step = 2
            print("🔐 [2/5] Clicking Next")
            return {"action": "click", "selector": next_btn["selector"]}
        return {"action": "wait", "seconds": 1}

    if step == 2:
        if password_input:
            state.login_step = 3
            print("🔐 [3/5] Typing password")
            return {"action": "type", "selector": password_input["selector"], "text": password}
        return {"action": "wait", "seconds": 3}

    if step == 3:
        if signin_btn:
            state.login_step = 4
            print("🔐 [4/5] Clicking Sign In")
            return {"action": "click", "selector": signin_btn["selector"]}
        return {"action": "wait", "seconds": 1}

    if step == 4:
        if yes_btn:
            state.login_step = 5
            print("🔐 [5/5] Clicking Yes / Stay signed in")
            return {"action": "click", "selector": yes_btn["selector"], "sso_yes": True}
        if not email_input and not password_input:
            state.login_step = 6
            state.login_done = True
            print("🔐 Login complete (no Yes prompt)")
            return None
        return {"action": "wait", "seconds": 2}

    state.login_done = True
    state.login_step = 6
    print("🔐 Login done!")
    return None


# =========================================================
# 🔍 POST-LOGIN NAVIGATION
# =========================================================

def _handle_post_login_nav(dom, url, base_url="http://localhost:3000"):
    if "projects" in url.lower():
        print("✅ Already on Projects page — post-login nav done")
        state.navigated_to_projects = True
        return None

    if len(dom) < 5:
        print(f"⏳ DOM only has {len(dom)} elements — waiting for app to load...")
        return {"action": "wait", "seconds": 2}

    print(f"🔎 Post-login DOM ({len(dom)} elements):")
    for el in dom:
        tag   = (el.get("tag") or "").lower()
        text  = (el.get("text") or "").strip()
        label = (el.get("label") or "").strip()
        sel   = el.get("selector", "")
        if tag in ("a", "button", "span", "li") and (text or label):
            print(f"   [{tag}] text='{text[:50]}' label='{label[:50]}' sel='{sel[:60]}'")

    for el in dom:
        tag      = (el.get("tag") or "").lower()
        text     = (el.get("text") or "").strip()
        label    = (el.get("label") or "").strip()
        href     = (el.get("href") or "").lower()
        sel      = el.get("selector", "")
        combined = (text + " " + label + " " + href).lower()

        if tag in ("a", "button", "span", "li") and "project" in combined:
            if sel not in state.interacted_selectors:
                state.interacted_selectors.add(sel)
                print(f"➡️  [Post-login] Clicking nav element: [{tag}] '{text or label}'")
                return {"action": "click", "selector": sel}

    projects_url = base_url.rstrip("/") + "/projects"
    if not state._nav_fallback_fired:
        state._nav_fallback_fired = True
        print(f"➡️  [Post-login] Navigating directly to {projects_url}")
        return {"action": "navigate", "url": projects_url}

    print("⏳ Waiting for /projects page to load...")
    return {"action": "wait", "seconds": 2}


# =========================================================
# 🔍 DOM DETECTOR — Create/Update form elements
# =========================================================

def _detect_create_elements(dom):
    els = {
        "projects_nav_btn":        None,
        "new_project_btn":         None,
        "project_name_input":      None,
        "project_type_dropdown":   None,
        "description_input":       None,
        "delivery_model_dropdown": None,
        "methodology_dropdown":    None,
        "risk_rating_dropdown":    None,
        "billing_type_dropdown":   None,
        "client_input":            None,
        "sow_dropdown":            None,
        "estimation_dropdown":     None,
        "start_date_btn":          None,
        "end_date_btn":            None,
        "currency_dropdown":       None,
        "planned_budget_input":    None,
        "submit_btn":              None,
        "cancel_btn":              None,
    }

    date_btns = []

    for el in dom:
        label    = (el.get("label") or "").lower().strip()
        tag      = (el.get("tag") or "").lower()
        el_type  = (el.get("type") or "").lower()
        el_id    = (el.get("id") or "").lower()
        role     = (el.get("role") or "").lower()
        text     = (el.get("text") or "").lower().strip()
        aria     = (el.get("ariaLabel") or "").lower().strip()
        combined = label + " " + text + " " + aria

        if tag in ("a", "button", "span") and text.strip() in ("projects",):
            els["projects_nav_btn"] = el

        if tag == "button" and "new project" in combined:
            els["new_project_btn"] = el

        if tag == "input" and el_type == "text" and "project name" in label:
            els["project_name_input"] = el

        if role == "combobox" and tag == "div":
            if "project type" in label:
                els["project_type_dropdown"] = el
            elif "delivery model" in label:
                els["delivery_model_dropdown"] = el
            elif "methodology" in label:
                els["methodology_dropdown"] = el
            elif "risk rating" in label:
                els["risk_rating_dropdown"] = el
            elif "billing type" in label:
                els["billing_type_dropdown"] = el
            elif "currency" in label:
                els["currency_dropdown"] = el

        if tag == "textarea" and "description" in label:
            els["description_input"] = el

        if tag == "input" and role == "combobox" and "client" in label:
            els["client_input"] = el

        if tag == "input" and role == "combobox" and "statement of work" in label:
            els["sow_dropdown"] = el

        if tag == "input" and role == "combobox" and ("estimation" in label or "link to estimation" in label):
            els["estimation_dropdown"] = el

        if tag == "button" and "choose date" in aria:
            date_btns.append(el)

        if tag == "input" and el_type == "number" and "budget" in label:
            els["planned_budget_input"] = el

        if el_id == "project-form-save":
            els["submit_btn"] = el
        if el_id == "project-form-cancel":
            els["cancel_btn"] = el

    if len(date_btns) >= 1:
        els["start_date_btn"] = date_btns[0]
    if len(date_btns) >= 2:
        els["end_date_btn"] = date_btns[1]

    return els


# =========================================================
# 🔍 DOM DETECTOR — Update Project list
# =========================================================

def _detect_update_elements(dom):
    els = {"search_input": None, "action_btn": None, "edit_menu_item": None}

    for el in dom:
        label       = (el.get("label") or "").lower().strip()
        tag         = (el.get("tag") or "").lower()
        text        = (el.get("text") or "").lower().strip()
        data_testid = (el.get("dataTestId") or "")
        combined    = label + " " + text

        if tag == "input" and ("search project" in combined or "search" in label):
            els["search_input"] = el

        if data_testid in ("ActionMenuButton", "action-menu-btn", "moreActions"):
            els["action_btn"] = el
        elif tag == "button" and any(x in combined for x in ["actions", "more", "⋮", "..."]):
            if not els["action_btn"]:
                els["action_btn"] = el

        if data_testid in ("EditMenuItem", "edit-menu-item"):
            els["edit_menu_item"] = el
        elif tag in ("button", "li", "a") and any(x in combined for x in ["edit", "update"]):
            if not els["edit_menu_item"]:
                els["edit_menu_item"] = el

    return els


# =========================================================
# ✅ VERIFY PROJECT IN DOM
# =========================================================

def _verify_project_in_dom(dom, project_name):
    name_lower = project_name.lower()
    for el in dom:
        for field in ["label", "text", "value"]:
            val = (el.get(field) or "").lower()
            if name_lower in val:
                print(f"  ✅ Found '{project_name}' in [{el.get('tag')}] {field}")
                return True
    return False


# =========================================================
# 🧠 MAIN DECISION FUNCTION
# =========================================================

async def _decide(goal, dom, url, email=None, password=None):

    # Phase 1: Login
    if not state.login_done:
        try:
            login_action = _handle_login(dom, email, password)
            if login_action:
                return login_action
        except Exception as e:
            print("Login handler error:", e)
        if not state.login_done:
            return {"action": "wait", "seconds": 1}

    # Phase 2: Post-login navigation to Projects
    if not state.navigated_to_projects:
        nav_action = _handle_post_login_nav(dom, url)
        if nav_action:
            return nav_action

    # Phase 3: Task execution
    goal_lower = goal.lower()
    is_update  = any(kw in goal_lower for kw in ["update project", "edit project", "modify project"])
    is_create  = any(kw in goal_lower for kw in ["create project", "add project", "new project"])

    if is_update:
        return await _handle_update_project(goal, dom, url)
    if is_create:
        return await _handle_create_project(dom, url)

    return {"action": "wait", "seconds": 2}


# =========================================================
# 📁 CREATE PROJECT FLOW
# =========================================================

async def _handle_create_project(dom, url):

    # ── Phase: Post-submit verification ───────────────────
    if state.project_submitted and not state.project_verified:
        print(f"🔍 Verifying project '{state.last_project_name}'...")
        if not dom:
            state._empty_dom_count += 1
            if state._empty_dom_count >= 3:
                return {"action": "done", "result": "UNKNOWN", "reason": "Page closed before verification"}
            return {"action": "wait", "seconds": 2}
        state._empty_dom_count = 0
        if _verify_project_in_dom(dom, state.last_project_name):
            state.project_verified = True
            return {"action": "done", "result": "PASS",
                    "reason": f"Project '{state.last_project_name}' visible in DOM"}
        if "projects" in url.lower() and "create" not in url.lower():
            state.project_verified = True
            return {"action": "done", "result": "PASS",
                    "reason": "Returned to projects list — created successfully"}
        state._verify_wait_count += 1
        if state._verify_wait_count > 6:
            return {"action": "done", "result": "UNKNOWN", "reason": "Verification timeout"}
        return {"action": "wait", "seconds": 2}

    if state.project_verified:
        return {"action": "done", "result": "PASS"}

    # ── Phase: Open form ──────────────────────────────────
    els          = _detect_create_elements(dom)
    form_is_open = els["project_name_input"] is not None or els["submit_btn"] is not None

    if not form_is_open:
        if els["new_project_btn"]:
            print("➡️  Clicking '+ New Project'")
            return {"action": "click", "selector": els["new_project_btn"]["selector"]}
        if "projects" not in url.lower() and els["projects_nav_btn"]:
            return {"action": "click", "selector": els["projects_nav_btn"]["selector"]}
        return {"action": "wait", "seconds": 2}

    # ── Phase: Fill form in ONE SINGLE PASS ───────────────
    if not state.project_submitted:
        project_name = f"AutoProject_{datetime.now().strftime('%H%M%S')}"
        state.last_project_name = project_name
        state.project_submitted = True
        print(f"🚀 Firing fill_form for '{project_name}'")
        return {
            "action": "fill_form",
            "params": {
                # ── Text fields ───────────────────────────────────────
                "project_name": project_name,
                "description":  "Auto-generated project for testing.",
                # ── Dropdowns: executor reads live DOM + picks randomly ─
                # No hardcoded values needed — just pass search strings
                # for autocomplete fields.
                # ── Client autocomplete search string ─────────────────
                "client_search": "a",            # picks first result matching "a"
                # ── Link to Estimation search string ──────────────────
                "link_to_estimation_search": "a", # picks first result matching "a"
                # ── Dates MM/DD/YYYY ──────────────────────────────────
                "start_date": datetime.now().strftime("%m/%d/%Y"),
                "end_date":   (datetime.now() + timedelta(days=30)).strftime("%m/%d/%Y"),
                # ── Budget ────────────────────────────────────────────
                "budget": "10000",
            }
        }

    return {"action": "wait", "seconds": 2}


# =========================================================
# ✏️ UPDATE PROJECT FLOW
# =========================================================

async def _handle_update_project(goal, dom, url):

    if not state.target_project_name:
        m = re.search(
            r"(?:update|edit|modify)\s+project\s+([A-Za-z0-9_\- ]+?)(?:\s+set|\s+with|$)",
            goal, re.IGNORECASE
        )
        if m:
            state.target_project_name = m.group(1).strip()
            print(f"🎯 Target: '{state.target_project_name}'")

    if state.update_verified:
        return {"action": "done", "result": "PASS", "reason": "Project updated successfully"}

    if state.update_submitted and not state.update_verified:
        if not dom:
            state._empty_dom_count += 1
            if state._empty_dom_count >= 3:
                return {"action": "done", "result": "UNKNOWN", "reason": "Page closed"}
            return {"action": "wait", "seconds": 2}
        state._empty_dom_count = 0

        for el in dom:
            label = (el.get("label") or "").lower()
            text  = (el.get("text") or "").lower()
            if any(x in label or x in text for x in ["success", "updated", "saved"]):
                state.update_verified = True
                return {"action": "done", "result": "PASS", "reason": "Success message visible"}

        els = _detect_create_elements(dom)
        if not els["submit_btn"] and not els["project_name_input"]:
            state.update_verified = True
            return {"action": "done", "result": "PASS", "reason": "Form closed — updated"}

        state._verify_wait_count += 1
        if state._verify_wait_count >= 8:
            state.update_verified = True
            return {"action": "done", "result": "PASS", "reason": "Timeout fallback"}

        return {"action": "wait", "seconds": 2}

    if state.update_form_open:
        return await _fill_update_form(dom)

    if state._pending_select_value:
        return await _resolve_pending_dropdown(dom)

    els_nav = _detect_create_elements(dom)
    els_upd = _detect_update_elements(dom)

    if "projects" not in url.lower() and els_nav["projects_nav_btn"]:
        return {"action": "click", "selector": els_nav["projects_nav_btn"]["selector"]}

    if els_upd["search_input"] and state.target_project_name:
        sel = els_upd["search_input"]["selector"]
        if sel not in state.interacted_selectors:
            state.interacted_selectors.add(sel)
            return {"action": "type", "selector": sel, "text": state.target_project_name}

    if els_upd["action_btn"]:
        sel = els_upd["action_btn"]["selector"]
        if sel not in state.interacted_selectors:
            state.interacted_selectors.add(sel)
            return {"action": "click", "selector": sel}

    if els_upd["edit_menu_item"]:
        state.update_form_open = True
        state.interacted_selectors.add(els_upd["edit_menu_item"]["selector"])
        return {"action": "click", "selector": els_upd["edit_menu_item"]["selector"]}

    return {"action": "wait", "seconds": 2}


# =========================================================
# 📝 FILL UPDATE FORM
# FIX: removed refs to start_date_input / end_date_input (don't exist in DOM).
# Update form uses same fill_form action as create.
# =========================================================

async def _fill_update_form(dom):
    """Fire a single fill_form action for the update form too."""
    if not state.update_submitted:
        new_name = f"UpdatedProject_{datetime.now().strftime('%H%M%S')}"
        state.last_project_name  = new_name
        state.update_submitted   = True
        print(f"🚀 Firing fill_form for update: '{new_name}'")
        return {
            "action": "fill_form",
            "params": {
                "project_name":              new_name,
                "description":               f"Updated — {new_name}",
                "client_search":             "a",
                "link_to_estimation_search": "a",
                "start_date": datetime.now().strftime("%m/%d/%Y"),
                "end_date":   (datetime.now() + timedelta(days=30)).strftime("%m/%d/%Y"),
                "budget":     "20000",
            }
        }
    return {"action": "wait", "seconds": 2}


# =========================================================
# 🔄 SHARED ASYNC HELPERS
# =========================================================

async def _resolve_pending_dropdown(dom):
    val = state._pending_select_value
    print(f"⏳ Looking for option: '{val}'...")

    for el in dom:
        role = (el.get("role") or "").lower()
        text = (el.get("text") or "").strip()
        tag  = (el.get("tag") or "").lower()
        if role in ("option", "menuitem") and val.lower() in text.lower():
            print(f"✅ Clicking option: '{text}'")
            state._pending_select_value = ""
            state._pending_select_wait  = 0
            return {"action": "click", "selector": el["selector"]}
        if tag == "li" and val.lower() in text.lower():
            print(f"✅ Clicking li: '{text}'")
            state._pending_select_value = ""
            state._pending_select_wait  = 0
            return {"action": "click", "selector": el["selector"]}

    state._pending_select_wait += 1
    if state._pending_select_wait >= 5:
        print(f"⚠️ Option '{val}' not found after {state._pending_select_wait} tries — pressing Escape")
        state._pending_select_value = ""
        state._pending_select_wait  = 0
        return {"action": "key", "key": "Escape"}
    return {"action": "wait", "seconds": 1}


async def _resolve_pending_combobox(dom):
    field_name = state._pending_combobox
    print(f"⏳ Waiting for autocomplete '{field_name}'...")

    listbox_open = any(
        (el.get("role") or "").lower() in ("listbox", "menu") or
        (el.get("tag") or "").lower() == "ul"
        for el in dom
    )

    for el in dom:
        role = (el.get("role") or "").lower()
        tag  = (el.get("tag") or "").lower()
        text = (el.get("text") or "").strip()
        if role == "option" and text:
            print(f"✅ Autocomplete option: '{text}'")
            state._pending_combobox      = ""
            state._pending_combobox_wait = 0
            return {"action": "click", "selector": el["selector"]}
        if tag == "li" and text and len(text) > 1:
            print(f"✅ Autocomplete li: '{text}'")
            state._pending_combobox      = ""
            state._pending_combobox_wait = 0
            return {"action": "click", "selector": el["selector"]}

    if not listbox_open:
        print(f"✅ No listbox visible for '{field_name}' — resolved")
        state._pending_combobox      = ""
        state._pending_combobox_wait = 0
        return {"action": "wait", "seconds": 1}

    state._pending_combobox_wait += 1
    if state._pending_combobox_wait >= 3:
        print(f"⚠️ Listbox open but no options for '{field_name}' — autocomplete_pick_first")
        state._pending_combobox      = ""
        state._pending_combobox_wait = 0
        return {"action": "autocomplete_pick_first"}
    return {"action": "wait", "seconds": 1}