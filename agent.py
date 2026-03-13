# import asyncio
# from playwright.async_api import async_playwright
# from dom_builder import extract_live_dom
# from llm_planner import decide_action, reset_state
# from executor import execute_step
# from test_reporter import TestReporter

# MAX_STEPS = 60


# # =========================================================
# # 🔍 Page alive checker
# # =========================================================
# async def is_page_alive(page):
#     try:
#         await page.title()
#         return True
#     except:
#         return False


# async def run(url, goal, email=None, password=None, test_mode=False):
#     reporter = TestReporter(goal=goal, url=url) if test_mode else None
#     reset_state()

#     async with async_playwright() as p:
#         browser = await p.chromium.launch(headless=False)
#         context = await browser.new_context(viewport={"width": 1440, "height": 900})
#         page    = await context.new_page()

#         await page.goto(url)

#         if reporter:
#             reporter.start()

#         for step_num in range(MAX_STEPS):
#             print(f"\n===== STEP {step_num + 1} =====")

#             if not await is_page_alive(page):
#                 print("❌ Browser/page was closed. Stopping agent.")
#                 if reporter:
#                     reporter.finish(result="FAIL", reason="Browser was closed unexpectedly")
#                     reporter.save_report()
#                     reporter.print_summary()
#                 break

#             current_url = page.url
#             print("Current URL:", current_url)

#             try:
#                 await page.wait_for_load_state("domcontentloaded", timeout=5000)
#             except:
#                 pass

#             dom    = await extract_live_dom(page)
#             action = await decide_action(goal, dom, current_url, email, password)
#             print("🤖 ACTION:", action)

#             if reporter:
#                 reporter.log_step(step_num + 1, action, current_url)

#             if action.get("action") == "done":
#                 result = action.get("result", "UNKNOWN")
#                 reason = action.get("reason", "")
#                 icon   = "✅" if result == "PASS" else ("⚠️" if result == "UNKNOWN" else "❌")
#                 print(f"\n{icon} Goal completed — {result}")
#                 if reason:
#                     print(f"   Reason: {reason}")
#                 if reporter:
#                     reporter.finish(result=result, reason=reason)
#                     reporter.save_report()
#                     reporter.print_summary()
#                 break

#             success = await execute_step(page, dom, action)

#             if reporter:
#                 reporter.update_last_step(success=success)

#         else:
#             print("\n❌ Max steps reached without completing goal")
#             if reporter:
#                 reporter.finish(result="FAIL", reason="Max steps reached")
#                 reporter.save_report()
#                 reporter.print_summary()

#         try:
#             await browser.close()
#         except:
#             pass


# # =========================================================
# # 💬 CLI Input
# # =========================================================

# def get_inputs():
#     print("\n" + "=" * 55)
#     print("   🤖  A-Vertex Automation Tool")
#     print("=" * 55)

#     # Credentials — hardcoded for A-Vertex
#     print("\n📌 Login Details")
#     url      = "http://localhost:3000/"   # ← A-Vertex login URL
#     email    = input("   Email    : ").strip() or "suryansh.nema@ascentt.com"
#     password = input("   Password : ").strip()

#     # Task
#     print("\n📌 Task")
#     print("   1 → Create Project  (auto name + dates)")
#     print("   2 → Update Project  (give project name)")
#     choice = input("   Choose (1/2) : ").strip()

#     if choice == "2":
#         task           = "update"
#         search_project = input("   Project Name to Update : ").strip()
#         goal           = f"login and update project {search_project}"
#     else:
#         task           = "create"
#         search_project = ""
#         goal           = "login and create project"

#     # Summary
#     print("\n" + "=" * 55)
#     print(f"  Task    : {task.upper()}")
#     print(f"  URL     : {url}")
#     print(f"  Email   : {email}")
#     if task == "update":
#         print(f"  Project : {search_project}")
#     print("=" * 55 + "\n")

#     return url, email, password, goal


# if __name__ == "__main__":
#     url, email, password, goal = get_inputs()
#     asyncio.run(run(url, goal, email=email, password=password, test_mode=True))


import asyncio
from playwright.async_api import async_playwright
from dom_builder import extract_live_dom
from llm_planner import decide_action, reset_state
from executor import execute_step
from test_reporter import TestReporter

MAX_STEPS = 60


# =========================================================
# 🔍 Page alive checker
# =========================================================
async def is_page_alive(page):
    try:
        await page.title()
        return True
    except:
        return False


async def run(url, goal, email=None, password=None, test_mode=False):
    reporter = TestReporter(goal=goal, url=url) if test_mode else None
    reset_state()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )

        context = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            # Accept all SSL certs — needed for localhost redirects
            ignore_https_errors=True,
        )

        page = await context.new_page()

        # ── Navigate with retry ───────────────────────────
        for attempt in range(3):
            try:
                print(f"🌐 Navigating to: {url} (attempt {attempt+1})")
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                print("✅ Page loaded")
                break
            except Exception as e:
                print(f"⚠️  Navigation failed: {e}")
                if attempt == 2:
                    print("❌ Could not load page after 3 attempts")
                    if reporter:
                        reporter.start()
                        reporter.finish(result="FAIL", reason=f"Navigation failed: {e}")
                        reporter.save_report()
                        reporter.print_summary()
                    await browser.close()
                    return
                await asyncio.sleep(2)

        if reporter:
            reporter.start()

        for step_num in range(MAX_STEPS):
            print(f"\n===== STEP {step_num + 1} =====")

            # ── Check page is still alive ─────────────────
            if not await is_page_alive(page):
                print("❌ Browser/page was closed. Stopping agent.")
                if reporter:
                    reporter.finish(result="FAIL", reason="Browser was closed unexpectedly")
                    reporter.save_report()
                    reporter.print_summary()
                break

            current_url = page.url
            print(f"Current URL: {current_url}")

            # ── Wait for page to settle ───────────────────
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=8000)
            except:
                pass

            # ── Extra wait for Microsoft SSO pages ────────
            if "microsoftonline.com" in current_url:
                try:
                    # Wait for the form to fully render
                    await page.wait_for_selector("input", timeout=8000)
                except:
                    pass
                await page.wait_for_timeout(1500)

            # ── Extract DOM ───────────────────────────────
            dom = await extract_live_dom(page)
            print(dom)
            print(f"   DOM elements: {len(dom)}")

            # ── Decide action ─────────────────────────────
            action = await decide_action(goal, dom, current_url, email, password)
            print(f"🤖 ACTION: {action}")

            if reporter:
                reporter.log_step(step_num + 1, action, current_url)

            # ── Done ──────────────────────────────────────
            if action.get("action") == "done":
                result = action.get("result", "UNKNOWN")
                reason = action.get("reason", "")
                icon   = "✅" if result == "PASS" else ("⚠️" if result == "UNKNOWN" else "❌")
                print(f"\n{icon} Goal completed — {result}")
                if reason:
                    print(f"   Reason: {reason}")
                if reporter:
                    reporter.finish(result=result, reason=reason)
                    reporter.save_report()
                    reporter.print_summary()
                break

            # ── Execute ───────────────────────────────────
            success = await execute_step(page, dom, action)

            if reporter:
                reporter.update_last_step(success=success)

            # ── After execution: wait for page to settle ──
            try:
                await page.wait_for_load_state("domcontentloaded", timeout=5000)
            except:
                pass

        else:
            print("\n❌ Max steps reached without completing goal")
            if reporter:
                reporter.finish(result="FAIL", reason="Max steps reached")
                reporter.save_report()
                reporter.print_summary()

        # ── Keep browser open 3s so user can see result ───
        await asyncio.sleep(3)

        try:
            await browser.close()
        except:
            pass


# =========================================================
# 💬 CLI Input
# =========================================================

def get_inputs():
    print("\n" + "=" * 55)
    print("   🤖  A-Vertex Automation Tool")
    print("=" * 55)

    print("\n📌 Login Details")
    print("   Press Enter to use default values")

    url      = input("   App URL  [http://localhost:3000] : ").strip()
    if not url:
        url = "http://localhost:3000"

    email    = input("   Email    [suryansh.nema@ascentt.com] : ").strip()
    if not email:
        email = "suryansh.nema@ascentt.com"

    password = input("   Password : ").strip()

    print("\n📌 Task")
    print("   1 → Create Project  (auto name + dates)")
    print("   2 → Update Project  (give project name)")
    choice = input("   Choose (1/2) [1] : ").strip() or "1"

    if choice == "2":
        search_project = input("   Project Name to Update : ").strip()
        goal           = f"login and update project {search_project}"
    else:
        goal = "login and create project"

    print("\n" + "=" * 55)
    print(f"  URL      : {url}")
    print(f"  Email    : {email}")
    print(f"  Goal     : {goal}")
    print("=" * 55 + "\n")

    return url, email, password, goal


if __name__ == "__main__":
    url, email, password, goal = get_inputs()
    asyncio.run(run(url, goal, email=email, password=password, test_mode=True))