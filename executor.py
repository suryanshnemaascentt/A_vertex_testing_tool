
async def execute_step(page, dom, step):
    action   = step.get("action")
    selector = step.get("selector")
    value    = step.get("text") or step.get("value")

    try:
        # ── WAIT ──────────────────────────────────────────────────
        if action == "wait":
            seconds = step.get("seconds", 2)
            print(f"⏳ Waiting {seconds}s...")
            await page.wait_for_timeout(seconds * 1000)
            return True

        # ── KEY — press a keyboard key (e.g. Escape to close dropdowns) ──
        if action == "key":
            key = step.get("key", "Escape")
            print(f"⌨️  Pressing key: {key}")
            await page.keyboard.press(key)
            await page.wait_for_timeout(400)
            return True

        # ── SELECT_BILLING — use JS to set MUI Select value directly ──────
        # MUI Select renders as a <div> wrapper over a hidden <select>.
        # Clicking the div opens a listbox which can land on the wrong element
        # due to ambiguous has-text selectors. Instead we find the underlying
        # <select> element and set its value via JS, then fire a change event.
        if action == "select_billing":
            target_val = step.get("value", "")
            print(f"📝 select_billing → '{target_val}' via JS")
            try:
                # Find the hidden native <select> inside the Billing Type field.
                # It lives inside the same MuiFormControl as the "Billing Type" label.
                result = await page.evaluate(f"""() => {{
                    // Find label with text containing 'Billing Type'
                    const labels = Array.from(document.querySelectorAll('label'));
                    const billingLabel = labels.find(l => l.textContent.includes('Billing Type'));
                    if (!billingLabel) return 'no-label';
                    // Walk up to FormControl container
                    const container = billingLabel.closest('.MuiFormControl-root') ||
                                      billingLabel.parentElement?.parentElement;
                    if (!container) return 'no-container';
                    const sel = container.querySelector('select');
                    if (!sel) return 'no-select';
                    // Find option matching target value
                    const opt = Array.from(sel.options).find(o =>
                        o.text.toLowerCase().includes('{target_val.lower()}') ||
                        o.value.toLowerCase().includes('{target_val.lower().replace(" ", "")}')
                    );
                    if (!opt) return 'no-option:' + Array.from(sel.options).map(o=>o.text).join(',');
                    sel.value = opt.value;
                    sel.dispatchEvent(new Event('change', {{bubbles: true}}));
                    // Also trigger React synthetic event
                    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                        window.HTMLSelectElement.prototype, 'value').set;
                    nativeInputValueSetter.call(sel, opt.value);
                    sel.dispatchEvent(new Event('input', {{bubbles: true}}));
                    sel.dispatchEvent(new Event('change', {{bubbles: true}}));
                    return 'ok:' + opt.text;
                }}""")
                print(f"   JS result: {result}")
                await page.wait_for_timeout(600)
                return True
            except Exception as e:
                print(f"   ❌ select_billing failed: {e}")
                # Fallback: click the div and look for option
                if selector:
                    try:
                        await page.locator(selector).first.click(timeout=3000)
                        await page.wait_for_timeout(500)
                    except:
                        pass
                return True  # soft fail — move on

        # ── FILL_FORM — fill entire Create Project form in one Playwright pass ──
        if action == "fill_form":
            from datetime import datetime, timedelta

            params         = step.get("params", {})
            proj_name      = params.get("project_name",    f"AutoProject_{datetime.now().strftime('%H%M%S')}")
            description    = params.get("description",     "Auto-generated project for testing.")
            client_q       = params.get("client_search",   "a")
            estimation_q   = params.get("link_to_estimation_search", "")
            start_date     = params.get("start_date")   or datetime.now().strftime("%m/%d/%Y")
            end_date       = params.get("end_date")      or (datetime.now() + timedelta(days=30)).strftime("%m/%d/%Y")
            budget         = params.get("budget",          "10000")
            project_type   = params.get("project_type",    "Delivery")
            delivery_model = params.get("delivery_model",  "Hybrid")
            methodology    = params.get("methodology",     "Agile")
            risk_rating    = params.get("risk_rating",     "Medium")
            billing_type   = params.get("billing_type",    "Billable")
            currency       = params.get("currency",        "USD")

            print(f"\n{'='*60}")
            print(f"🚀 FILL_FORM START")
            print(f"   name={proj_name!r}  start={start_date}  end={end_date}")
            print(f"   type={project_type}  billing={billing_type}  budget={budget}")
            print(f"{'='*60}")

    
            # ══════════════════════════════════════════════════════════════
            async def _set_select(label_substr):
                import random
                print(f"   🔽 auto-select '{label_substr}' (reading live options)")
                try:
                    # JS: find the MuiSelect-select div index for this label
                    info = await page.evaluate("""(lbl) => {
                        const norm = s => s.replace(/[\u00a0\u2009\u202f*]/g,'').trim().toLowerCase();
                        const nlbl = norm(lbl);
                        for (const label of document.querySelectorAll('label')) {
                            if (!norm(label.textContent).includes(nlbl)) continue;
                            let el = label;
                            for (let i = 0; i < 8; i++) {
                                el = el.parentElement;
                                if (!el) break;
                                const div = el.querySelector('.MuiSelect-select');
                                if (div) {
                                    const all = Array.from(document.querySelectorAll('.MuiSelect-select'));
                                    return {found: true, idx: all.indexOf(div), current: div.textContent.trim()};
                                }
                            }
                        }
                        return {found: false};
                    }""", label_substr)

                    if not info.get('found'):
                        print(f"   ❌ '{label_substr}': dropdown div not found")
                        return None   # None = not found at all

                    div_idx = info['idx']
                    print(f"     div_idx={div_idx}  current='{info.get('current')}'")

                    # Click the div to open the listbox
                    select_div = page.locator('.MuiSelect-select').nth(div_idx)
                    await select_div.scroll_into_view_if_needed(timeout=3000)
                    await select_div.click(timeout=3000)
                    await page.wait_for_timeout(500)

                    # Wait for listbox to appear
                    listbox = page.locator('[role="listbox"]')
                    try:
                        await listbox.wait_for(state="visible", timeout=4000)
                    except:
                        print(f"   ⚠️  listbox not visible — pressing Escape")
                        await page.keyboard.press("Escape")
                        return None

                    # Read ALL options from the live DOM
                    options = page.locator('[role="listbox"] [role="option"], [role="listbox"] li')
                    opt_count = await options.count()
                    print(f"     listbox opened: {opt_count} options")

                    all_opts = []
                    for i in range(opt_count):
                        txt = (await options.nth(i).inner_text()).strip()
                        if txt:  # skip empty
                            all_opts.append((i, txt))

                    if not all_opts:
                        print(f"   ❌ no options found in listbox")
                        await page.keyboard.press("Escape")
                        return None

                    # Pick a random option
                    chosen_idx, chosen_text = random.choice(all_opts)
                    print(f"     options={[t for _,t in all_opts]}  → picking '{chosen_text}'")
                    await options.nth(chosen_idx).click(timeout=3000)
                    print(f"   ✅ '{label_substr}': selected '{chosen_text}'")
                    await page.wait_for_timeout(350)
                    return chosen_text   # return what was selected

                except Exception as e:
                    print(f"   ❌ '{label_substr}': {e}")
                    try: await page.keyboard.press("Escape")
                    except: pass
                    return None

            # ══════════════════════════════════════════════════════════════
            # HELPER B — Fill MUI v6 DatePicker (MuiPickersSectionList).
            #
            # DOM confirmed: NOT a regular <input>. Structure is:
            #   <div class="MuiPickersSectionList-root" contenteditable="false">
            #     <span data-sectionindex="0">
            #       <span role="spinbutton" aria-label="Month">MM</span>
            #     </span>
            #     <span data-sectionindex="1">
            #       <span role="spinbutton" aria-label="Day">DD</span>
            #     </span>
            #     <span data-sectionindex="2">
            #       <span role="spinbutton" aria-label="Year">YYYY</span>
            #     </span>
            #   </div>
            #
            # Must click each spinbutton and type digits separately.
            # DO NOT press Ctrl+A — it selects all sections and confuses the picker.
            # Just click the span, then type the 2 or 4 digit number.
            # ══════════════════════════════════════════════════════════════
            async def _fill_date(picker_idx, date_val, desc):
                try:
                    mm, dd, yyyy = date_val.split("/")
                except Exception:
                    print(f"   ❌ {desc}: bad date format '{date_val}' (need MM/DD/YYYY)")
                    return False

                print(f"   📅 {desc} [picker #{picker_idx}] → MM={mm} DD={dd} YYYY={yyyy}")

                pickers = page.locator(".MuiPickersSectionList-root")
                cnt = await pickers.count()
                if picker_idx >= cnt:
                    print(f"   ❌ {desc}: only {cnt} pickers found, need index {picker_idx}")
                    return False

                picker = pickers.nth(picker_idx)

                async def _type_segment(aria_lbl, digits):
                    """Click the spinbutton span and type digits into it."""
                    span = picker.locator(f'[aria-label="{aria_lbl}"]')
                    if await span.count() == 0:
                        print(f"     ⚠️  [{aria_lbl}] span not found in picker #{picker_idx}")
                        return False
                    await span.scroll_into_view_if_needed(timeout=2000)
                    await span.click(timeout=3000)
                    await page.wait_for_timeout(120)
                    # Type digits one at a time with delay
                    # MUI spinbutton auto-advances to next segment after filling
                    await page.keyboard.type(digits, delay=120)
                    await page.wait_for_timeout(150)
                    # Verify this segment got the value
                    val_text = await span.get_attribute("aria-valuetext")
                    print(f"     [{aria_lbl}] typed={digits!r} → aria-valuetext={val_text!r}")
                    return val_text not in (None, "Empty")

                ok_m = await _type_segment("Month", mm)
                ok_d = await _type_segment("Day",   dd)
                ok_y = await _type_segment("Year",  yyyy)

                await page.keyboard.press("Tab")
                await page.wait_for_timeout(300)

                if not (ok_m and ok_d and ok_y):
                    # Retry failed segments
                    print(f"   ↩️  Retrying failed segments for {desc}")
                    if not ok_m: await _type_segment("Month", mm)
                    if not ok_d: await _type_segment("Day",   dd)
                    if not ok_y: await _type_segment("Year",  yyyy)
                    await page.keyboard.press("Tab")
                    await page.wait_for_timeout(300)

                # Final verify
                try:
                    m_v = await picker.locator('[aria-label="Month"]').get_attribute("aria-valuetext")
                    d_v = await picker.locator('[aria-label="Day"]').get_attribute("aria-valuetext")
                    y_v = await picker.locator('[aria-label="Year"]').get_attribute("aria-valuetext")
                    all_ok = all(v not in (None, "Empty") for v in [m_v, d_v, y_v])
                    print(f"   {'✅' if all_ok else '⚠️ '} {desc} final: M={m_v} D={d_v} Y={y_v}")
                except Exception as ve:
                    print(f"   ⚠️  {desc} verify: {ve}")

                return True

            # ══════════════════════════════════════════════════════════════
            # HELPER C — Fill MuiAutocomplete input.
            # Selector targets only ENABLED autocomplete inputs (not disabled SOW).
            # ══════════════════════════════════════════════════════════════
            async def _fill_autocomplete(nth_enabled, search_q, field_name):
                """
                nth_enabled: 0 = first enabled autocomplete (Client)
                             1 = second enabled autocomplete (Link to Estimation)
                """
                if not search_q:
                    print(f"   ⏭️  skip autocomplete '{field_name}'")
                    return True
                ref = None
                try:
                    inputs = page.locator("input.MuiAutocomplete-input:not([disabled])")
                    total = await inputs.count()
                    print(f"   🔍 '{field_name}': {total} enabled autocomplete inputs, using nth={nth_enabled}")
                    if nth_enabled >= total:
                        print(f"   ⚠️  '{field_name}': nth={nth_enabled} out of range ({total} found)")
                        return False
                    ref = inputs.nth(nth_enabled)
                    await ref.scroll_into_view_if_needed(timeout=3000)
                    await ref.click(timeout=3000)
                    await page.wait_for_timeout(200)
                    await ref.fill("")
                    await ref.type(search_q, delay=80)
                    await page.wait_for_timeout(1500)
                    opt = page.locator('[role="option"]').first
                    await opt.wait_for(state="visible", timeout=5000)
                    txt = await opt.inner_text()
                    await opt.click(timeout=3000)
                    print(f"   ✅ '{field_name}': selected '{txt}'")
                    await page.wait_for_timeout(500)
                    return True
                except Exception as e:
                    print(f"   ⚠️  '{field_name}': {e} — clearing field")
                    try:
                        if ref and await ref.count() > 0:
                            await ref.click(click_count=3, timeout=2000)
                            await ref.fill("")
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(300)
                    except: pass
                    return False

            # ══════════════════════════════════════════════════════════════
            # STEP 1 — Project Name (first text input)
            # ══════════════════════════════════════════════════════════════
            try:
                pn = page.locator("input.MuiInputBase-input[type='text']").first
                await pn.scroll_into_view_if_needed(timeout=3000)
                await pn.click(click_count=3, timeout=3000)
                await pn.fill(proj_name, timeout=3000)
                actual = await pn.input_value()
                print(f"   ✅ Project Name: {actual!r}")
            except Exception as e:
                print(f"   ❌ Project Name: {e}")
            await page.wait_for_timeout(200)

            # ══════════════════════════════════════════════════════════════
            # STEP 2 — Description (textarea)
            # ══════════════════════════════════════════════════════════════
            try:
                ta = page.locator("textarea.MuiInputBase-input").first
                await ta.scroll_into_view_if_needed(timeout=3000)
                await ta.click(timeout=3000)
                await ta.fill(description, timeout=3000)
                print(f"   ✅ Description: {description!r}")
            except Exception as e:
                print(f"   ❌ Description: {e}")
            await page.wait_for_timeout(200)

            # ══════════════════════════════════════════════════════════════
            # STEP 3 — MUI Select dropdowns
            # _set_select() reads live DOM options and picks RANDOMLY.
            # Returns the chosen text (or None if field not found).
            # ══════════════════════════════════════════════════════════════
            await _set_select("Project Type")
            await page.wait_for_timeout(300)
            await _set_select("Delivery Model")
            await page.wait_for_timeout(300)
            await _set_select("Methodology")
            await page.wait_for_timeout(300)
            await _set_select("Risk Rating")
            await page.wait_for_timeout(300)

            # Billing Type — capture chosen value to decide Client visibility
            chosen_billing = await _set_select("Billing Type")
            await page.wait_for_timeout(500)   # wait for Client field to show/hide

            await _set_select("Currency")
            await page.wait_for_timeout(300)

            # ══════════════════════════════════════════════════════════════
            # STEP 4 — Client Autocomplete (nth_enabled=0)
            # Show only when Billing Type = "Billable" (or unknown — try anyway)
            # ══════════════════════════════════════════════════════════════
            is_billable = (chosen_billing or "").lower().strip() == "billable"
            if is_billable or chosen_billing is None:
                await _fill_autocomplete(0, client_q, "Client")
            else:
                print(f"   ℹ️  Client skipped (billing='{chosen_billing}')")

            # ══════════════════════════════════════════════════════════════
            # STEP 5 — Link to Estimation Autocomplete (nth_enabled=1)
            # ══════════════════════════════════════════════════════════════
            if estimation_q:
                await _fill_autocomplete(1, estimation_q, "Link to Estimation")

            # ══════════════════════════════════════════════════════════════
            # STEP 6 — Planned Start Date (MuiPickersSectionList index 0)
            # ══════════════════════════════════════════════════════════════
            await _fill_date(0, start_date, "Planned Start Date")
            await page.wait_for_timeout(400)

            # ══════════════════════════════════════════════════════════════
            # STEP 7 — Planned End Date (MuiPickersSectionList index 1)
            # ══════════════════════════════════════════════════════════════
            await _fill_date(1, end_date, "Planned End Date")
            await page.wait_for_timeout(400)

            # ══════════════════════════════════════════════════════════════
            # STEP 8 — Planned Budget (input[type=number])
            # ══════════════════════════════════════════════════════════════
            try:
                bud = page.locator("input[type='number'].MuiInputBase-input").first
                await bud.scroll_into_view_if_needed(timeout=3000)
                await bud.click(click_count=3, timeout=3000)
                await bud.fill(budget, timeout=3000)
                actual = await bud.input_value()
                print(f"   ✅ Budget: {actual!r}")
            except Exception as e:
                print(f"   ❌ Budget: {e}")
            await page.wait_for_timeout(300)

            # ══════════════════════════════════════════════════════════════
            # STEP 9 — Save Project
            # ══════════════════════════════════════════════════════════════
            try:
                save = page.locator("#project-form-save").first
                await save.scroll_into_view_if_needed(timeout=3000)
                await page.wait_for_timeout(500)
                await save.click(timeout=6000)
                print("   ✅ Save Project clicked")
                await page.wait_for_timeout(2500)
            except Exception as e:
                print(f"   ❌ Save: {e}")
                return False

            print("🚀 FILL_FORM COMPLETE")
            return True
        # ── DATE_PICK — MUI date picker (click icon, type date, press Enter) ──
        if action == "date_pick":
            date_val = step.get("date", "")
            if date_val and selector:
                print(f"📅 Date pick: {selector} → {date_val}")
                try:
                    # Strategy 1: find the input associated with this date field via label
                    # The MUI DatePicker wraps: <label for="ID"> + <div><input id="ID"><button>
                    btn_el  = page.locator(selector).first
                    # Try to find sibling input inside same parent div
                    date_input = page.locator(selector).locator("xpath=preceding-sibling::input[1]")
                    cnt = await date_input.count()
                    if cnt == 0:
                        date_input = page.locator(selector).locator("xpath=../input[1]")
                        cnt = await date_input.count()
                    if cnt == 0:
                        date_input = page.locator(selector).locator("xpath=../..//input[1]")
                        cnt = await date_input.count()
                    if cnt == 0:
                        # Last resort: find ALL date inputs on page, pick by order
                        date_input = page.locator("input[placeholder*='MM'], input[placeholder*='date'], input[class*='MuiPickersInputBase']")
                        cnt = await date_input.count()

                    if cnt > 0:
                        await date_input.first.scroll_into_view_if_needed(timeout=2000)
                        await date_input.first.click(timeout=2000)
                        await page.wait_for_timeout(150)
                        await date_input.first.fill("")
                        await date_input.first.type(date_val, delay=40)
                        await date_input.first.press("Tab")
                        print(f"   ✅ Date typed: {date_val}")
                    else:
                        btn = page.locator(selector).first
                        await btn.click()
                        await page.wait_for_timeout(400)
                        await page.keyboard.type(date_val, delay=40)
                        await page.keyboard.press("Enter")
                        print(f"   ✅ Date via keyboard: {date_val}")
                    await page.wait_for_timeout(300)
                    return True
                except Exception as e:
                    print(f"   ❌ Date pick failed: {e}")
                    return False
            return True

        # ── CLIENT_SELECT_FIRST — type in MUI autocomplete + click first dropdown option ──
        # This handles the case where text is already typed in the Client field
        # but no option was clicked. We click into the field, clear it, retype
        # a short search string, wait for the MUI listbox to appear, then click
        # the first option. Uses Playwright directly — not DOM extractor.
        if action == "client_select_first":
            client_sel = step.get("selector", "#_r_l_")
            search_text = step.get("search", "a")
            print(f"📝 client_select_first: clearing '{client_sel}' and selecting first option")
            try:
                inp = page.locator(client_sel).first
                # Clear any existing value first (prevents MUI crash on blur)
                await inp.click(timeout=3000)
                await page.wait_for_timeout(300)
                await inp.fill("", timeout=2000)
                await page.wait_for_timeout(200)
                # Type search text to trigger autocomplete
                await inp.type(search_text, delay=80)
                await page.wait_for_timeout(1200)
                # Wait for MUI listbox/options to appear
                option_locator = page.locator('[role="listbox"] [role="option"], [role="option"]')
                try:
                    await option_locator.first.wait_for(state="visible", timeout=3000)
                    first_option_text = await option_locator.first.inner_text()
                    await option_locator.first.click(timeout=3000)
                    print(f"   ✅ Clicked first option: '{first_option_text}'")
                    await page.wait_for_timeout(500)
                    return True
                except:
                    # No options appeared — try pressing ArrowDown + Enter
                    print("   ⚠️ No visible options — trying ArrowDown + Enter")
                    await inp.press("ArrowDown")
                    await page.wait_for_timeout(400)
                    await inp.press("Enter")
                    await page.wait_for_timeout(400)
                    # Check if still empty — if so clear and move on to avoid crash
                    val_after = await inp.input_value()
                    if not val_after or val_after == search_text:
                        print("   ⚠️ Client still not selected — clearing to prevent crash")
                        await inp.fill("")
                        await page.keyboard.press("Escape")
                    return True
            except Exception as e:
                print(f"   ❌ client_select_first failed: {e}")
                # Safety: try to clear the field so React doesn't crash on blur
                try:
                    await page.locator(client_sel).first.fill("")
                    await page.keyboard.press("Escape")
                except:
                    pass
                return True  # soft fail

        # ── AUTOCOMPLETE_PICK_FIRST — click first visible option in any open listbox ──
        if action == "autocomplete_pick_first":
            print("📝 autocomplete_pick_first: clicking first visible option")
            try:
                option_locator = page.locator('[role="listbox"] [role="option"], [role="option"]')
                cnt = await option_locator.count()
                if cnt > 0:
                    first_text = await option_locator.first.inner_text()
                    await option_locator.first.click(timeout=3000)
                    print(f"   ✅ Clicked option: '{first_text}'")
                else:
                    print("   ⚠️ No options visible — pressing Escape")
                    await page.keyboard.press("Escape")
                await page.wait_for_timeout(400)
                return True
            except Exception as e:
                print(f"   ❌ autocomplete_pick_first failed: {e}")
                await page.keyboard.press("Escape")
                return True

        # ── NAVIGATE (direct URL) ────────────────────────────────────
        if action == "navigate":
            nav_url = step.get("url", "")
            if nav_url:
                print(f"🌐 Navigating directly to: {nav_url}")
                await page.goto(nav_url, wait_until="domcontentloaded", timeout=15000)
                await page.wait_for_timeout(1500)
                print(f"✅ Navigated to {nav_url}")
            return True

        # ── DONE ──────────────────────────────────────────────────
        if action == "done":
            return True

        if not selector:
            print("❌ No selector provided")
            return False

        print(f"\n🔍 Action  : {action}")
        print(f"   Selector : {selector}")
        if value:
            print(f"   Value    : {value!r}")

        locator = page.locator(selector)
        count   = await locator.count()
        print(f"   Found {count} element(s)")

        if count == 0:
            print("❌ Element not found — skipping step")
            return False

        element = locator.first

        try:
            await element.scroll_into_view_if_needed(timeout=3000)
            await page.wait_for_timeout(200)
        except:
            pass

        if action == "click":
            is_sso_yes = step.get("sso_yes", False)
            return await _click(page, element, soft_fail=is_sso_yes)
        elif action == "type":
            return await _type(page, element, value or "")
        elif action == "select":
            return await _select(page, element, value or "")
        else:
            print(f"   ❌ Unknown action: {action}")
            return False

    except Exception as e:
        print(f"❌ Executor error: {e}")
        import traceback
        traceback.print_exc()
        return False


# =========================================================
# 🖱️ CLICK HANDLER
# =========================================================

async def _click(page, element, soft_fail=False):
    """
    soft_fail=True: if all click methods fail (e.g. SSO "Yes" times out because
    the page navigated away mid-click), return True anyway so the agent advances.
    """
    try:
        await element.click(timeout=5000)
        print("   ✅ Click OK")
        await page.wait_for_timeout(500)
        return True
    except Exception as e:
        print(f"   ⚠️  Normal click failed: {e}")

    try:
        await element.click(force=True, timeout=4000)
        print("   ✅ Force click OK")
        await page.wait_for_timeout(500)
        return True
    except Exception as e:
        print(f"   ⚠️  Force click failed: {e}")

    try:
        await element.evaluate("el => el.click()")
        print("   ✅ JS click OK")
        await page.wait_for_timeout(500)
        return True
    except Exception as e:
        print(f"   ❌ JS click failed: {e}")

    if soft_fail:
        print("   ⚠️  All clicks failed but soft_fail=True — treating as success (page likely navigated)")
        return True

    return False


# =========================================================
# ⌨️ TYPE HANDLER  — FIX: never double-type
# =========================================================

async def _type(page, element, value):
    try:
        tag      = await element.evaluate("el => el.tagName.toLowerCase()")
        el_type  = await element.evaluate("el => el.getAttribute('type') || ''")
        role     = await element.evaluate("el => el.getAttribute('role') || ''")
        is_date  = el_type.lower() == "date"
        is_combo = role.lower() == "combobox"

        # ── Date picker ───────────────────────────────────────
        if is_date:
            return await _fill_date(page, element, value)

        # ── Textarea ──────────────────────────────────────────
        if tag == "textarea":
            await element.click()
            await page.wait_for_timeout(100)
            await element.fill(value)
            print(f"   ✅ Textarea: {value!r}")
            await page.wait_for_timeout(300)
            return True

        # ── MUI combobox / autocomplete ───────────────────────
        if is_combo:
            await element.click()
            await page.wait_for_timeout(150)
            await element.press("Control+a")
            await element.press("Delete")
            await page.wait_for_timeout(150)
            await element.type(value, delay=60)
            print(f"   ✅ Combobox typed: {value!r}")
            await page.wait_for_timeout(600)

            try:
                await page.wait_for_selector(
                    "ul[role='listbox'], [role='listbox'], ul.MuiAutocomplete-listbox",
                    timeout=2000
                )
                option = page.locator(
                    "li[role='option'], [role='option'], ul[role='listbox'] li"
                ).first
                if await option.count() > 0:
                    await option.click()
                    print("   ✅ Autocomplete option selected")
                    await page.wait_for_timeout(400)
            except:
                pass

            await page.wait_for_timeout(300)
            return True

        # ── Plain input (email, password, text) ───────────────
        await element.click()
        await page.wait_for_timeout(100)
        await element.fill(value)
        print(f"   ✅ Filled: {value!r}")
        await page.wait_for_timeout(400)
        return True

    except Exception as e:
        print(f"   ❌ Type failed: {e}")
        return False


# =========================================================
# 📅 DATE FILL HANDLER
# =========================================================

async def _fill_date(page, element, value):
    try:
        await element.fill(value)
        await page.wait_for_timeout(300)
        filled = await element.input_value()
        if filled:
            print(f"   ✅ Date filled: {value!r}")
            return True
    except:
        pass

    try:
        parts = value.split("-")
        if len(parts) == 3:
            yyyy, mm, dd = parts
            formatted = f"{mm}/{dd}/{yyyy}"
        else:
            formatted = value

        await element.click()
        await page.wait_for_timeout(300)
        await element.press("Control+a")
        await element.type(formatted, delay=80)
        await element.press("Tab")
        print(f"   ✅ Date keyboard: {formatted!r}")
        await page.wait_for_timeout(400)
        return True
    except Exception as e:
        print(f"   ❌ Date fill failed: {e}")
        return False


# =========================================================
# 🔽 SELECT HANDLER
# =========================================================

async def _select(page, element, value):
    try:
        await element.select_option(value)
        print(f"   ✅ Select OK: {value!r}")
        await page.wait_for_timeout(400)
        return True
    except:
        try:
            await element.select_option(label=value)
            print(f"   ✅ Select by label: {value!r}")
            await page.wait_for_timeout(400)
            return True
        except Exception as e:
            print(f"   ❌ Select failed: {e}")
            return False