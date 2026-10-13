"""Browser automation smoke and optional authenticated journey checks for SMARTBIZ 360.

No login credentials are stored in source control. Authenticated journeys run only when
SMARTBIZ_E2E_EMAIL and SMARTBIZ_E2E_PASSWORD are supplied as environment variables.
"""
import asyncio
import os
import re
import sys
from urllib.parse import urlparse

from playwright.async_api import async_playwright, expect

BASE_URL = os.getenv("SMARTBIZ_E2E_BASE_URL", "https://smartbiz360.pages.dev").rstrip("/")
EMAIL = os.getenv("SMARTBIZ_E2E_EMAIL", "").strip()
PASSWORD = os.getenv("SMARTBIZ_E2E_PASSWORD", "")
ROLE = os.getenv("SMARTBIZ_E2E_ROLE", "").strip().upper()


async def run():
    parsed = urlparse(BASE_URL)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise RuntimeError("SMARTBIZ_E2E_BASE_URL must be an absolute HTTP(S) URL.")

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
        page = await context.new_page()
        console_errors = []
        page.on("pageerror", lambda error: console_errors.append(str(error)))

        response = await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60_000)
        if response and response.status >= 400:
            raise AssertionError(f"Website returned HTTP {response.status} at {BASE_URL}")

        await expect(page.get_by_role("heading", name="Welcome to your workspace")).to_be_visible(timeout=30_000)
        await expect(page.get_by_label("Work email")).to_be_visible()
        await expect(page.get_by_label("Password")).to_be_visible()
        await expect(page.get_by_role("button", name=re.compile("Sign in to SMARTBIZ"))).to_be_visible()
        print(f"PASS public login page: {BASE_URL}")

        # Check the public sign-in screen at common phone, narrow-phone and tablet widths.
        for viewport in (
            {"width": 390, "height": 844},
            {"width": 320, "height": 640},
            {"width": 768, "height": 1024},
        ):
            await page.set_viewport_size(viewport)
            layout = await page.evaluate("""() => {
                const form = document.querySelector('.login-form');
                const email = document.querySelector('[data-testid="login-email"]');
                const password = document.querySelector('[data-testid="login-password"]');
                const rect = (element) => {
                    const r = element.getBoundingClientRect();
                    return {left: r.left, right: r.right, width: r.width};
                };
                return {
                    viewport: window.innerWidth,
                    document: document.documentElement.clientWidth,
                    page: document.documentElement.scrollWidth,
                    form: rect(form),
                    email: rect(email),
                    password: rect(password),
                };
            }""")
            assert layout["page"] <= layout["document"] + 1, (
                f"Horizontal overflow at {viewport}: {layout}"
            )
            for field in ("form", "email", "password"):
                assert layout[field]["left"] >= -1 and layout[field]["right"] <= viewport["width"] + 1, (
                    f"{field} exceeds the viewport at {viewport}: {layout}"
                )
        print("PASS responsive login layout at 390px, 320px, and tablet widths")
        await page.set_viewport_size({"width": 1440, "height": 1000})

        if not EMAIL or not PASSWORD:
            print("SKIP authenticated journey: configure SMARTBIZ_E2E_EMAIL and SMARTBIZ_E2E_PASSWORD as CI secrets.")
        else:
            await page.get_by_label("Work email").fill(EMAIL)
            await page.get_by_label("Password").fill(PASSWORD)
            await page.get_by_role("button", name=re.compile("Sign in to SMARTBIZ")).click()
            await expect(page.get_by_test_id("nav-settings")).to_be_visible(timeout=60_000)
            print("PASS authenticated login and workspace navigation")

            # Quote display depends on the newly authenticated, server-verified session.
            quote = page.get_by_test_id("daily-quote-dialog")
            await expect(quote).to_be_visible(timeout=30_000)
            await expect(quote.get_by_role("heading", name="Quote of the Day")).to_be_visible()
            quote_text = (await quote.inner_text()).strip()
            assert "Quote of the Day" in quote_text and len(quote_text) > 40
            await page.get_by_test_id("quote-dismiss").click()
            await expect(quote).to_have_count(0)
            print("PASS daily quote appears and can be dismissed")

            tutorial = page.get_by_test_id("newcomer-tutorial")
            await expect(tutorial).to_be_visible(timeout=15_000)
            await expect(tutorial.get_by_role("heading", name=re.compile("What would you like to learn"))).to_be_visible()
            await tutorial.get_by_test_id("tutorial-track-start").click()
            await expect(tutorial.get_by_role("heading", name="Welcome to Nexora")).to_be_visible()
            await tutorial.get_by_test_id("tutorial-next").click()
            await expect(tutorial.get_by_role("heading", name="Start at the Overview")).to_be_visible()
            await tutorial.get_by_test_id("tutorial-skip").click()
            await expect(tutorial).to_have_count(0)
            await page.get_by_test_id("tutorial-open").click()
            await expect(tutorial).to_be_visible()
            await tutorial.get_by_test_id("tutorial-close").click()
            await expect(tutorial).to_have_count(0)
            print("PASS newcomer path selection, step navigation, dismissal, and reopen button")

            await page.get_by_test_id("nav-settings").click()
            await expect(page.get_by_role("heading", name="Appearance")).to_be_visible()
            dracula = page.get_by_test_id("theme-dracula")
            await dracula.click()
            await expect(dracula).to_have_attribute("aria-pressed", "true")
            stored_theme = await page.evaluate("localStorage.getItem('smartbiz-theme-v2:user:' + (sessionStorage.getItem('smartbiz') ? JSON.parse(sessionStorage.getItem('smartbiz')).email.trim().toLowerCase() : ''))")
            assert stored_theme == "dracula", f"Expected the theme preference to persist; got {stored_theme!r}"
            print("PASS settings navigation and account-scoped theme persistence")

            # Verify responsive workspace layout and the mobile drawer when credentials are configured.
            await page.set_viewport_size({"width": 390, "height": 844})
            await expect(page.get_by_test_id("mobile-nav-toggle")).to_be_visible()
            workspace_layout = await page.evaluate("""() => ({
                viewport: window.innerWidth,
                document: document.documentElement.clientWidth,
                page: document.documentElement.scrollWidth,
                header: (() => {
                    const r = document.querySelector('.main > header').getBoundingClientRect();
                    return {left: r.left, right: r.right};
                })(),
                main: (() => {
                    const r = document.querySelector('.main').getBoundingClientRect();
                    return {left: r.left, right: r.right};
                })(),
            })""")
            assert workspace_layout["page"] <= workspace_layout["document"] + 1, (
                f"Horizontal overflow in mobile workspace: {workspace_layout}"
            )
            assert workspace_layout["header"]["left"] >= -1 and workspace_layout["header"]["right"] <= 391, (
                f"Workspace header exceeds phone viewport: {workspace_layout}"
            )
            toggle = page.get_by_test_id("mobile-nav-toggle")
            await toggle.click()
            await expect(toggle).to_have_attribute("aria-expanded", "true")
            await expect(page.locator(".sidebar")).to_have_class(re.compile(r"(^|\\s)open(\\s|$)"))
            await page.get_by_test_id("nav-settings").click()
            await expect(toggle).to_have_attribute("aria-expanded", "false")
            await expect(page.locator(".sidebar")).not_to_have_class(re.compile(r"(^|\\s)open(\\s|$)"))
            print("PASS mobile workspace layout, drawer open/close and navigation")

            await page.set_viewport_size({"width": 1440, "height": 1000})

            if ROLE == "ADMIN":
                await page.get_by_test_id("profile-trigger").click()
                studio = page.get_by_test_id("admin-profile-studio")
                await expect(studio).to_be_visible(timeout=15_000)
                await expect(studio.get_by_role("button", name=re.compile("Aurora"))).to_be_visible()
                await expect(studio.get_by_role("button", name=re.compile("Cosmic"))).to_be_visible()
                await expect(studio.get_by_role("button", name=re.compile("Ember"))).to_be_visible()
                await studio.get_by_role("button", name=re.compile("Cosmic")).click()
                await expect(studio.get_by_role("button", name=re.compile("Cosmic"))).to_have_attribute("aria-pressed", "true")
                print("PASS admin-only animated profile studio")
            else:
                print("SKIP admin profile check: set SMARTBIZ_E2E_ROLE=ADMIN and use a dedicated admin test account to include it.")

        if console_errors:
            # Some providers/extensions can emit transient page errors, so report rather than
            # fail a public smoke test on errors unrelated to the tested flow.
            print("Browser page errors observed:")
            for error in console_errors[:10]:
                print(f"  - {error}")

        await context.close()
        await browser.close()


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except Exception as exc:
        print(f"FAIL browser automation: {exc}", file=sys.stderr)
        raise
